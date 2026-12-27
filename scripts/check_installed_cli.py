"""用临时离线样本验证目标环境的已安装包，避免源码路径掩盖安装问题。"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = r'''
import importlib.metadata as metadata
import json, os, sys
from datetime import timedelta
from pathlib import Path
import jobradar
from jobradar.models import Job
from jobradar.pipeline.ingest import ingest_run
from jobradar.store.migrate import connect
from jobradar.timeutil import now_ts, parse_ts, shanghai_date
from jobradar.source_catalog import catalog
from jobradar.normalize import categorize
from jobradar.compact_text import export_compact_text
from jobradar.pipeline.ingest import upsert_texts

assert Path(jobradar.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()), "import came from source tree"
home = Path(os.environ["JOBRADAR_HOME"])
ts = now_ts()
today = parse_ts(ts)
end = shanghai_date((today + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ"))
expired = shanghai_date((today - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"))
jobs = connect(home / "jobs.db", "jobs")
ingest_run(jobs, "smoke", [
    Job(source_id="smoke", source_job_id=str(n), company="中国核工业集团", title="离线校招样本",
        url="https://example.invalid/job", recruit_type="campus", apply_end=deadline,
        category="职能", subcategory="财务审计", cities=["苏州"])
    for n, deadline in ((1, end), (2, None))
], ts=ts)
ingest_run(jobs,"other",[Job(source_id="other",source_job_id="1",company="离线另一主体",
    title="财务经理",url="https://example.invalid/other",recruit_type="social",category="财务",cities=["北京"])],ts=ts)
ingest_run(jobs,"store",[Job(source_id="store",source_job_id="1",company="离线门店品牌",
    title="门店实习生",url="https://example.invalid/store",recruit_type="intern")],ts=ts)
jobs.close()
plain = connect(home / "plain-text.db", "text", defer_search_index=True)
upsert_texts(plain, [Job(source_id="smoke",source_job_id="1",company="中国核工业集团",
    title="离线校招样本",url="https://example.invalid/job",recruit_type="campus",
    description="完整中文正文 PyTorch CUDA",requirements="本科及以上")],ts=ts)
plain.close()
export_compact_text(home/"plain-text.db",home/"jd_text.db")
cal = connect(home / "calendar.db", "calendar")
for eid, city, deadline in (("beijing-open", "北京", end), ("shanghai-open", "上海", end),
                            ("beijing-ended", "北京", expired)):
    cal.execute("INSERT INTO entry(id,origin,group_name,project_type,cities,apply_end,source_type,"
                "source_name,as_of,jd_status) VALUES (?, 'manual', '离线样本', '校招', ?, ?,"
                "'official_site', '离线样本', ?, 'none')", (eid, json.dumps([city]), deadline, ts[:10]))
cal.commit()
cal.close()
direct = metadata.distribution("jobsearchradar").read_text("direct_url.json")
print(json.dumps({"version": jobradar.__version__, "module": jobradar.__file__, "deadline": end,
                  "direct_url": json.loads(direct) if direct else None,
                  "catalog_entries":len(catalog()),
                  "finance_category":categorize("财务会计"),
                  "catalog_kinds":sorted({r['source_kind'] for r in catalog().values()})}))
'''


MCP_CLIENT = r'''
import asyncio, json, os, sys
from mcp import ClientSession, StdioServerParameters, stdio_client

async def probe():
    params = StdioServerParameters(command=sys.argv[1],
        env={"JOBRADAR_HOME": os.environ["JOBRADAR_HOME"], "PYTHONUTF8": "1",
             "JOBRADAR_BUILD_SEARCH_INDEX": "0"})
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            init = await session.initialize()
            tools = await session.list_tools()
            detail = await session.call_tool("get_job", {"job_id": "smoke:2", "also": ["missing:3", "smoke:1"],
                                                        "focus": ["degree"]})
            shortlist = await session.call_tool("search_jobs", {
                "title_any": ["离线", "校招"], "within_ids": ["smoke:1", "smoke:2"],
                "exclude_ids": ["smoke:2"], "focus": ["degree", "graduation"],
                "source_id": "smoke", "limit": 2,
            })
            if shortlist.is_error:
                raise RuntimeError("MCP scoped evidence failed")
            bad = await session.call_tool("recent_changes", {"days": 7, "period": "today"})
            if detail.is_error:
                raise RuntimeError("MCP detail lookup failed")
            print(json.dumps({"version": init.server_info.version, "tools": sorted(t.name for t in tools.tools),
                              "shortlist": json.loads(shortlist.content[0].text),
                              "detail": json.loads(detail.content[0].text), "invalid_rejected": bad.is_error}))

asyncio.run(probe())
'''


def same_shortlist(left, right):
    """Compare decisions and source evidence, not the wall time of two processes."""
    def content(result):
        query = {k: v for k, v in result["query"].items() if k not in {"query_at", "as_of_date"}}
        records = [{k: r[k] for k in ("id", "source_id", "passages", "unmatched_topics", "text_observed_at")}
                   for r in result["results"]]
        return result["total"], result["data_as_of"], query, records

    return content(left) == content(right)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--workdir", type=Path, default=ROOT / ".tmp")
    parser.add_argument("--require-pinned-source", action="store_true")
    args = parser.parse_args()
    target = json.loads((ROOT / "docs/install-target.json").read_text(encoding="utf-8"))
    python = args.python.absolute()
    cli = python.with_name("jobradar.exe" if os.name == "nt" else "jobradar")
    mcp = python.with_name("jobradar-mcp.exe" if os.name == "nt" else "jobradar-mcp")
    env = dict(os.environ)
    for key in ("PYTHONPATH", "PYTHONHOME"):
        env.pop(key, None)
    env["PYTHONUTF8"] = "1"
    env["JOBRADAR_BUILD_SEARCH_INDEX"] = "0"
    args.workdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="jobradar-install-", dir=args.workdir.resolve()) as directory:
        env["JOBRADAR_HOME"] = directory

        def run(command):
            result = subprocess.run([str(p) for p in command], cwd=directory, env=env,
                                    capture_output=True, text=True, encoding="utf-8", timeout=60)
            if result.returncode:
                raise RuntimeError(f"{command[:3]}: exit {result.returncode}\n{result.stderr[-2500:]}")
            return result.stdout

        info = json.loads(run([python, "-I", "-c", BOOTSTRAP]))
        if info["version"] != target["version"]:
            raise RuntimeError(f"installed {info['version']} != expected {target['version']}")
        if args.require_pinned_source:
            url = f"https://github.com/{target['repository']}/archive/{target['revision']}.zip"
            if (info["direct_url"] or {}).get("url") != url:
                raise RuntimeError("installed source does not match docs/install-target.json")
        checks = []

        def check(name, condition):
            if not condition:
                raise RuntimeError(f"compatibility check failed: {name}")
            checks.append(name)

        help_text = run([cli, "search", "--help"])
        check("search-help", "--deadline-before" in help_text)
        help_text = run([cli, "calendar", "--help"])
        check("calendar-help", "--city" in help_text and "--include-expired" in help_text)
        rows = json.loads(run([cli, "calendar", "--city", "北京"]))["results"]
        check("calendar-city", [r["id"] for r in rows] == ["beijing-open"])
        rows = json.loads(run([cli, "calendar", "--city", "北京", "--include-expired"]))["results"]
        check("calendar-history", {r["id"] for r in rows} == {"beijing-open", "beijing-ended"})
        rows = json.loads(run([cli, "search", "--deadline-before", info["deadline"]]))["results"]
        check("search-deadline", [r["id"] for r in rows] == ["smoke:1"])
        response = json.loads(run([cli, "search", "--company", "中核"]))
        check("company-alias", response["company_match"]["match"] == "alias"
              and len(response["results"]) == 2)
        check("source-catalog", info["catalog_entries"] > 0 and info["catalog_kinds"] == ["aggregator", "official"])
        check("packaged-category-rules", info["finance_category"] == ["职能", "财务审计"])
        response = json.loads(run([cli, "search", "--cities", "苏州", "无锡", "--exclude-city", "上海", "--category", "财务"]))
        check("category-alias-with-legacy-label", response["total"] == 2
              and response["category_match"]["match"] == "alias"
              and "财务审计" in response["category_match"]["matched"])
        response = json.loads(run([cli, "search", "--type", "intern"]))
        check("intern-frontline-default", response["total"] == 0 and response["frontline_filter"]["excluded_records"] == 1)
        response = json.loads(run([cli, "search", "--type", "intern", "--include-frontline"]))
        check("frontline-explicit-inclusion", response["total"] == 1)
        response = json.loads(run([cli, "search", "--type", "campus", "--exclude-category", "财务"]))
        check("category-exclusion", response["total"] == 0)
        response = json.loads(run([cli,"show","smoke:1"]))
        check("compact-text-detail",response["results"][0]["description"] == "完整中文正文 PyTorch CUDA")
        response = json.loads(run([cli,"search","--text","PyTorch CUDA"]))
        check("compact-text-search",response["total"] == 1)

        def query(*params):
            return json.loads(run([cli, *params]))

        scope = ("search", "--type", "campus", "--company", "中核", "--sort-by", "recent",
                 "--source-state", "unknown", "--limit", "1")
        first = query(*scope)
        check("search-receipt", first["query"]["source_state"] == "unknown"
              and first["query"]["sort_by"] == "recent" and first["total"] == 2 and first["next_page"])
        second = query(*scope, "--after", first["next_page"])
        check("search-pagination", second["page"] == {"first": 2, "last": 2, "remaining": 0}
              and second["next_page"] is None
              and {first["results"][0]["id"], second["results"][0]["id"]} == {"smoke:1", "smoke:2"})
        review = query("search", "--type", "campus", "--missing-field", "deadline")
        check("missing-deadline", review["review_only"] and review["query"]["missing_field"] == "deadline"
              and [r["id"] for r in review["results"]] == ["smoke:2"])
        ambiguous = query("show", "--url", "https://example.invalid/job")
        check("ambiguous-link", not ambiguous["results"] and ambiguous["url_match"]["match"] == "ambiguous"
              and {r["id"] for r in ambiguous["url_match"]["candidates"]} == {"smoke:1", "smoke:2"})
        detail = query("show", "smoke:2", "--also", "missing:3", "--also", "smoke:1", "--focus", "degree",
                       "--previous-as-of", first["data_as_of"])
        check("ordered-detail", [r["id"] for r in detail["results"]] == ["smoke:2", "smoke:1"]
              and [s["result_position"] for s in detail["request_slots"]] == [1, None, 2]
              and detail["missing_job_ids"] == ["missing:3"] and not detail["data_as_of_changed"])
        passage = detail["results"][1]["passages"][0]
        check("evidence-offset", passage["field"] == "requirements" and passage["topics"] == ["degree"]
              and passage["text"] == "本科及以上"[passage["start"]:passage["end"]] == "本科及以上")
        check("unknown-evidence", not detail["results"][0]["passages"]
              and detail["results"][0]["unmatched_topics"] == ["degree"])
        window = query("diff", "--period", "this-week", "--by", "company", "--type", "campus")
        check("change-window", window["window"]["timezone"] == "Asia/Shanghai"
              and window["window"]["period"] == "this_week")
        shortlist = query("search", "--title-any", "离线", "--title-any", "校招", "--within-id", "smoke:1",
                          "--within-id", "smoke:2", "--exclude-id", "smoke:2", "--source-id", "smoke",
                          "--focus", "degree", "--focus", "graduation", "--limit", "2")
        check("shortlist-ids", [r["id"] for r in shortlist["results"]] == ["smoke:1"])
        chosen = shortlist["results"][0]
        check("shortlist-evidence", chosen["passages"] == [passage] and chosen["unmatched_topics"] == ["graduation"])
        check("shortlist-clock", chosen["text_state"] == "fresh" and chosen["deadline_state"] == "upcoming")
        grouped = query("search", "--variant-of", "smoke:1", "--no-dedupe")
        check("group-key-includes-deadline", grouped["total"] == 1 and grouped["variant_reference_found"])
        partial = query("search", "--company", "中核", "--degree", "本科", "--deadline-before", info["deadline"],
                        "--review-unknowns")
        check("joint-gaps", partial["review_only"] and {r["id"]: sorted(r["review_fields"]) for r in partial["results"]}
              == {"smoke:1": ["degree"], "smoke:2": ["deadline", "degree"]})
        check("latest-success-only", query("search", "--source-id", "smoke", "--latest-ok-only")["total"] == 0)
        health = query("sources", "--source-state", "unknown", "--source-id", "smoke", "--summary")
        check("status-scope", health["by_source_state"]["unknown"] == 1 and health["counts"]["open_jobs"] == 2)
        focus = query("compare", "中核", "--title-any", "校招", "--focus", "degree")
        check("comparison-focus", any(r["passages"] == [passage] for r in focus["results"]["中核"]))
        run([mcp, "--help"])
        handshake = json.loads(run([python, "-I", "-c", MCP_CLIENT, mcp]))
        check("mcp-stdio-fresh-wheel", handshake["version"] == info["version"] and handshake["tools"] == [
            "calendar", "company_trend", "compare_roles", "data_status", "get_job",
            "new_jobs_by_category", "recent_changes", "search_jobs", "stats"])
        check("mcp-ordered-detail", all(handshake["detail"][key] == detail[key]
              for key in ("data_as_of", "request_slots", "missing_job_ids"))
              and [r["id"] for r in handshake["detail"]["results"]] == ["smoke:2", "smoke:1"]
              and handshake["detail"]["results"][1]["passages"] == [passage])
        check("mcp-ordered-shortlist", same_shortlist(shortlist, handshake["shortlist"]))
        check("mcp-invalid-window", handshake["invalid_rejected"])
        print(json.dumps({"version": info["version"], "direct_url": info["direct_url"],
                          "checks_passed": len(checks), "checks": checks, "mcp_help": "passed"},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
