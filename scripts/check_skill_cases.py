"""Replay the read-only evidence behind the original questions. No model scoring."""

import io
import json
import re
import shlex
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import yaml

from jobradar import cli, local
from jobradar.timeutil import FMT, now_ts, parse_ts, shanghai_date

EVALS = Path(__file__).resolve().parents[1] / "evals"
COMMANDS = {"search", "compare", "calendar", "diff", "trends", "show", "doctor", "stats", "sources"}
OPTIONS = set("""
--company --city --type --grad-year --category --keyword --limit --text --source-kind --record-kind
--group --period --types --by --days --url --per-company --step-days --start-date --end-date
--summary --quick --last-status --include-companies --missing-field
""".split())
MANUAL = {"neg-03", "neg-04"}
VARIABLES = {"@url", "@start", "@today", "@year-ago"}


def parse_step(line):
    """Use exact option names, excluding file writes, network operations and presentation modes."""
    args = shlex.split(line)
    if not args or args[0] not in COMMANDS or re.search(r"[|<>;&$`\r\n]", line):
        raise ValueError("Expected a read-only query")
    for arg in args[1:]:
        if (arg.startswith("-") and arg not in OPTIONS) or (arg.startswith("@") and arg not in VARIABLES):
            raise ValueError("Unknown option or placeholder")
    if args[0] == "doctor" and args != ["doctor", "--quick"]:
        raise ValueError("Expected a local quick check")
    try:
        with redirect_stderr(io.StringIO()):
            opts = cli.build_parser().parse_args(args)
    except SystemExit:
        raise ValueError("Invalid arguments") from None
    for key in ("limit", "per_company"):
        if not 1 <= getattr(opts, key, 1) <= 200:
            raise ValueError("Result limit must be between 1 and 200")
    return args


def load_plan(text=None):
    questions = yaml.safe_load((EVALS / "questions.yaml").read_text(encoding="utf-8"))
    if text is None:
        text = (EVALS / "commands.txt").read_text(encoding="utf-8")
    plan = {}
    case = None
    for line in text.splitlines():
        line = line.strip()
        match = re.fullmatch(r"# \[([a-z]+-\d+)\]", line)
        if match:
            case = match[1]
            if case in plan:
                raise ValueError("Duplicate case")
            plan[case] = []
        elif line and not line.startswith("#"):
            if case is None:
                raise ValueError("Each command needs a question")
            plan[case].append(parse_step(line))
    if len(questions) != len(plan) or set(plan) != {q["id"] for q in questions}:
        raise ValueError("Question set and command plan differ")
    if {key for key, steps in plan.items() if not steps} != MANUAL:
        raise ValueError("Unexpected missing or out-of-scope query")
    return plan


def run_cli(args):
    """Suppress external text even on failure. Do not evaluate command lines in a shell."""
    out = io.StringIO()
    try:
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            cli.main(args)
        result = json.loads(out.getvalue())
    except (SystemExit, ValueError, OSError):
        raise ValueError("CLI failed or did not return one JSON document") from None
    if not isinstance(result, dict) or "error" in result:
        raise ValueError("Invalid response")
    if args[0] == "doctor":
        if not isinstance(result.get("snapshot_stale"), bool):
            raise ValueError("Expected snapshot status")
        return result
    if args[0] == "stats":
        if not all(result.get(key) for key in ("calendar", "jobs", "calendar_as_of")):
            raise ValueError("Incomplete statistics")
        return result
    if not isinstance(result.get("snapshot_stale"), bool) or not result.get("data_as_of"):
        raise ValueError("Missing observation time")
    parse_ts(result["data_as_of"])
    rows = result.get("results")
    options = cli.build_parser().parse_args(args)
    review = getattr(options, "missing_field", None)
    if review and (result.get("review_only") is not True or not isinstance(result.get("query"), dict)
                   or result["query"].get("missing_field") != review):
        raise ValueError("Missing or mismatched review scope")
    if args[0] == "compare":
        if (not isinstance(rows, dict) or set(rows) != set(options.companies)
                or any(not isinstance(v, list) or len(v) > options.per_company for v in rows.values())):
            raise ValueError("Unaccounted company or too many comparison samples")
    elif not isinstance(rows, list) or len(rows) > getattr(options, "limit", 200):
        raise ValueError("Invalid or oversized result")
    if args[0] == "diff" and not result.get("window"):
        raise ValueError("Changes need a time window")
    if args[0] == "trends" and not result.get("trend_scope"):
        raise ValueError("Trend needs an observed span")
    return result


def _dates():
    today = date.fromisoformat(shanghai_date(now_ts()))
    try:
        last_year = today.replace(year=today.year - 1)
    except ValueError:  # 29 February
        last_year = today.replace(year=today.year - 1, day=28)
    return {"@start": (today - timedelta(days=29)).isoformat(),
            "@today": today.isoformat(), "@year-ago": last_year.isoformat()}


def replay(case, steps, *, observe=None):
    mode = "manual" if case in MANUAL else "simulated" if case == "fresh-02" else "query"
    summary = {"id": case, "mode": mode, "checks": []}
    params = _dates()
    previous = []
    for step in steps:
        args = [params.get(arg, arg) for arg in step]
        if "@url" in args:
            url = next((row["url"] for row in previous if isinstance(row.get("url"), str)
                        and row["url"].startswith(("https://", "http://"))), None)
            if not url or args != ["show", "--url", "@url"]:
                raise ValueError("Missing sample link")
            args[-1] = url
        if mode == "simulated":
            if args != ["doctor", "--quick"]:
                raise ValueError("Stale fixture requires the local quick check")
            future = (parse_ts(now_ts()) + timedelta(days=8)).strftime(FMT)
            with patch.object(local, "now_ts", return_value=future):
                result = run_cli(args)
            if result.get("snapshot_status") != "stale" or "jobradar update" not in result["advice"]:
                raise ValueError("Did not flag the aged snapshot")
        else:
            result = run_cli(args)
        if args[0] == "show" and result.get("url_match", {}).get("match") not in {"unique", "ambiguous", "listing"}:
            raise ValueError("Sample URL was not found in the same snapshot")
        if case == "fresh-03" and any(row.get("last_status") != "failed" or "companies" not in row
                                     for row in result["results"]):
            raise ValueError("Wrong source status or missing company evidence")
        previous = result.get("results", [])
        n = sum(map(len, previous.values())) if isinstance(previous, dict) else len(previous)
        summary["checks"].append({"tool": args[0], "returned": n,
                                  "as_of": result.get("data_as_of", result.get("calendar_as_of")),
                                  "snapshot_stale": result.get("snapshot_stale")})
        if observe is not None:
            observe(case, args, result)
    return summary


def main():
    plan = load_plan()
    reports = []
    for key, steps in plan.items():
        try:
            reports.append(replay(key, steps))
        except ValueError:
            raise SystemExit(f"{key} failed. Rerun the corresponding local JSON query.") from None
    print(json.dumps({"questions": len(plan), "queries": sum(len(r["checks"]) for r in reports),
                      "manual": sorted(MANUAL), "cases": reports}, indent=2))


if __name__ == "__main__":
    main()
