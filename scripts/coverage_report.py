"""对照覆盖目标（targets/top_companies.yaml）与已接入的数据源，输出覆盖率报告（Markdown）。

用法：python scripts/coverage_report.py [--db data/jobs.db] > coverage.md
"""

import argparse
import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from jobradar.core.queries import source_inventory  # noqa: E402
from jobradar.pipeline.calendar import match_targets  # noqa: E402
from jobradar.sources import load_sources  # noqa: E402
from jobradar.timeutil import FMT, now_ts, parse_ts, shanghai_date  # noqa: E402


def load_targets(path: Path = ROOT / "targets" / "top_companies.yaml") -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_industries(path: Path = ROOT / "targets" / "industry_targets.yaml") -> dict:
    """365 行细分行业 → 每行 2-4 家代表企业；文件不存在时返回空。"""
    return yaml.safe_load(path.read_text(encoding="utf-8"))["sectors"] if path.exists() else {}


def load_industry_aliases(path: Path = ROOT / "targets" / "industry_targets.yaml") -> dict:
    """行业池自己的别名表（只作用于行业代表企业，不污染核心池）。"""
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")).get("aliases") or {}


CAREERS_PATH = ROOT / "targets" / "coverage_evidence.yaml"

# 「没覆盖」的原因分类：只按我们记录过的招聘入口 URL 归类，没记录过的一律 unknown。
REASON_PATTERNS = (
    ("moka", ("mokahr.com",)),
    ("aggregator", ("zhaopin.com", "liepin.com", "51job.com", "yingjiesheng.com", "nowcoder.com")),
    ("platform", ("zhiye.com", "hotjob.cn", "jobs.feishu.cn", "myworkdayjobs.com", "tupu360.com", "gllue.com")),
)


def validate_careers(payload: object) -> dict[str, str]:
    """验证最小入口证据；缺失或损坏不能静默变成「全部 unknown」。"""
    if (not isinstance(payload, dict) or type(payload.get("schema_version")) is not int
            or payload["schema_version"] != 1):
        raise ValueError("coverage evidence must have schema_version: 1")
    entries = payload.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ValueError("coverage evidence must contain a non-empty entries list")
    out: dict[str, str] = {}
    for index, row in enumerate(entries, start=1):
        if not isinstance(row, dict) or set(row) - {"company", "url", "checked_at"}:
            raise ValueError(f"coverage evidence entry {index}: invalid fields")
        company, url = row.get("company"), row.get("url")
        if not isinstance(company, str) or not company.strip() or company in out:
            raise ValueError(f"coverage evidence entry {index}: empty or duplicate company")
        if not isinstance(url, str):
            raise ValueError(f"coverage evidence entry {index}: URL must be a string")
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError(f"coverage evidence entry {index}: URL must be a public HTTP(S) entry")
        checked_at = row.get("checked_at")
        if checked_at is not None:
            if not isinstance(checked_at, str):
                raise ValueError(f"coverage evidence entry {index}: checked_at must be an ISO timestamp or null")
            try:
                stamp = datetime.fromisoformat(checked_at.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError(f"coverage evidence entry {index}: invalid checked_at timestamp") from exc
            if stamp.tzinfo is None:
                raise ValueError(f"coverage evidence entry {index}: checked_at must include a timezone")
        out[company] = url
    return out


def load_careers(path: Path | None = None) -> dict[str, str]:
    """入口只是侦察线索，不证明公司归属、可抓取性或仅有这一条入口。"""
    path = path if path is not None else CAREERS_PATH
    return validate_careers(yaml.safe_load(path.read_text(encoding="utf-8-sig")))


def reason_of(url: str) -> str:
    low = url.lower()
    for reason, needles in REASON_PATTERNS:
        if any(n in low for n in needles):
            return reason
    return "self" if low.startswith("http") else "unknown"


def uncovered_reasons(targets: dict, matched: dict[str, list[str]],
                      careers: dict[str, str]) -> dict[str, int]:
    """未覆盖目标的入口类型分布，用来解释覆盖率为什么上不去。"""
    blocked = targets.get("blocked") or {}
    counts: dict[str, int] = {}
    seen: set[str] = set()
    for names in list(targets["sectors"].values()) + list((targets.get("provinces") or {}).values()):
        for n in names:
            if n in seen or matched.get(n) or n in blocked:
                continue
            seen.add(n)
            reason = reason_of(careers.get(n, ""))
            counts[reason] = counts.get(reason, 0) + 1
    return counts


def match(targets: dict, companies: set[str]) -> dict[str, list[str]]:
    """与日历共用同一套匹配（精确匹配优先，别名生效），避免两处规则漂移。"""
    return match_targets(targets, companies)


def channel_coverage(targets: dict, sources: list) -> dict[str, set[str]]:
    """官方优先，聚合只计补充覆盖；有两种入口的目标另报交集。停用源不计覆盖。"""
    blocked = targets.get("blocked") or {}
    covered = {}
    for kind in ("official", "aggregator"):
        companies = {s.company for s in sources if s.enabled and s.source_kind == kind}
        covered[kind] = {name for name, found in match(targets, companies).items()
                         if found and name not in blocked}
    return {"official": covered["official"],
            "aggregator": covered["aggregator"] - covered["official"],
            "overlap": covered["aggregator"] & covered["official"]}


def snapshot_coverage(targets, sources, path, clock):
    """分层统计。未启用、未知和归属不符的源保留记录数量，不为目标认领公司。"""
    if parse_ts(clock).strftime(FMT) != clock:
        raise ValueError("--as-of 需补齐日期和时间的每一位")
    date = shanghai_date(clock)
    uri = Path(path).resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        rows = source_inventory(conn, now=clock)
    known = {source.id: source for source in sources}
    counts = Counter()
    excluded = {"disabled": 0, "unknown": 0, "company_mismatch": 0}
    visible, fresh, observed = [], [], []
    observed_records = 0
    for row in rows:
        source = known.get(row["source_id"])
        count = row["visible"]
        if source is None:
            excluded["unknown"] += count
        elif not source.enabled:
            excluded["disabled"] += count
        elif row["company"] != source.company:
            excluded["company_mismatch"] += count
        else:
            counts[source.company] += count
            visible.append(source)
            if row["fresh"]:
                fresh.append(source)
            if row["observed"]:
                observed.append(source)
                observed_records += row["observed"]

    def channels(subset):
        grouped = channel_coverage(targets, subset)
        direct, extra = len(grouped["official"]), len(grouped["aggregator"])
        return {"covered": direct + extra, "official": direct, "aggregator_only": extra,
                "overlap": len(grouped["overlap"])}

    return dict(counts), {
        "as_of": clock, "date": date,
        "visible_records": sum(row["visible"] for row in rows),
        "attributed_records": sum(counts.values()), "unattributed": excluded,
        "observed_records": observed_records,
        "visible": channels(visible), "fresh_sources": channels(fresh), "observed": channels(observed),
    }


def industry_coverage(targets: dict, matched: dict, companies: set[str]) -> dict:
    """在完整候选池判定代表企业归属，再按行业行、公司和并集分别去重。"""
    sectors = load_industries()
    names = {str(n) for rows in sectors.values() for group in rows.values() for n in group}
    core = set(matched)
    blocked = targets.get("blocked") or {}
    core_covered = {n for n, hits in matched.items() if hits and n not in blocked}
    combined = core | names
    # 精确匹配优先。不能只对“腾讯云”单独匹配，否则“腾讯”也会被它认领。
    pool = {"sectors": {"候选": sorted(combined)},
            "aliases": {**(targets.get("aliases") or {}), **load_industry_aliases()}}
    hits = match_targets(pool, companies) if names else {}
    covered = {n for n in names if hits.get(n) and n not in blocked}
    by_sector = {}
    for sector, rows in sectors.items():
        count = sum(any(str(n) in covered for n in group) for group in rows.values())
        by_sector[sector] = {"rows": len(rows), "covered": count}
    return {
        "industry_rows": sum(row["rows"] for row in by_sector.values()),
        "industry_covered": sum(row["covered"] for row in by_sector.values()),
        "industry_by_sector": by_sector,
        "industry_companies": len(names), "industry_companies_covered": len(covered),
        "industry_only": len(names - core), "industry_only_covered": len(covered - core),
        "union_targets": len(combined), "union_covered": len(core_covered | (covered - core)),
    }


def render(targets: dict, matched: dict[str, list[str]], jobs: dict[str, int] | None = None,
           companies: set[str] | None = None, aggregator: set[str] | None = None,
           careers: dict[str, str] | None = None, channels: dict[str, set[str]] | None = None,
           snapshot: dict | None = None) -> str:
    blocked = targets.get("blocked") or {}
    total = len(matched)
    # blocked 的公司即使被子串误匹配（「京东」in「京东方」）也不能算已覆盖
    covered = sum(1 for k, v in matched.items() if v and k not in blocked)
    lines = ["# 覆盖率报告", "",
             f"目标 {total} 家：已覆盖 **{covered}**（{covered / total:.0%}），"
             f"不可合规覆盖 {len(blocked)}，待侦察 {total - covered - len(blocked)}。", ""]
    if snapshot is not None:
        missing = sum(snapshot["unattributed"].values())
        lines += [
            f"## 北京时间 {snapshot['date']} 的快照核对", "",
            f"按 {snapshot['as_of']} 计算，可见记录 {snapshot['visible_records']} 条。"
            f"其中 {missing} 条来源停用、未知或公司不符，不计入目标覆盖。",
            "未标记下架并且未明确过期的记录保留可见。来源近期成功、岗位近期出现均不代表当前可投。",
            "下表均以固定核心目标池为分母。同一公司有多个渠道时优先计入官方。", "",
            "| 口径 | 官方 | 仅聚合 | 合计 | 占目标池 |", "|---|---:|---:|---:|---:|",
        ]
        for key, label in (("visible", "有可见记录"), ("fresh_sources", "来源在 48 小时内成功"),
                           ("observed", "岗位在最近一次成功采集中出现（48 小时内）")):
            row = snapshot[key]
            lines.append(f"| {label} | {row['official']} | {row['aggregator_only']} | "
                         f"{row['covered']} | {row['covered'] / total:.2%} |")
        lines += ["", "公司名后的数字为启用源对应的可见记录数，含招聘简章。", ""]
    if channels is None and aggregator:
        agg_matched = match(targets, aggregator)
        agg_covered = {k for k, v in agg_matched.items() if v and k not in blocked}
        all_covered = {k for k, v in matched.items() if v and k not in blocked}
        channels = {"official": all_covered - agg_covered, "aggregator": agg_covered, "overlap": set()}
    if channels is not None:
        official, aggregate = len(channels["official"]), len(channels["aggregator"])
        lines += ["## 分口径", "",
                  "| 口径 | 已覆盖 | 覆盖率 | 说明 |", "|---|---|---|---|",
                  f"| 官方直连 | {official} | {official / total:.0%} | 公司自有招聘系统（北森/大易/飞书/Workday 等） |",
                  f"| 聚合补充 | {aggregate} | {aggregate / total:.0%} | 公开聚合入口；不重复计入已有官方入口的目标 |",
                  f"| 合计 | {covered} | {covered / total:.0%} | 去重后 |", ""]
        if channels["overlap"]:
            lines += [f"另有 {len(channels['overlap'])} 家同时具备官方和聚合入口，计入官方口径。", ""]
    lines += [
             "| 行业 | 目标 | 已覆盖 | 覆盖率 |", "|---|---|---|---|"]
    for sector, names in targets["sectors"].items():
        c = sum(1 for n in names if matched[n] and n not in blocked)
        lines.append(f"| {sector} | {len(names)} | {c} | {c / len(names):.0%} |")
    prov = targets.get("provinces") or {}
    if prov:
        lines += ["", f"## 分省覆盖率（{len(prov)} 个省级行政区）", "",
                  "| 省份 | 目标 | 已覆盖 | 覆盖率 |", "|---|---|---|---|"]
        empty = []
        for p, names in prov.items():
            uniq = list(dict.fromkeys(names))
            c = sum(1 for n in uniq if matched.get(n) and n not in blocked)
            lines.append(f"| {p} | {len(uniq)} | {c} | {c / len(uniq):.0%} |")
            if c == 0:
                empty.append(p)
        if empty:
            lines.append(f"\n零覆盖省份 {len(empty)} 个：{'、'.join(empty)}")
    lines += ["", "## 已覆盖", ""]
    for sector, names in targets["sectors"].items():
        got = [n for n in names if matched[n] and n not in blocked]
        if got:
            def fmt(n):
                cnt = sum((jobs or {}).get(c, 0) for c in matched[n])
                return f"{n}（{cnt}）" if jobs is not None else n
            lines.append(f"- **{sector}**：" + "、".join(fmt(n) for n in got))
    metrics = industry_coverage(targets, matched, companies or set())
    total_rows, hit_rows = metrics["industry_rows"], metrics["industry_covered"]
    if total_rows:
        lines += ["", f"## 细分行业覆盖（{total_rows} 行）", "",
                  "每行至少一家代表企业有启用源才计入。公司使用全池匹配，受限目标保留在分母。", "",
                  "| 板块 | 行数 | 有覆盖 | 覆盖率 |", "|---|---|---|---|"]
        for sec, counts in metrics["industry_by_sector"].items():
            size, hit = counts["rows"], counts["covered"]
            rate = f"{hit / size:.0%}" if size else "—"
            lines.append(f"| {sec} | {size} | {hit} | {rate} |")
        lines += [
            "",
            f"合计 {total_rows} 行，有覆盖 **{hit_rows}**（{hit_rows / total_rows:.0%}），"
            f"零覆盖 {total_rows - hit_rows}。",
            "",
            f"代表企业共 {metrics['industry_companies']} 家里有源 **{metrics['industry_companies_covered']}** 家，"
            f"核心池以外的 {metrics['industry_only']} 家里有源 {metrics['industry_only_covered']} 家。",
            f"两池合计目标 **{metrics['union_targets']}** 家，已覆盖 **{metrics['union_covered']}**"
            f"（{metrics['union_covered'] / metrics['union_targets']:.0%}）。",
        ]
    reasons = uncovered_reasons(targets, matched, load_careers() if careers is None else careers)
    if reasons:
        label = {"moka": "已记录 Moka 入口（访问限制需逐站复核）", "aggregator": "已记录第三方招聘入口",
                 "platform": "平台入口已知但没建成源", "self": "自建站或普通企业页",
                 "unknown": "没有记录过任何招聘入口"}
        total_un = sum(reasons.values())
        lines += ["", "## 未覆盖原因（按记录到的招聘入口）", "",
                  "入口线索不代表已验证公司归属、可抓取性或唯一入口；分类来自版本管理内的最小证据快照。", "",
                  "| 原因 | 家数 | 占比 |", "|---|---|---|"]
        for key in ("platform", "self", "moka", "aggregator", "unknown"):
            if reasons.get(key):
                n = reasons[key]
                lines.append(f"| {label[key]} | {n} | {n / total_un:.0%} |")
    lines += ["", "## 不可合规覆盖", ""] + [f"- {n}：{r}" for n, r in blocked.items()]
    lines += ["", "## 待侦察", ""]
    for sector, names in targets["sectors"].items():
        todo = [n for n in names if not matched[n] and n not in blocked]
        if todo:
            lines.append(f"- **{sector}**：" + "、".join(todo))
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, help="只读 jobs.db，区分配置、可见和近期观测")
    ap.add_argument("--as-of", help="指定计算截止日和 48 小时窗口的 UTC 时间，不能还原过去的数据库")
    ap.add_argument("--json", action="store_true", help="只输出摘要 JSON（给脚本/看板用）")
    ap.add_argument("--evidence", type=Path, default=CAREERS_PATH, help="入口证据 YAML；默认 targets/coverage_evidence.yaml")
    ap.add_argument("--min-coverage", type=float, help="验收下限（0..1），如 0.8；不足时输出报告并退出 1，不改变分母")
    args = ap.parse_args()
    if args.min_coverage is not None and not 0 <= args.min_coverage <= 1:
        ap.error("--min-coverage 必须在 0 到 1 之间")
    targets = load_targets()
    if args.as_of is not None and args.db is None:
        ap.error("--as-of 需要 --db")
    all_sources = list(load_sources(ROOT / "sources"))
    sources = [s for s in all_sources if s.enabled]
    companies = {s.company for s in sources}
    aggregator = {s.company for s in sources if s.source_kind == "aggregator"}
    channels = channel_coverage(targets, sources)
    jobs = snapshot = None
    if args.db:
        try:
            clock = now_ts() if args.as_of is None else args.as_of
            jobs, snapshot = snapshot_coverage(targets, all_sources, args.db, clock)
        except (OSError, sqlite3.Error, ValueError, OverflowError) as exc:
            ap.error(f"请检查 --db 的只读文件和 --as-of 的 UTC 时间（YYYY-MM-DDTHH:MM:SSZ）: {exc}")
    matched = match(targets, companies)
    careers = load_careers(args.evidence)
    blocked = targets.get("blocked") or {}
    total = len(matched)
    covered = sum(1 for k, v in matched.items() if v and k not in blocked)
    exit_code = 0 if args.min_coverage is None or (total and covered / total >= args.min_coverage) else 1
    if args.json:
        print(json.dumps({"targets": total, "covered": covered, "blocked": len(blocked),
                          "sources": len({s.id for s in sources}),
                          "companies": len(companies), "aggregator_companies": len(aggregator),
                          "official_covered": len(channels["official"]),
                          "aggregator_covered": len(channels["aggregator"]),
                          "overlap_covered": len(channels["overlap"]),
                          **industry_coverage(targets, matched, companies),
                          **({"snapshot": snapshot} if snapshot is not None else {}),
                          "uncovered_reasons": uncovered_reasons(targets, matched, careers)}, ensure_ascii=False))
        return exit_code
    print(render(targets, matched, jobs, companies, aggregator, careers, channels, snapshot), end="")
    return exit_code


if __name__ == "__main__":
    # JSON 新增中文行业名。Windows 管道和重定向的默认代码页不一定支持中文。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
