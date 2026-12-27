"""所有对外查询的唯一实现。CLI、MCP 都只是调用这里，不要在别处写 SQL。

约定：时间是 UTC ISO 字符串；返回 list[dict]，字段稳定（skill 依赖这些字段名）。
"""

import hashlib
import json
import math
import os
import re
import sqlite3
import unicodedata
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, timedelta
from functools import lru_cache
from itertools import combinations
from typing import NamedTuple
from urllib.parse import parse_qsl, urlsplit

from jobradar.aliases import match_names
from jobradar.compact_text import empty_body_ids, is_compact_text
from jobradar.normalize import CATEGORY_ALIASES as _CATEGORY_ALIASES
from jobradar.normalize import DEGREES, category_labels, normalize_degree
from jobradar.store.migrate import ensure_search_index
from jobradar.timeutil import now_ts, parse_ts, shanghai_date

_JOB_COLS = """j.id, c.name AS company, j.source_id, j.url, j.title, j.category, j.subcategory,
    j.recruit_type, j.grad_year, j.batch, j.cities, j.degree_min, j.department,
    j.apply_end, j.publish_at, j.first_seen, j.last_seen, j.closed_at"""

# 标题明确的一线岗位信号；专业岗位优先保留，不能把“导购产品实习生”当作导购员。
_PROFESSIONAL_TITLE = re.compile(
    r"研发|工程师|架构|开发|算法|数据|产品|设计|技术|系统|财务|会计|审计|税务|法务|人力|HRBP|"
    r"供应链|采购|战略|培训师|培训经理|总部|电商|天猫|淘宝|网店|京东|直播", re.I)
_FRONTLINE_TITLE = re.compile(
    r"咖啡师|调茶师|店员|营业员|导购|收银|店长|店经理|门店主管|值班主管|餐厅服务员|餐饮服务员|"
    r"门店(?:运营|实习|兼职|全职|储备|用工|伙伴)|置业顾问|(?:房产|地产|置业|租赁).{0,12}经纪(?:人|顾问)|"
    r"店.{0,40}(?:转介绍|诚聘合作伙伴)", re.I)


def _frontline_title(title):
    return int(bool(title and _FRONTLINE_TITLE.search(title) and not _PROFESSIONAL_TITLE.search(title)))


@lru_cache(maxsize=4096)
def _city_set(raw):
    """同一城市组合在不同岗位中重复出现，按原始内容复用规范化结果。"""
    return json.dumps(sorted(set(json.loads(raw))), ensure_ascii=False, separators=(",", ":"))


EVENT_TYPES = frozenset({"open", "close", "change", "reopen"})


def _text_list(values, name):
    if values is None:
        return []
    if not isinstance(values, (list, tuple)) or len(values) > 100:
        raise ValueError(f"{name} 必须是最多100项的文本列表")
    if any(not isinstance(v, str) or not v.strip() or len(v) > 256 for v in values):
        raise ValueError(f"{name} 每项必须是1至256字符的非空文本")
    return list(dict.fromkeys(v.strip() for v in values))


def category_vocabulary(conn):
    """随安装包分发的固定职类词表；旧平台原值不改变检索词义。"""
    categories, subcategories = category_labels()
    return sorted(categories | subcategories)


def _category_match(conn, term):
    available = category_vocabulary(conn)
    normalized = _norm_name(term)
    if normalized in {"机械", "电气"}:
        return {"match": "category_and_title", "matched": ["机械/电气"], "input": term,
                "title_term": normalized}
    alias = _CATEGORY_ALIASES.get(normalized)
    canonical = {_norm_name(value): value for value in available}
    target = alias or canonical.get(normalized)
    if target is not None and target in available:
        # 已登记的等价旧值也参与并集；平台出现一个“财务”原值不能覆盖“财务审计”。
        legacy = sorted(name for name, value in _CATEGORY_ALIASES.items() if value == target)
        return {"match": "alias" if alias else "exact", "matched": [target, *legacy], "input": term}
    return {"match": "none", "matched": [], "available": available}


def _category_filter(match):
    labels = json.dumps(match["matched"])
    clause = ("(j.category COLLATE NOCASE IN (SELECT value FROM json_each(?)) "
              "OR j.subcategory COLLATE NOCASE IN (SELECT value FROM json_each(?)))")
    if "title_term" in match:
        return f"({clause} AND instr(j.title, ?) > 0)", [labels, labels, match["title_term"]]
    return clause, [labels, labels]


def positive(value, name="limit"):
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"{name} 必须是正整数")
    if value > 1_000_000:
        raise ValueError(f"{name} 不能超过 1000000")
    return value


def lookback_since(days, *, now=None):
    positive(days, "days")
    if days > 3660:
        raise ValueError("days 不能超过 3660")
    return (parse_ts(now or now_ts()) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _filter_domains(grad_year=None, recruit_type=None):
    if grad_year is not None and (not isinstance(grad_year, int) or isinstance(grad_year, bool) or not 1000 <= grad_year <= 9999):
        raise ValueError("grad_year 必须是四位年份")
    if recruit_type is not None and recruit_type not in ("campus", "intern", "social"):
        raise ValueError("recruit_type 必须是 campus、intern 或 social")


def current_job_condition(alias="j"):
    if alias not in {"j", ""}:
        raise ValueError("invalid SQL alias")
    prefix = alias + "." if alias else ""
    return (f"{prefix}closed_at IS NULL AND ({prefix}apply_end IS NULL OR {prefix}apply_end >= ?)",
            shanghai_date(now_ts()))


def count_current_jobs(conn, companies, recruit_type=None):
    if not companies:
        return 0
    condition, today = current_job_condition()
    # 固定从已筛选公司开始，避免日历每个批次都扫描所有未下架岗位。
    sql = ("SELECT COUNT(*) FROM company c CROSS JOIN job j "
           "WHERE c.name IN (SELECT value FROM json_each(?)) AND j.company_id=c.id AND " + condition)
    args = [json.dumps(companies), today]
    if recruit_type:
        sql += " AND j.recruit_type=?"
        args.append(recruit_type)
    return conn.execute(sql, args).fetchone()[0]


def due_source_ids(conn, source_ids, *, hours, now=None):
    positive(hours, "stale_only_hours")
    current = parse_ts(now or now_ts())
    last_ok = dict(conn.execute("SELECT source_id, MAX(ts) FROM source_run WHERE status='ok' GROUP BY source_id"))
    return {sid for sid in source_ids if sid not in last_ok or
            (current - parse_ts(last_ok[sid])).total_seconds() >= hours * 3600}


def _date_parameter(value, name):
    if value is not None:
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError(f"{name} 必须是 YYYY-MM-DD")
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ValueError(f"{name} 不是有效日期") from None


def _company_parameter(value):
    if value is not None and (not isinstance(value, str) or not value.strip()):
        raise ValueError("公司名不能为空")


def _job_dict(row) -> dict:
    d = dict(row)
    d["cities"] = json.loads(d["cities"])
    return d


def _cec_listing(url, recruit_type):
    if not re.fullmatch(r"https://campus\.cec\.com\.cn/position/\d+", url or ""):
        return None
    channel = {"campus": 0, "social": 1}.get(recruit_type)
    return f"https://campus.cec.com.cn/position?positionType={channel}" if channel is not None else None


def _annotate_url(row, info):
    cec_listing = False
    if row["source_id"] == "jsonportal-cec":
        # 2026-11-03官网导航与同名职位确认：详情在列表内展开，旧拼接路径为空白。
        corrected = _cec_listing(row.get("url"), row.get("recruit_type"))
        if corrected:
            row["recorded_url"], row["url"] = row["url"], corrected
            row["url_evidence_as_of"] = "2026-11-03"
            cec_listing = True
        elif re.fullmatch(r"https://campus\.cec\.com\.cn/position\?positionType=[01]", row.get("url") or ""):
            cec_listing = True
    if info.get("adapter") == "netease" or cec_listing:
        row["url_scope"] = "project_listing"
        row["url_hint"] = "链接为项目职位列表，需按岗位标题查找；不是该岗位的直接详情或申请链接"
    elif info.get("record_kind") == "recruitment_notice":
        row["url_scope"] = "source_notice"
    else:
        row["url_scope"] = "unknown"


SOURCE_FILTERS = {
    "source_kind": ("official", "aggregator", "unknown"),
    "record_kind": ("position", "recruitment_notice", "unknown"),
    "source_state": ("enabled", "disabled", "unknown"),
}


REVIEW_FIELDS = {"degree": "学历", "city": "工作城市", "grad_year": "届次", "deadline": "截止日"}
SOURCE_DATE_KINDS = ("published", "updated", "mixed", "notice", "unverified", "missing")


def _source_date_rule(info):
    """Current adapter semantics only. Historical rows do not retain the raw key."""
    if info.get("record_kind") == "recruitment_notice":
        return "notice"
    if info.get("record_kind") != "position":
        return "unverified"
    adapter = info.get("adapter")
    if adapter in {"baidu", "jd", "hotjob", "feishu_atsx", "yunjiuye"}:
        return "published"
    if adapter in {"tencent", "netease"}:
        return "updated"
    if adapter in {"alibaba", "beisen", "meituan"}:
        return "mixed"
    return "unverified"


def _source_date_filter(kind):
    from jobradar.source_catalog import catalog

    if kind == "missing":
        return ("j.publish_at IS NULL",)
    inverse = kind == "unverified"
    ids = [sid for sid, info in catalog().items() if (_source_date_rule(info) == kind) != inverse]
    operator = "NOT IN" if inverse else "IN"
    return (f"j.publish_at IS NOT NULL AND j.source_id {operator} (SELECT value FROM json_each(?))",
            json.dumps(ids))


def _source_fields(info):
    enabled = info.get("enabled")
    return {
        "source_state": "enabled" if enabled is True else "disabled" if enabled is False else "unknown",
        **{field: info[field] if info.get(field) in SOURCE_FILTERS[field] else "unknown"
           for field in ("source_kind", "record_kind")},
    }


def _source_condition(filters):
    from jobradar.source_catalog import catalog

    # 快照可能比客户端目录新。全部条件要求 unknown 时反向排除已知项，
    # 让未登记的来源也能被查询。其他情况只接受目录中有明确依据的匹配。
    inverse = all(value == "unknown" for value in filters.values())
    selected = []
    for sid, info in catalog().items():
        fields = _source_fields(info)
        match = all(fields[key] == value for key, value in filters.items())
        if match != inverse:
            selected.append(sid)
    operator = "NOT IN" if inverse else "IN"
    return f"j.source_id {operator} (SELECT value FROM json_each(?))", json.dumps(selected)


def _source_annotations(conn, rows, *, clock=None):
    if not rows:
        return rows
    ids = sorted({row["source_id"] for row in rows})
    # 每个去重后的来源只需在 (source_id, ts) 索引倒序定位两次，
    # 避免对本页涉及来源的所有历史记录再做分区排序。
    history = {sid: (attempt, status, success) for sid, attempt, status, success in conn.execute(
        "SELECT requested.value, latest.ts, latest.status, "
        "(SELECT ts FROM source_run WHERE source_id=requested.value AND status='ok' "
        " ORDER BY ts DESC, id DESC LIMIT 1) "
        "FROM json_each(?) AS requested JOIN source_run AS latest "
        "ON latest.id=(SELECT id FROM source_run WHERE source_id=requested.value "
        " ORDER BY ts DESC, id DESC LIMIT 1)", (json.dumps(ids),))}
    clock = clock or now_ts()
    now = parse_ts(clock)
    today = shanghai_date(clock)
    from jobradar.source_catalog import catalog

    sources = catalog()
    business_day = date.fromisoformat(today)
    recent_text = lookback_since(2, now=clock)
    for row in rows:
        if "_text_present" in row:
            present = row.pop("_text_present")
            text_stamp = row.get("qualification_evidence", {}).get("text_observed_at")
            row["text_state"] = (
                "not_loaded" if present is None else "missing" if not present
                else "undated" if not text_stamp else "clock_skew" if text_stamp > clock
                else "older_than_48h" if text_stamp < recent_text else "fresh"
            )
            row["text_before_listing"] = (text_stamp < row["last_seen"]
                                          if present and text_stamp and row.get("last_seen") else None)
        attempt, status, stamp = history.get(row["source_id"], (None, None, None))
        success = parse_ts(stamp) if stamp else None
        observed = parse_ts(row["last_seen"]) if row.get("last_seen") else None
        source_future = success is not None and success > now
        job_future = observed is not None and observed > now
        age = (now - success).total_seconds() / 3600 if success and not source_future else None
        job_age = (now - observed).total_seconds() / 3600 if observed and not job_future else None
        stale = age is None or age > 48
        job_stale = job_age is None or job_age > 48
        not_seen = bool(success and observed and observed < success and not source_future)
        info = sources.get(row["source_id"], {})
        enabled = info.get("enabled")
        row.update(_source_fields(info))
        row["source_date_kind"] = _source_date_rule(info) if row.get("publish_at") else "missing"
        row.update(source_last_status=status, source_last_run=attempt,
                   source_last_ok=stamp, source_age_hours=round(age, 2) if age is not None else None,
                   source_stale=stale, source_enabled=enabled,
                   job_age_hours=round(job_age, 2) if job_age is not None else None,
                   job_stale=job_stale, not_seen_in_latest_success=not_seen,
                   availability=("closed" if row["closed_at"] else "expired" if row["apply_end"] and row["apply_end"] < today
                                 else "unconfirmed_disabled" if enabled is False
                                 else "unconfirmed_clock" if job_future or source_future
                                 else "unconfirmed_not_seen" if not_seen
                                 else "unconfirmed_stale" if stale or job_stale else "observed_recently"))
        row["availability_label"] = {
            "closed":"已下架", "expired":"已超过记录截止日",
            "unconfirmed_disabled":"历史记录，来源已暂停采集",
            "unconfirmed_not_seen":"历史记录，最新采集中未再次见到",
            "unconfirmed_clock": "观测时间晚于当前时间，需核对",
            "unconfirmed_stale":"历史记录，来源超过48小时未确认",
            "observed_recently":"最近观测到，投递前仍需核实官网",
        }[row["availability"]]
        row["source_tenant_peers"] = info.get("tenant_peers", [])
        warnings = []
        try:
            days_left = (date.fromisoformat(row["apply_end"]) - business_day).days if row["apply_end"] else None
        except ValueError:
            days_left = None
            warnings.append("无法解读记录的截止日，请回原站核实")
        row["days_to_deadline"] = days_left
        row["deadline_state"] = ("unknown" if days_left is None else "past" if days_left < 0 else
                                 "today" if not days_left else "upcoming")
        if days_left is not None and days_left >= 0:
            if row["closed_at"]:
                warnings.append("记录已下架，即使截止日未过也不能据此认定可投")
            elif days_left == 0:
                warnings.append("北京时间今天是记录截止日，具体时刻和可投状态请查原页")
        if enabled is False:
            warnings.append("该来源已暂停采集，历史记录继续展示；不能据此确认当前可投，也不表示岗位已关闭")
        elif job_future or source_future:
            warnings.append("观测时间晚于当前时间，请核对系统时间与快照时间")
        elif not_seen:
            warnings.append("该岗位在来源最近一次完整成功采集中未再次出现，仍保留历史记录；"
                            "不能据此确认当前可投，也不直接判定已下架，需打开原始链接核实")
        elif stale:
            warnings.append("该来源超过48小时未成功确认；这是历史观测，当前可投状态需核实原站")
        if row["source_state"] == "unknown":
            warnings.append("当前版本的来源目录没有该来源的启用信息，需核对原始链接")
        if status in {"failed", "rejected"}:
            reason = "失败" if status == "failed" else "被拒收"
            warnings.append(f"最近一次采集{reason}，保留此前的观测，投递前需核实")
        if row["source_tenant_peers"]:
            warnings.append("同一招聘租户还登记在其他来源下，岗位可能重复；跨来源数量不能直接相加")
        row["source_warnings"] = warnings
        _annotate_url(row, info)
    return rows


def _like(term: str) -> str:
    return "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _use_fts(conn, table: str, term: str) -> bool:
    # SQLite trigram LIKE 对 >=3 字符才有索引收益，且带 ESCAPE 时不能使用索引。
    # 百分号/下划线仍走旧的字面量匹配，不能把用户输入解释成通配符或 FTS 语法。
    if len(term) < 3 or "%" in term or "_" in term:
        return False
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
    if not exists:
        filename = next((r[2] for r in conn.execute("PRAGMA database_list") if r[1] == "main"), "")
        if not filename or os.environ.get("JOBRADAR_BUILD_SEARCH_INDEX") == "1":
            ensure_search_index(conn, table)
        exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
    return bool(exists)


def _title_ids(conn, term: str, candidate_ids=None) -> list[str]:
    if candidate_ids is not None:
        return [r[0] for r in conn.execute(
            "SELECT id FROM job WHERE id IN (SELECT value FROM json_each(?)) AND title LIKE ? ESCAPE '\\'",
            (json.dumps(sorted(candidate_ids)), _like(term)))]
    if _use_fts(conn, "job_fts", term):
        return [r[0] for r in conn.execute(
            "SELECT id FROM job WHERE rowid IN (SELECT rowid FROM job_fts WHERE title LIKE ?)",
            (f"%{term}%",))]
    return [r[0] for r in conn.execute("SELECT id FROM job WHERE title LIKE ? ESCAPE '\\'", (_like(term),))]


def _jd_ids(text_conn, term: str, candidate_ids=None) -> list[str]:
    """JD 原文（职责 + 要求）中包含 term 的岗位 id。ASCII 不区分大小写。"""
    if candidate_ids is not None:
        return [r[0] for r in text_conn.execute(
            "SELECT job_id FROM job_text WHERE job_id IN (SELECT value FROM json_each(?)) "
            "AND (description LIKE ? ESCAPE '\\' OR requirements LIKE ? ESCAPE '\\')",
            (json.dumps(sorted(candidate_ids)), _like(term), _like(term)))]
    from jobradar.compact_text import is_compact_text
    if is_compact_text(text_conn):
        # 每份独立正文只解压、匹配一次，再按索引映射回全部岗位关联。
        return [r[0] for r in text_conn.execute(
            "SELECT job_id FROM jd_ref WHERE body_id IN (SELECT id FROM jd_body WHERE "
            "json_extract(jobradar_unpack(payload),'$[0]') LIKE ? ESCAPE '\\' OR "
            "json_extract(jobradar_unpack(payload),'$[1]') LIKE ? ESCAPE '\\')",(_like(term),_like(term)))]
    if _use_fts(text_conn, "job_text_fts", term):
        # 两列分别使用索引，再取并集；不用会破坏索引优化的 ESCAPE 或拼接表达式。
        return [r[0] for r in text_conn.execute(
            "SELECT job_id FROM job_text WHERE rowid IN ("
            "SELECT rowid FROM job_text_fts WHERE description LIKE ? UNION "
            "SELECT rowid FROM job_text_fts WHERE requirements LIKE ?)", (f"%{term}%", f"%{term}%"))]
    return [r[0] for r in text_conn.execute(
        "SELECT job_id FROM job_text WHERE description LIKE ? ESCAPE '\\' "
        "OR requirements LIKE ? ESCAPE '\\'", (_like(term), _like(term)))]


def _term_evidence(terms, title, description, requirements):
    """Use SQLite LIKE's ASCII-only case folding, without moving Unicode offsets."""
    spans = []
    for term in terms:
        pattern = re.compile(re.escape(term), re.ASCII | re.I)
        for key, raw in (("description", description), ("requirements", requirements), ("title", title)):
            if raw and (match := pattern.search(raw)):
                left = max(0, match.start() - 40)
                right = min(len(raw), match.end() + 40)
                spans.append({"term": term, "field": key, "start": match.start(), "end": match.end(),
                              "context": raw[left:right], "clipped": left > 0 or right < len(raw)})
                break
    return spans


def _qualification_evidence(row, description, requirements, observed_at):
    from jobradar.normalize import degree_min_from_jd

    body = "\n".join(x for x in (description, requirements) if x)
    jd_degree = degree_min_from_jd(body)
    structured = normalize_degree(row.get("degree_min"))
    conflict = bool(structured and jd_degree and structured != jd_degree)
    excerpt = next((line.strip()[:240] for line in re.split(r"[\n。；]", body)
                    if jd_degree and jd_degree in line and any(
                        anchor in line for anchor in ("学历", "学位", "及以上", "以上", "任职", "要求"))), None)
    row["qualification_evidence"] = {
        "degree": {"structured": row.get("degree_min"), "jd": jd_degree,
                   "conflict": conflict, "excerpt": excerpt}, "text_observed_at": observed_at}
    warnings = []
    if conflict:
        warnings.append(f"学历字段「{row['degree_min']}」与正文候选要求「{jd_degree}」不一致；"
                        "不能仅凭字段判定符合或排除，需核实原始要求及正文观测时间")
    if row.get("recruit_type") == "social" and row.get("grad_year"):
        warnings.append("社招渠道也可能面向应届或毕业不久人群；渠道标签不等于投递资格，需读原文核实")
    row["field_warnings"] = warnings


def _annotate_qualifications(text_conn, rows, *, terms, with_text):
    if text_conn is None and not with_text:
        for row in rows:
            row["_text_present"] = None
        return
    if not rows:
        return
    texts = {r["job_id"]: r for r in text_conn.execute(
        "SELECT job_id,description,requirements,fetched_at FROM job_text "
        "WHERE job_id IN (SELECT value FROM json_each(?))", (json.dumps([r["id"] for r in rows]),))} if text_conn is not None else {}
    for row in rows:
        t = texts.get(row["id"])
        description = t["description"] if t else None
        requirements = t["requirements"] if t else None
        stamp = t["fetched_at"] if t else None
        row["_text_present"] = (None if text_conn is None else
                                bool((description or "").strip() or (requirements or "").strip()))
        _qualification_evidence(row, description, requirements, stamp)
        if terms:
            spans = _term_evidence(terms, row["title"], description, requirements)
            row["term_evidence"] = spans
            row["match"] = next((s["context"].replace("\n", " ") for s in spans if s["field"] != "title"), None)
        if with_text:
            row.update(description=description, requirements=requirements)
        if terms or with_text:
            row["text_observed_at"] = stamp


class CompanyMatch(NamedTuple):
    """`--company` 的解析结果。

    mode: exact(公司名全等) / alias(简称映射命中) / contains(唯一子串) / ambiguous(命中多家) / none(没有)
    只有 ids 非空时才代表"确定是这家"，其余情况一律 0 行 + 候选，由调用方把原因告诉用户。
    """

    mode: str
    ids: list[int]
    matched: list[str] = []
    candidates: list[str] = []
    alias_target: str | None = None

    def as_meta(self) -> dict:
        d = {"match": self.mode, "matched": self.matched}
        if self.candidates:
            d["candidates"] = self.candidates
        if self.alias_target:
            d["alias_target"] = self.alias_target
        return d


# 子串匹配时，查询词只比公司名少 1 个字的"前缀延伸"更像另一家公司（京东 → 京东方），不敢猜。
_PREFIX_TAIL_GUESS_LIMIT = 1


def _norm_name(s: str) -> str:
    """公司名归一化：全半角统一、去空白、ASCII 忽略大小写（vivo / ＶＩＶＯ）。"""
    return "".join(unicodedata.normalize("NFKC", s or "").split()).casefold()


def resolve_company(conn, term: str, *, contains: bool = False) -> CompanyMatch:
    """把用户写的公司词解析成库里的公司。

    顺序：全等 → 简称映射（taxonomy/company_aliases.yaml）→ 唯一子串（`contains=True` 才放开）。
    任何一步没把握就返回 0 行 + 候选，**绝不挑一家最像的顶上**：
    2026-10-24 外部评审发现 `--company 京东` 按子串命中「京东方」，200+ 行别家岗位
    被当作京东返回且毫无提示——查询层给出的错误答案比没有答案更有害。
    """
    term = (term or "").strip()
    if not term:
        return CompanyMatch("none", [])
    rows = conn.execute("SELECT id, name FROM company ORDER BY name").fetchall()
    names = match_names(term)
    target = names[1] if len(names) > 1 else None
    t = _norm_name(term)
    normalized = [(_norm_name(row["name"]), row) for row in rows]
    for value in names:
        key = _norm_name(value)
        hits = [row for norm, row in normalized if norm == key]
        if not hits:
            continue
        if len(hits) > 1:
            exact = [row for row in hits if row["name"] == value]
            if len(exact) != 1:
                return CompanyMatch("ambiguous", [], [], [row["name"] for row in hits],
                                    target if value != term else None)
            hits = exact
        hit = hits[0]
        if value == term:
            return CompanyMatch("exact", [hit["id"]], [hit["name"]])
        return CompanyMatch("alias", [hit["id"]], [hit["name"]], [], alias_target=target)
    # 已登记简称具有确定身份：全名未精确命中时，也不能用短词串到另一个集团。
    lookup = _norm_name(target) if target and not contains else t
    cands = [row for norm, row in normalized if lookup in norm]
    cand_names = [r["name"] for r in cands]
    if contains:
        return (CompanyMatch("contains", [r["id"] for r in cands], cand_names, [], target)
                if cands else CompanyMatch("none", [], [], [], target))
    if target:
        # 登记的是确定主体；仅有子公司或相近名称时保留候选，不自动更换主体。
        return CompanyMatch("ambiguous" if len(cands) > 1 else "none", [], [], cand_names, target)
    if not cands:
        return CompanyMatch("none", [], [], [], target)
    if len(cands) == 1:
        norm = _norm_name(cands[0]["name"])
        if norm.startswith(lookup) and len(norm) - len(lookup) <= _PREFIX_TAIL_GUESS_LIMIT:
            return CompanyMatch("none", [], [], cand_names, target)
        return CompanyMatch("contains", [cands[0]["id"]], cand_names, [], target)
    return CompanyMatch("ambiguous", [], [], cand_names, target)


def _company_sql(match: CompanyMatch) -> tuple[str, list]:
    """把解析结果变成 SQL 片段。没确定就 `0`：宁可 0 行，也不返回别家的岗位。"""
    if not match.ids:
        return "0", []
    return "c.id IN (" + ",".join("?" * len(match.ids)) + ")", list(match.ids)

_GROUP_FIELDS = ("company_id", "title", "cities", "recruit_type", "grad_year",
                 "degree_min", "apply_end", "department", "batch")


def _group_columns():
    return ["jobradar_city_set(j.cities)" if k == "cities" else "j." + k for k in _GROUP_FIELDS]


def _id_scope(values, name):
    if values is None:
        return None
    if not isinstance(values, (tuple, list)) or not 1 <= len(values) <= 100 or any(
            not isinstance(i, str) or not i.strip() or len(i) > 4096 or re.search(r"[\x00-\x1f\x7f]", i)
            for i in values):
        raise ValueError(f"{name} 需要 1 至 100 个原始岗位 ID")
    return list(dict.fromkeys(values))


def _page_offset(after):
    if after is None:
        return 0
    if not isinstance(after, str) or not re.fullmatch(r"[1-9][0-9]{0,11}\.[0-9a-f]{64}", after):
        raise ValueError("after 需要上次搜索返回的 next_page，请重新搜索")
    return int(after.partition(".")[0])


def _page_marker(query, stamp, position, anchor, total):
    # A consistency check for an accidental change of scope, never an access token.
    scope = {k: v for k, v in query.items() if k not in {"query_at", "limit"}}
    raw = json.dumps([scope, stamp, position, anchor, total], sort_keys=True, ensure_ascii=False)
    return f"{position}." + hashlib.sha256(raw.encode()).hexdigest()


def search_jobs(conn, *, company=None, category=None, city=None, recruit_type=None,
                grad_year=None, keyword=None, text=None, text_conn=None,
                include_closed=False, limit=50, contains=False, meta=None,
                dedupe=False, exclude_store=False, deadline_before=None,
                deadline_after=None, cities=None, exclude_cities=None,
                exclude_keywords=None, exclude_companies=None,
                include_unknown_grad_year=False, include_frontline=False,
                exclude_categories=None, observed_only=False, degree=None, sort_by=None,
                source_kind=None, record_kind=None, source_state=None, after=None,
                source_date_after=None, source_date_before=None, source_date_kind=None,
                missing_field=None, _with_text=False, _clock=None, focus=None, title_any=None, within_ids=None,
                variant_of=None, exclude_ids=None, latest_ok_only=False, first_seen_period=None, source_id=None,
                review_unknowns=False) -> list[dict]:
    """keyword 只匹配标题；text 为全文检索：空格分隔的每个词都须出现在标题或 JD 原文中（需要 text_conn）。

    meta 传入 dict 时写入 `company_match`（命中方式/候选），供 CLI/MCP 回显"这是猜的还是确定的"。
    dedupe=True 时把「同公司+同标题+同城市」的多条 req 折叠成一条，并给出 `variants`（原条数）。
    校招和实习查询默认过滤明确的一线门店、房产经纪标题，include_frontline=True可主动包含。
    exclude_store=True可对其他类型主动过滤；exclude_categories按固定职类及其已登记旧值排除。
    degree 按求职者学历初筛已标注最低要求，正文冲突须另行核实。recent 按最近观测，deadline 按截止日。
    """
    focus = _detail_options(focus, None)
    offset = _page_offset(after)
    if offset and meta is None:
        meta = {}
    if type(review_unknowns) is not bool or (review_unknowns and (
            missing_field is not None or include_unknown_grad_year
            or not (city or cities or grad_year or degree or deadline_after or deadline_before))):
        raise ValueError("review_unknowns 需要城市、届次、学历或截止日限定，不能与其他补查模式合用")
    gap_sql = {"degree_min": "jobradar_degree(j.degree_min) IS NULL",
               "grad_year": "j.grad_year IS NULL", "cities": "json_array_length(j.cities)=0",
               "apply_end": "j.apply_end IS NULL"}
    gaps = {}
    where, args, predicates = [], [], []
    def add(clause, *values, field=None):
        if review_unknowns and field in gap_sql:
            gaps[field] = gap_sql[field]
            clause = f"(({clause}) OR {gaps[field]})"
        where.append(clause)
        args.extend(values)
        predicates.append((clause, values, field))

    positive(limit)
    if degree is not None and degree not in DEGREES:
        raise ValueError("degree 必须是求职者的学历，可选大专、本科、硕士、博士")
    if sort_by is not None and sort_by not in ("deadline", "recent", "source_date"):
        raise ValueError("sort_by 请选择 deadline、recent 或 source_date")
    _date_parameter(source_date_after, "source_date_after")
    _date_parameter(source_date_before, "source_date_before")
    date_window = bool(source_date_after or source_date_before)
    if source_date_before and source_date_after and source_date_before < source_date_after:
        raise ValueError("来源日期范围起止颠倒")
    if source_date_kind is not None and source_date_kind not in SOURCE_DATE_KINDS:
        raise ValueError("source_date_kind 只支持 " + "、".join(SOURCE_DATE_KINDS))
    if source_date_kind == "missing" and date_window:
        raise ValueError("日期缺失不能同时限定来源日期范围")
    effective_sort = sort_by or ("deadline" if deadline_before or deadline_after else
                                 "source_date" if date_window else "first_seen")
    if type(dedupe) is not bool:
        raise ValueError("dedupe 必须为布尔值")
    if type(observed_only) is not bool:
        raise ValueError("observed_only 必须为布尔值")
    if type(latest_ok_only) is not bool:
        raise ValueError("latest_ok_only 必须为布尔值")
    observed_only = observed_only or latest_ok_only
    if observed_only and include_closed:
        raise ValueError("observed_only 与 include_closed 不能同时使用")
    source_filters = {}
    for key, value in (("source_kind", source_kind), ("record_kind", record_kind), ("source_state", source_state)):
        if value is not None:
            if not isinstance(value, str) or value not in SOURCE_FILTERS[key]:
                raise ValueError(f"{key} 只支持 {'、'.join(SOURCE_FILTERS[key])}")
            source_filters[key] = value
    if observed_only and source_state not in (None, "enabled"):
        raise ValueError("observed_only 只能与启用来源同时使用")
    if keyword is not None and (not isinstance(keyword, str) or not keyword.strip() or len(keyword) > 4096):
        raise ValueError("标题关键词必须是不超过4096字符的非空文本；不筛选时省略keyword")
    if type(include_frontline) is not bool or type(exclude_store) is not bool:
        raise ValueError("include_frontline 与 exclude_store 必须为布尔值")
    if include_frontline and exclude_store:
        raise ValueError("include_frontline 与 exclude_store 不能同时使用")
    _filter_domains(grad_year, recruit_type)
    _company_parameter(company)
    if category is not None and (not isinstance(category, str) or not category.strip()):
        raise ValueError("职类必须是非空文本")
    _date_parameter(deadline_before, "deadline_before")
    _date_parameter(deadline_after, "deadline_after")
    if deadline_before and deadline_after and deadline_before < deadline_after:
        raise ValueError("截止日范围起止颠倒")
    exclude_ids = _id_scope(exclude_ids, "exclude_ids")
    within_ids = _id_scope(within_ids, "within_ids")
    if title_any is not None:
        title_any = _text_list(title_any, "title_any")
        if not 1 <= len(title_any) <= 16:
            raise ValueError("title_any 至少提供1项，最多16项")
    cities = _text_list(cities, "cities")
    exclude_cities = _text_list(exclude_cities, "exclude_cities")
    exclude_keywords = _text_list(exclude_keywords, "exclude_keywords")
    exclude_companies = _text_list(exclude_companies, "exclude_companies")
    exclude_categories = _text_list(exclude_categories, "exclude_categories")
    if city and cities:
        raise ValueError("city 与 cities 不能同时指定；多城市使用 cities")
    if city is not None and (not isinstance(city, str) or not city.strip()):
        raise ValueError("city 必须是非空文本")
    if include_unknown_grad_year and grad_year is None:
        raise ValueError("include_unknown_grad_year 需要同时指定 grad_year")
    if missing_field is not None:
        if not isinstance(missing_field, str) or missing_field not in REVIEW_FIELDS:
            raise ValueError("missing_field 只支持 " + "、".join(REVIEW_FIELDS))
        supplied = {"degree": degree, "city": city or cities, "grad_year": grad_year,
                    "deadline": deadline_after or deadline_before}
        if supplied[missing_field]:
            raise ValueError(f"missing_field 需单独补查，请先移除{REVIEW_FIELDS[missing_field]}限定并保留其他条件")
    clock = _clock or now_ts()
    today = shanghai_date(clock)
    if meta is not None:
        meta.update(total=0, returned=0, truncated=False, empty_reason=None)
        # 调用方可复用同一个字典，上一轮筛选信息不能泄漏到下一轮。
        for key in ("company_match", "company_coverage", "category_match", "filter_coverage", "hints",
                    "excluded_company_matches", "text_match_semantics", "excluded_category_matches", "frontline_filter",
                    "degree_filter", "sort_by", "source_filters", "review_only", "shortlist", "first_seen_window", "variant_reference_found"):
            meta.pop(key, None)
        if sort_by:
            meta["sort_by"] = sort_by
    if not include_closed:
        add("j.closed_at IS NULL")
        # 快照可能早于今天：明示截止日一过就从当前岗位中隐藏，无需等该源再次成功抓取。
        # 这是查询过滤，不改 closed_at / miss_count，失败与拒收仍不能改变岗位状态。
        add("(j.apply_end IS NULL OR j.apply_end >= ?)", today)
    if first_seen_period is not None:
        window = event_window(period=first_seen_period, now=clock)
        add("j.first_seen BETWEEN ? AND ?", window["since"], window["until"])
        if meta is not None:
            meta["first_seen_window"] = window
    if source_id is not None:
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("source_id 必须是完整来源 ID")
        add("j.source_id = ?", source_id)
    if variant_of is not None:
        _id_scope([variant_of], "variant_of")
        if dedupe:
            raise ValueError("展开同组记录时请将 dedupe 设为 false（--no-dedupe），并传 variant_of")
        conn.create_function("jobradar_city_set", 1, _city_set, deterministic=True)
        columns = _group_columns()
        key = conn.execute("SELECT " + ", ".join(columns) + " FROM job j WHERE j.id=?", (variant_of,)).fetchone()
        if meta is not None:
            meta["variant_reference_found"] = key is not None
        if key is None:
            add("0")
        else:
            for column, value in zip(columns, key, strict=True):
                add(f"{column} IS ?", value)
    if exclude_ids:
        add("j.id NOT IN (SELECT value FROM json_each(?))", json.dumps(exclude_ids))
    if within_ids:
        encoded_ids = json.dumps(within_ids)
        add("j.id IN (SELECT value FROM json_each(?))", encoded_ids)
        if meta is not None:
            present = {r[0] for r in conn.execute(
                "SELECT id FROM job WHERE id IN (SELECT value FROM json_each(?))", (encoded_ids,))}
            meta["shortlist"] = {"unique": len(within_ids), "missing_ids": [i for i in within_ids if i not in present]}
    if source_filters:
        add(*_source_condition(source_filters))
        if meta is not None:
            meta["source_filters"] = source_filters
    if observed_only:
        from jobradar.source_catalog import catalog

        enabled = [sid for sid, info in catalog().items() if info.get("enabled") is True]
        if latest_ok_only:
            add("(j.source_id, j.last_seen) IN (SELECT r.source_id, r.ts FROM json_each(?) ids "
                "JOIN source_run r ON r.id=(SELECT id FROM source_run WHERE source_id=ids.value "
                "ORDER BY ts DESC, id DESC LIMIT 1) WHERE r.status='ok' AND r.ts BETWEEN ? AND ?)",
                json.dumps(enabled), lookback_since(2, now=clock), clock)
        else:
            add("(j.source_id, j.last_seen) IN (SELECT source_id, MAX(ts) FROM source_run "
                "WHERE status='ok' AND ts >= ? AND source_id IN (SELECT value FROM json_each(?)) "
                "GROUP BY source_id HAVING MAX(ts) <= ?)", lookback_since(2, now=clock), json.dumps(enabled), clock)
    frontline_mode = ("exclude" if exclude_store else "include" if include_frontline else
                      "auto_campus_intern" if recruit_type in {"campus", "intern"} else "off")
    frontline_clause = None
    if frontline_mode in {"exclude", "auto_campus_intern"}:
        conn.create_function("jobradar_frontline", 1, _frontline_title, deterministic=True)
        frontline_clause = "jobradar_frontline(j.title)=0"
    if company:
        match = resolve_company(conn, company, contains=contains)
        clause, company_args = _company_sql(match)
        add(clause, *company_args)
        if meta is not None:
            meta["company_match"] = match.as_meta()
    if category:
        category_match = _category_match(conn, category)
        clause, values = _category_filter(category_match)
        add(clause, *values)
        if meta is not None:
            meta["category_match"] = category_match
    excluded_categories = {}
    for term in exclude_categories:
        matched = _category_match(conn, term)
        if not matched["matched"]:
            raise ValueError(f"不支持排除职类「{term}」，请使用固定职类词表")
        excluded_categories[term] = matched
        clause, values = _category_filter(matched)
        add(f"NOT COALESCE({clause}, 0)", *values)
    if excluded_categories and meta is not None:
        meta["excluded_category_matches"] = excluded_categories
    wanted_cities = [city.strip()] if city else cities
    if wanted_cities:
        labels = sorted({label for c in wanted_cities for label in (c.removesuffix("市"), c.removesuffix("市") + "市")})
        add("EXISTS (SELECT 1 FROM json_each(j.cities) WHERE value IN (SELECT value FROM json_each(?)))",
            json.dumps(labels), field="cities")
    if exclude_cities:
        labels = sorted({label for c in exclude_cities for label in (c.removesuffix("市"), c.removesuffix("市") + "市")})
        add("NOT EXISTS (SELECT 1 FROM json_each(j.cities) WHERE value IN (SELECT value FROM json_each(?)))",
            json.dumps(labels))
    for word in exclude_keywords:
        add("j.title NOT LIKE ? ESCAPE '\\'", _like(word))
    excluded_matches = {}
    for name in exclude_companies:
        excluded = resolve_company(conn, name)
        if excluded.mode == "ambiguous":
            raise ValueError(f"排除公司「{name}」不唯一，请写完整名称：{'、'.join(excluded.candidates)}")
        excluded_matches[name] = excluded.as_meta()
        if excluded.ids:
            clause, values = _company_sql(excluded)
            add(f"NOT ({clause})", *values)
    if meta is not None and excluded_matches:
        meta["excluded_company_matches"] = excluded_matches
    if recruit_type:
        add("j.recruit_type = ?", recruit_type)
    if grad_year:
        add("(j.grad_year = ? OR j.grad_year IS NULL)" if include_unknown_grad_year else "j.grad_year = ?",
            grad_year, field="grad_year")
    if keyword:
        add("j.title LIKE ? ESCAPE '\\'", _like(keyword))
    if title_any:
        add("(" + " OR ".join(["j.title LIKE ? ESCAPE '\\'"] * len(title_any)) + ")",
            *(_like(term) for term in title_any))
    if degree or missing_field == "degree":
        conn.create_function("jobradar_degree", 1, normalize_degree, deterministic=True)
    if missing_field:
        add({"degree": "jobradar_degree(j.degree_min) IS NULL",
             "grad_year": "j.grad_year IS NULL",
             "city": "json_array_length(j.cities) = 0",
             "deadline": "j.apply_end IS NULL"}[missing_field])
    if degree:
        accepted = DEGREES[:DEGREES.index(degree) + 1]
        add("jobradar_degree(j.degree_min) IN (SELECT value FROM json_each(?))",
            json.dumps(accepted), field="degree_min")
    # 截止日筛选：只有「确实知道截止日」的岗位才参与比较。
    # 没有截止日的岗位（北森门户全部、大易的长期开放岗）不能被当成「已过期」排除，
    # 也不能被当成「还在招」放进 --deadline-after 的结果——两种都会误导用户。
    if deadline_before:
        add("j.apply_end IS NOT NULL AND j.apply_end <= ?", deadline_before, field="apply_end")
    if deadline_after:
        add("j.apply_end IS NOT NULL AND j.apply_end >= ?", deadline_after, field="apply_end")
    if gaps:
        add("(" + " OR ".join(gaps.values()) + ")")
    if source_date_kind:
        add(*_source_date_filter(source_date_kind), field="publish_at")
    if source_date_after:
        add("j.publish_at >= ?", source_date_after, field="publish_at")
    if source_date_before:
        add("j.publish_at <= ?", source_date_before, field="publish_at")
    if frontline_clause:
        # 先按公司、城市、类型等条件缩小范围，避免对整库先做标题规则。
        add(frontline_clause, field="frontline")
    if text is not None and (not isinstance(text, str) or not text.strip() or len(text) > 4096):
        raise ValueError("全文检索必须为不超过4096字符的非空文本；不筛选时省略text")
    terms = sorted(dict.fromkeys(text.split()), key=len, reverse=True) if text else []
    if len(terms) > 16:
        raise ValueError("全文检索最多包含 16 个不同的词")
    if terms and text_conn is None:
        raise ValueError("全文检索需要 JD 原文库 jd_text.db")
    candidates = None
    scoped = False
    from_sql = " FROM job j JOIN company c ON c.id = j.company_id"
    if (terms and os.environ.get("JOBRADAR_BUILD_SEARCH_INDEX") != "1"
            and any((source_id, variant_of, first_seen_period, within_ids, company, category, city, recruit_type, grad_year, keyword, title_any,
                     deadline_before, deadline_after, date_window, source_date_kind, missing_field, exclude_store, cities, exclude_cities,
                     exclude_keywords, exclude_companies, exclude_categories, observed_only, degree, source_filters))):
        # 只在集合足够小时使用主键读取；较大集合继续原路径，不截断匹配结果。
        with closing(conn.execute("SELECT j.id" + from_sql + " WHERE " + " AND ".join(where), args)) as cursor:
            eligible = cursor.fetchmany(10001)
        if len(eligible) <= 10000:
            candidates = {row[0] for row in eligible}
            scoped = True
    for t in terms:
        narrowed = candidates
        if not scoped and candidates is not None and _use_fts(conn, "job_fts", t) and _use_fts(text_conn, "job_text_fts", t):
            narrowed = None  # 已有索引时复用索引；未建索引时只检查上一词留下的候选。
        matching = set(_title_ids(conn, t, narrowed)) | set(_jd_ids(text_conn, t, narrowed))
        candidates = matching if candidates is None else candidates & matching
        if not candidates:
            break
    if terms:
        add("j.id IN (SELECT value FROM json_each(?))", json.dumps(sorted(candidates)))
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    def order_by(alias):
        tail = f"{alias}.first_seen DESC, {alias}.id"
        if effective_sort == "recent":
            return f"{alias}.last_seen DESC, " + tail
        if effective_sort == "source_date":
            return f"{alias}.publish_at IS NULL, {alias}.publish_at DESC, " + tail
        if effective_sort == "deadline":
            return f"{alias}.apply_end IS NULL, {alias}.apply_end, " + tail
        return tail

    # Re-read the previous last row to check the boundary. OFFSET is applied
    # after folding. A cursor only works with the original effective filters.
    page_sql = "LIMIT ? OFFSET ?" if offset else "LIMIT ?"
    bound = [limit + 1, offset - 1] if offset else [limit]
    if dedupe:
        # ATS 上同一个岗位常开成多条 req（同公司+同标题+同城市），全库实测 9.2% 是这种重复。
        # 优先保留最近实际观测的记录，再以首次发现时间和ID稳定排序；不能用已消失的旧记录代表仍出现的同组记录。
        # 城市是集合：JSON 元素顺序或重复标签不能把同岗拆成多个去重组。
        conn.create_function("jobradar_city_set", 1, _city_set, deterministic=True)
        part = "PARTITION BY " + ", ".join(_group_columns())
        # 只对排名所需字段排序。折叠后的总数在 LIMIT 前统计一次，其余字段只查当页。
        total_column = ", COUNT(*) OVER () AS _total" if meta is not None else ""
        total_result = ", page._total" if meta is not None else ""
        sql = (f"WITH ranked AS (SELECT j.rowid AS rid, j.id, j.apply_end, j.publish_at, j.last_seen, j.first_seen,"
               f" COUNT(*) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS variants,"
               f" ROW_NUMBER() OVER w AS rn {from_sql}{where_sql}"
               f" WINDOW w AS ({part} ORDER BY j.last_seen DESC, j.first_seen, j.id)),"
               f" page AS (SELECT *{total_column} FROM ranked WHERE rn=1 ORDER BY {order_by('ranked')} {page_sql})"
               f" SELECT {_JOB_COLS}, page.variants{total_result} FROM page"
               " JOIN job j ON j.rowid=page.rid JOIN company c ON c.id=j.company_id"
               f" ORDER BY {order_by('page')}")
    else:
        sql = f"SELECT {_JOB_COLS}{from_sql}{where_sql}"
        sql += f" ORDER BY {order_by('j')} {page_sql}"
    rows = [_job_dict(r) for r in conn.execute(sql, [*args, *bound])]
    if meta is not None:
        total = len(rows) + max(0, offset - 1)
        if dedupe:
            for row in rows:
                total = row.pop("_total")
        elif len(rows) == bound[0]:
            total = conn.execute("SELECT COUNT(*)" + from_sql + where_sql, args).fetchone()[0]
        if offset:
            if len(rows) < 2:
                raise ValueError("上次的位置已失效，请按当前条件重新搜索")
            anchor = rows.pop(0)["id"]
        meta.update(total=total, returned=len(rows), truncated=total > len(rows))
        if company:
            clause, company_args = _company_sql(match)
            recorded, visible = conn.execute(
                "SELECT COUNT(*), SUM(j.closed_at IS NULL AND (j.apply_end IS NULL OR j.apply_end>=?)) "
                f"FROM job j JOIN company c ON c.id=j.company_id WHERE {clause}",
                [today, *company_args]).fetchone()
            meta["company_coverage"] = {"indexed": bool(match.ids), "recorded_jobs": recorded,
                                        "visible_jobs": visible or 0}
            if not rows:
                meta["empty_reason"] = ("company_ambiguous" if match.mode == "ambiguous" else
                                        "company_not_indexed" if not match.ids else
                                        "no_current_jobs" if not visible else "no_matching_jobs")
        elif not rows:
            meta["empty_reason"] = "no_matching_jobs"
        hints = empty_result_hints(rows, company_match=meta.get("company_match"), grad_year=grad_year, city=city)
        if terms:
            meta["text_match_semantics"] = "literal_terms"
            hints.append("关键词命中不代表满足资格：正文可能包含否定、优先或更高的最低要求，需读原文逐项核实")
        if not rows and source_id:
            hints.append("限定来源后无匹配，可用 data_status 按完整 source_id 核对历史观测与关联主体")
        if not rows and source_filters:
            hints.append("当前来源或记录类型筛选下没有结果，可去掉该条件核对来源目录未确认的记录")
        if not rows and cities:
            hints.append("城市并集没有匹配记录；这不表示这些城市没有招聘，可去掉城市条件核实未标注工作地的候选")
        if category and category_match["match"] == "none":
            hints.append(f"职类「{category}」不在支持的词表中；可用 category_match.available 选择具体职类，"
                         "或改用标题关键词/正文检索，不会自动放宽为整个大类")
        if category and category_match.get("title_term"):
            hints.append(f"已在机械/电气职类内筛选标题明写「{category_match['title_term']}」的岗位")
        if review_unknowns:
            meta["review_only"] = True
            hints.append("仅返回至少一项筛选字段缺失且其余已知字段通过初筛的待核实记录，缺失项见 review_fields")
        if missing_field:
            meta["review_only"] = True
            hints.append(f"仅补查{REVIEW_FIELDS[missing_field]}缺失或无法归类的记录，单列为待核实，不能据此认定符合")
        if date_window or source_date_kind or effective_sort == "source_date":
            hints.append("来源日期根据本版适配器区分发布、更新、混用或公告，不能直接作为雇主首次发布日期")
        coverage = {}
        for field, label, enabled in (("cities", "工作城市", bool(wanted_cities)),
                                       ("degree_min", "学历", degree is not None),
                                       ("grad_year", "届次", grad_year is not None),
                                       ("publish_at", "来源日期", date_window or bool(source_date_kind)),
                                       ("apply_end", "截止日", bool(deadline_before or deadline_after))):
            if not enabled or review_unknowns:
                continue
            if terms:
                info = {"total": None, "known": None, "unknown": None, "unit": "records",
                        "scope": "not_counted_for_fulltext"}
                hints.append(f"本次{label}筛选只按已标注字段判断；正文检索未复算放宽后的缺失数量，"
                             f"不能把结果当作全部机会；可去掉{label}条件对照查询")
            else:
                scoped = [(clause, values) for clause, values, tag in predicates if tag != field]
                scoped_sql = " WHERE " + " AND ".join(clause for clause, _ in scoped) if scoped else ""
                expr = {"degree_min": "jobradar_degree(j.degree_min)",
                        "cities": "NULLIF(json_array_length(j.cities), 0)"}.get(field, f"j.{field}")
                n, known = conn.execute(
                    f"SELECT COUNT(*),COALESCE(SUM({expr} IS NOT NULL),0)" + from_sql + scoped_sql,
                    [v for _, values in scoped for v in values]).fetchone()
                info = {"total": n, "known": known, "unknown": n-known, "unit": "records",
                        "scope": "other_filters"}
                if n-known:
                    hints.append(f"保留其他条件、去掉{label}筛选时有{n}条记录，其中{n-known}条未标注{label}；"
                                 "未知不等于不符合，也不等于符合；记录数未折叠")
            coverage[field] = info
        if coverage:
            meta["filter_coverage"] = coverage
        if degree and not review_unknowns:
            hints.append("学历按已标注的最低要求初筛，未识别的学历不纳入；字段与正文冲突时需核实，"
                         "可移除学历条件对照查询，避免漏掉标注错误的岗位")
        if first_seen_period:
            hints.append("按北京时间首次收录筛选，不代表雇主首次发布、重开或来源本轮更新")
        if latest_ok_only:
            hints.append("进一步要求最近一次采集尝试成功，排除最近失败和保护性拒收的来源")
        if observed_only:
            hints.append("仅含过去48小时内启用来源最近一次成功采集中仍出现的岗位，投递前请核实招聘原文")
        if include_unknown_grad_year:
            hints.append("已同时返回届次未标注候选；grad_year_match=unknown需要另行核实，不能宣称符合届次")
        if exclude_cities:
            hints.append("排除城市按岗位列出的任一城市执行；城市缺失仍未知，不能据此保证工作地符合要求")
        if exclude_keywords:
            hints.append("排除关键词仅匹配标题字面量，不代表已排除正文中的资格要求或语义相近岗位")
        if exclude_ids:
            hints.append("只排除指定记录，其他来源或同组的不同 ID 仍可能出现；请复核公司、标题和链接")
        if excluded_categories:
            hints.append("职类排除只按已标注的大类、子类及登记旧值执行；职类缺失仍可能包含相关岗位，需要核实标题和原文")
        removed = 0
        scope = "other_filters"
        if frontline_clause:
            if terms:
                removed, scope = None, "not_counted_for_fulltext"
            else:
                scoped = [(clause, values) for clause, values, tag in predicates if tag != "frontline"]
                scoped_sql = " WHERE " + " AND ".join(clause for clause, _ in scoped) if scoped else " WHERE 1"
                removed = conn.execute("SELECT COUNT(*)" + from_sql + scoped_sql + f" AND NOT ({frontline_clause})",
                                       [v for _, values in scoped for v in values]).fetchone()[0]
            amount = f"{removed}条记录" if removed is not None else "符合标题规则的候选（正文检索未复算数量）"
            hints.append(f"已按标题过滤一线门店、房产经纪岗位：{amount}；标题规则不判断资格或合同性质，"
                         "需包含时使用--include-frontline（MCP: include_frontline=true）；不能与exclude_store同时使用")
        meta["frontline_filter"] = {"mode":frontline_mode, "excluded_records":removed,
                                    "unit":"records", "scope":scope}
        for name, info in excluded_matches.items():
            if info["match"] == "none":
                hints.append(f"排除公司「{name}」未精确匹配收录主体，未移除相近名称公司；需核实名称")
        if hints:
            meta["hints"] = hints
        meta["count_unit"] = "folded_groups" if dedupe else "records"
        # Retain the effective search criteria alongside the results, even for
        # zero matches. Only query fields belong here, never paths or DB handles.
        criteria = dict(
            focus=focus, variant_of=variant_of, within_ids=within_ids, company=company, category=category, keyword=keyword, text=text, cities=wanted_cities,
            exclude_cities=exclude_cities, exclude_companies=exclude_companies, exclude_keywords=exclude_keywords,
            exclude_categories=exclude_categories, recruit_type=recruit_type, grad_year=grad_year,
            source_date_after=source_date_after, source_date_before=source_date_before,
            source_date_kind=source_date_kind, missing_field=missing_field, review_unknowns=review_unknowns,
            source_id=source_id, first_seen_period=first_seen_period, latest_ok_only=latest_ok_only,
            exclude_ids=exclude_ids, title_any=title_any,
            degree=degree, deadline_before=deadline_before, deadline_after=deadline_after, **source_filters,
        )
        meta["query"] = {
            "query_at": clock, "as_of_date": today, "limit": limit, "dedupe": dedupe,
            "sort_by": effective_sort,
            "frontline_mode": frontline_mode, "observed_only": observed_only, "include_closed": include_closed,
            "include_unknown_grad_year": include_unknown_grad_year, "contains": contains,
            **{key: value for key, value in criteria.items() if value},
        }
        end = offset + len(rows)
        meta["page"] = {"first": offset + 1 if rows else None, "last": end or None, "remaining": total - end}
        meta["next_page"] = None
        if offset or (end < total and not _with_text):
            stamp = data_as_of(conn)
            if offset and after != _page_marker(meta["query"], stamp, offset, anchor, total):
                raise ValueError("搜索条件、日期、数据时间或结果位置发生变化，请重新搜索")
            if end < total:
                meta["next_page"] = _page_marker(meta["query"], stamp, end, rows[-1]["id"], total)
    if grad_year is not None:
        for row in rows:
            row["grad_year_match"] = "unknown" if row["grad_year"] is None else "explicit"
    if review_unknowns:
        for row in rows:
            missing = {"cities": not row["cities"], "degree_min": normalize_degree(row["degree_min"]) is None,
                       "grad_year": row["grad_year"] is None, "apply_end": row["apply_end"] is None}
            labels = {"cities": "city", "degree_min": "degree", "grad_year": "grad_year", "apply_end": "deadline"}
            row["review_fields"] = [labels[k] for k in gaps if missing[k]]
    if missing_field:
        for row in rows:
            row["review_field"] = missing_field
    _annotate_qualifications(text_conn, rows, terms=terms, with_text=_with_text or bool(focus))
    if focus:
        for row in rows:
            _focused_passages(row, focus)
    if degree:
        for row in rows:
            conflict = row.get("qualification_evidence", {}).get("degree", {}).get("conflict")
            row["degree_match"] = ("unknown" if "degree" in row.get("review_fields", []) else
                                   "conflict" if conflict else "structured")
        if meta is not None:
            meta["degree_filter"] = {"candidate": degree, "basis": "degree_min",
                                     "returned_conflicts": sum(r["degree_match"] == "conflict" for r in rows)}
    return _source_annotations(conn, rows, clock=clock)


PERIODS = ("today", "yesterday", "this_week", "last_week", "this_month", "last_month")


def event_window(*, days=None, period=None, start_date=None, end_date=None, now=None) -> dict:
    """Resolve the user's window once. UTC event timestamps have one-second precision."""
    clock = now or now_ts()
    explicit = start_date is not None or end_date is not None
    if sum((days is not None, period is not None, explicit)) > 1:
        raise ValueError("days、period 与明确日期范围只能选择一种")
    base = {"timezone": "Asia/Shanghai", "query_at": clock, "inclusive": True}
    if not explicit and period is None:
        n = days if days is not None else 7
        return {**base, "period": "rolling", "days": n, "since": lookback_since(n, now=clock), "until": clock}
    today = date.fromisoformat(shanghai_date(clock))
    one = timedelta(days=1)
    if explicit:
        if start_date is None or end_date is None:
            raise ValueError("请同时指定 start_date 和 end_date")
        _date_parameter(start_date, "start_date")
        _date_parameter(end_date, "end_date")
        start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
        if start > end or end > today or (end - start).days >= 3660:
            raise ValueError("日期须依次排列、不超过北京时间今天，跨度最多 3660 天")
        period = "range"
    else:
        if period not in PERIODS:
            raise ValueError("period 请选择 " + "、".join(PERIODS))
        start = end = today
        if period == "yesterday":
            start = end = today - one
        elif period in ("this_week", "last_week"):
            start = today - timedelta(days=today.weekday())
            if period == "last_week":
                start, end = start - timedelta(days=7), start - one
        elif period in ("this_month", "last_month"):
            start = today.replace(day=1)
            if period == "last_month":
                end = start - one
                start = end.replace(day=1)
    if start == date.min:
        raise ValueError("起始日超出可查询范围")
    since = (start - one).isoformat() + "T16:00:00Z"
    until = clock if end == today else end.isoformat() + "T15:59:59Z"
    return {**base, "period": period, "start_date": start.isoformat(), "end_date": end.isoformat(),
            "since": since, "until": until}


def _observation_coverage(conn, names, recruit_type, *, since, until):
    """Describe recorded source activity, never infer that an employer had no openings."""
    span = {"basis": "source_runs", "status": "unknown", "sources": 0, "sources_with_success": 0,
            "attempts": 0, "days": None, "days_with_success": 0, "days_all_sources": 0,
            "last_success": None, "last_success_before": None}
    if not since:
        return span
    start = date.fromisoformat(shanghai_date(since))
    end = date.fromisoformat(shanghai_date(until))
    span["days"] = (end - start).days + 1
    if not names:
        return span
    # No association earlier than the first matching record. A shared feed being
    # fetched still does not prove that a particular job appeared on that day.
    result = conn.execute("""
        WITH linked AS (
            SELECT j.source_id, MIN(j.first_seen) AS earliest
            FROM company c JOIN job j ON j.company_id=c.id
            WHERE c.name IN (SELECT value FROM json_each(:names)) AND j.first_seen<=:until
              AND (:kind IS NULL OR j.recruit_type=:kind) GROUP BY j.source_id
        ), observed AS (
            SELECT s.source_id, s.ts, s.status FROM linked l JOIN source_run s ON s.source_id=l.source_id
            WHERE s.ts BETWEEN l.earliest AND :until
        ), daily AS (
            SELECT date(ts,'+8 hours') AS day, COUNT(DISTINCT source_id) AS sources
            FROM observed WHERE ts>=:since AND status='ok' GROUP BY day
        )
        SELECT (SELECT COUNT(*) FROM linked),
               COUNT(DISTINCT CASE WHEN ts>=:since AND status='ok' THEN source_id END),
               COUNT(CASE WHEN ts>=:since THEN 1 END),
               MAX(CASE WHEN ts>=:since AND status='ok' THEN ts END),
               MAX(CASE WHEN ts<:since AND status='ok' THEN ts END),
               (SELECT COUNT(*) FROM daily),
               (SELECT COUNT(*) FROM daily WHERE sources=(SELECT COUNT(*) FROM linked))
        FROM observed
    """, {"names": json.dumps(names), "kind": recruit_type, "since": since, "until": until}).fetchone()
    sources, active, attempts, last, before, days, complete = result
    if sources:
        span.update(sources=sources, sources_with_success=active, attempts=attempts,
                    last_success=last, last_success_before=before, days_with_success=days,
                    days_all_sources=complete,
                    status="no_success" if not active else "daily_activity" if complete == span["days"] else "partial")
    return span


def change_report(conn, *, company=None, days=None, period=None, start_date=None, end_date=None,
                  types=None, by=None, limit=200, contains=False, now=None, recruit_type=None):
    """Group after filtering. The event log retains IDs, not a copy of old job fields."""
    if by not in (None, "category", "company"):
        raise ValueError("by 仅支持 category 或 company")
    window = event_window(days=days, period=period, start_date=start_date, end_date=end_date, now=now)
    bounds = {key: window[key] for key in ("since", "until")}
    meta = {**bounds, "window": window, "classification_basis": "current_record"}
    if recruit_type is not None:
        meta["recruit_type"] = recruit_type
    if by:
        meta["by"] = by
    if by == "category":
        if types is not None and types not in (["open"], ("open",)):
            raise ValueError("按职类统计只计算首次收录的 open 事件。要查其他事件，请移除 --by category")
        meta["count_unit"] = "categories"
        rows = new_jobs_by_category(conn, company=company, limit=limit, contains=contains,
                                    recruit_type=recruit_type, meta=meta, **bounds)
    else:
        meta["count_unit"] = "companies" if by else "events"
        rows = recent_changes(conn, company=company, types=types, limit=limit, contains=contains,
                              recruit_type=recruit_type, by_company=by == "company", meta=meta, **bounds)
    if company:
        meta["observation_coverage"] = _observation_coverage(
            conn, meta["company_match"]["matched"], recruit_type, **bounds)
    return rows, meta


def _event_scope(conn, since, until, company, contains, recruit_type, types, meta):
    _company_parameter(company)
    _filter_domains(recruit_type=recruit_type)
    if types is not None and (not isinstance(types, (list, tuple)) or not types
            or any(not isinstance(t, str) or t not in EVENT_TYPES for t in types)):
        raise ValueError("types 必须是非空列表，可用 open、close、change、reopen；下架使用 close")
    where, args = ["e.ts >= ?"], [since]
    if until is not None:
        where.append("e.ts <= ?")
        args.append(until)
    if recruit_type is not None:
        where.append("j.recruit_type = ?")
        args.append(recruit_type)
    if meta is not None:
        for field in ("company_match", "distinct_jobs", "matching_events"):
            meta.pop(field, None)
    if company:
        match = resolve_company(conn, company, contains=contains)
        clause, company_args = _company_sql(match)
        where.append(clause)
        args += company_args
        if meta is not None:
            meta["company_match"] = match.as_meta()
    if types:
        values = list(dict.fromkeys(types))
        where.append(f"e.type IN ({','.join('?' * len(values))})")
        args += values
    return (" FROM job_event e JOIN job j ON j.id = e.job_id JOIN company c ON c.id = j.company_id"
            " WHERE " + " AND ".join(where)), args


def _event_counts(meta, total, returned, matching_events):
    if meta is not None:
        meta.update(total=total, returned=returned, truncated=total > returned, matching_events=matching_events)


def recent_changes(conn, *, since, until=None, company=None, types=None, limit=200,
                   contains=False, meta=None, recruit_type=None, by_company=False) -> list[dict]:
    positive(limit)
    scope, args = _event_scope(conn, since, until, company, contains, recruit_type, types, meta)
    out = []
    if by_company:
        sql = """SELECT c.name AS company, COUNT(*) AS n, COUNT(DISTINCT e.job_id) AS distinct_jobs,
                  MAX(e.ts) AS latest_event_at, SUM(e.type='open') AS n_open, SUM(e.type='close') AS n_close,
                  SUM(e.type='change') AS n_change, SUM(e.type='reopen') AS n_reopen,
                  COUNT(*) OVER () AS groups_total, SUM(COUNT(*)) OVER () AS events_total,
                  SUM(COUNT(DISTINCT e.job_id)) OVER () AS jobs_total""" + scope
        sql += " GROUP BY c.id ORDER BY n DESC, c.name LIMIT ?"
        total = events = jobs = 0
        for row in conn.execute(sql, [*args, limit]):
            total, events, jobs = row["groups_total"], row["events_total"], row["jobs_total"]
            item = {key: row[key] for key in ("company", "n", "distinct_jobs", "latest_event_at")}
            item["by_type"] = {k: row["n_" + k] for k in sorted(EVENT_TYPES) if row["n_" + k]}
            out.append(item)
        _event_counts(meta, total, len(out), events)
        if meta is not None:
            meta["distinct_jobs"] = jobs
        return out

    from jobradar.source_catalog import catalog

    sql = """SELECT e.ts, e.type, e.job_id, e.diff, c.name AS company, j.title, j.url,
                    j.source_id, j.recruit_type""" + scope + " ORDER BY e.ts DESC, e.id DESC LIMIT ?"
    sources = catalog()
    for r in conn.execute(sql, [*args, limit]):
        d = dict(r)
        d["diff"] = json.loads(d["diff"]) if d["diff"] else None
        info = sources.get(d["source_id"], {})
        _annotate_url(d, info)
        d.update(_source_fields(info))
        out.append(d)
    if meta is not None:
        total = len(out) if len(out) < limit else conn.execute("SELECT COUNT(*)" + scope, args).fetchone()[0]
        _event_counts(meta, total, len(out), total)
    return out


def new_jobs_by_category(conn, *, since, until=None, limit=20, company=None, contains=False,
                         meta=None, recruit_type=None) -> list[dict]:
    """Aggregate first observations using the current category. Reopens are separate."""
    positive(limit)
    scope, args = _event_scope(conn, since, until, company, contains, recruit_type, ["open"], meta)
    sql = """SELECT COALESCE(NULLIF(j.category, ''), '未分类') AS category, COUNT(*) AS n,
                    COUNT(*) OVER () AS groups_total, SUM(COUNT(*)) OVER () AS events_total""" + scope
    sql += " GROUP BY 1 ORDER BY n DESC, 1 LIMIT ?"
    out = []
    total = events = 0
    for row in conn.execute(sql, [*args, limit]):
        out.append({"category": row["category"], "n": row["n"]})
        total, events = row["groups_total"], row["events_total"]
    _event_counts(meta, total, len(out), events)
    return out


def company_trend(conn, company, *, until, step_days=7, contains=False, meta=None,
                  recruit_type=None, start_date=None, end_date=None) -> list[dict]:
    """Reconstruct active intervals from state events and apply the recorded deadline."""
    positive(step_days, "step_days")
    if step_days > 366:
        raise ValueError("step_days 不能超过 366")
    _company_parameter(company)
    _filter_domains(recruit_type=recruit_type)
    if start_date is not None or end_date is not None:
        event_window(start_date=start_date, end_date=end_date, now=until)
    match = resolve_company(conn, company, contains=contains)
    scope = {"timezone": "Asia/Shanghai", "count_unit": "records", "recruit_type": recruit_type,
             "step_days": step_days, "requested_start": start_date, "requested_end": end_date,
             "first_observation": None, "sample_start": None, "sample_end": None, "history_short": False,
             "records_without_state_events": 0, "classification_basis": "current_record",
             "deadline_basis": "current_record"}
    if meta is not None:
        meta.update(company_match=match.as_meta(), trend_scope=scope)
    clause, args = _company_sql(match)
    if recruit_type:
        clause += " AND j.recruit_type=?"
        args.append(recruit_type)
    rows = conn.execute(
        "SELECT j.id, j.first_seen, j.closed_at, j.apply_end FROM job j JOIN company c ON c.id=j.company_id"
        f" WHERE {clause} AND j.first_seen<=?", (*args, until)).fetchall()
    day = lru_cache(maxsize=4096)(shanghai_date)
    earliest = day(min(row["first_seen"] for row in rows)) if rows else None
    if meta is not None:
        first = start_date or earliest
        since = (date.fromisoformat(first) - timedelta(days=1)).isoformat() + "T16:00:00Z" if first else None
        boundary = min(until, end_date + "T15:59:59Z") if end_date else until
        meta["observation_coverage"] = _observation_coverage(
            conn, match.matched, recruit_type, since=since, until=boundary)
    if not rows:
        return []
    start = max(start_date or earliest, earliest)
    end = end_date or day(until)
    scope.update(first_observation=earliest, history_short=bool(start_date and start_date < earliest))
    if start > end:
        return []
    begin = date.fromisoformat(start)
    span = (date.fromisoformat(end) - begin).days
    points = [(begin + timedelta(days=n)).isoformat() for n in range(0, span + 1, step_days)]
    if points[-1] != end:
        points.append(end)
    scope.update(sample_start=start, sample_end=end)

    # Use the last state on each Beijing day, up to the actual query time.
    # A first reopen without an open can follow an already expired import.
    # Full timestamps and event IDs break ties before mapping changes to days.
    events = defaultdict(list)
    for job_id, ts, kind in conn.execute(
            "SELECT e.job_id, e.ts, e.type FROM job j JOIN company c ON c.id=j.company_id"
            f" JOIN job_event e ON e.job_id=j.id WHERE {clause}"
            " AND e.type IN ('open','close','reopen') ORDER BY e.job_id, e.ts, e.id", args):
        events[job_id].append((ts, kind))
    changes = [0] * (len(points) + 1)
    for job_id, seen, closed, deadline in rows:
        history = events.get(job_id, [])
        if not history:
            scope["records_without_state_events"] += 1
        # No complete historical revisions of changing deadlines are stored.
        # Keep the last known deadline inclusive, as in current search.
        bound = bisect_right(points, deadline) if deadline else len(points)
        if closed and closed <= until:
            bound = min(bound, bisect_left(points, day(closed)))
        opened = seen if not history or history[0][1] == "close" else None
        for ts, kind in history:
            if ts > until:
                break
            if kind == "close":
                if opened is not None:
                    _add_span(changes, points, day(opened), min(bound, bisect_left(points, day(ts))))
                    opened = None
            elif opened is None:
                opened = max(seen, ts)
        if opened is not None:
            _add_span(changes, points, day(opened), bound)
    active = 0
    out = []
    for index, point in enumerate(points):
        active += changes[index]
        out.append({"date": point, "open": active})
    return out


def _add_span(changes, days, start_date, end_index):
    """Range updates avoid testing every record against every sample."""
    first = bisect_left(days, start_date)
    if first < end_index:
        changes[first] += 1
        changes[end_index] -= 1


def source_inventory(conn, *, now: str) -> list[dict]:
    """一次汇总来源与公司。最近成功采集不能替代岗位在那次采集中出现的证据。"""
    today = shanghai_date(now)
    start = lookback_since(2, now=now)
    records = conn.execute(
        "WITH latest AS (SELECT source_id, MAX(ts) AS stamp FROM source_run "
        "WHERE status='ok' GROUP BY source_id) "
        "SELECT j.source_id, c.name, ok.stamp, COUNT(*), "
        "SUM(CASE WHEN j.last_seen=ok.stamp THEN 1 ELSE 0 END) "
        "FROM job j JOIN company c ON c.id=j.company_id "
        "LEFT JOIN latest ok ON ok.source_id=j.source_id "
        "WHERE j.closed_at IS NULL AND (j.apply_end IS NULL OR j.apply_end>=?) "
        "GROUP BY j.source_id, c.name, ok.stamp ORDER BY j.source_id, c.name", (today,))
    result = []
    for sid, company, stamp, visible, seen in records:
        fresh = stamp is not None and start <= stamp <= now
        result.append({"source_id": sid, "company": company, "visible": visible,
                       "fresh": fresh, "observed": seen if fresh else 0})
    return result


def data_status(conn, *, now, stale_after_hours=48) -> list[dict]:
    """各源最近一次成功抓取的时间与是否过期。

    `stale_after_hours` 必须与 `local.STALE_HOURS`（envelope 的 stale 判断）一致：
    以前这里是 36h、envelope 是 48h，同一个数据年龄在两个命令里会给出相反的结论
    （2026-10-24 外部评审）。48h = 连续两个日报周期没成功。

    三条聚合查询搞定（以前每个源 3 条，277 个源 = 831 条，MCP 每次调用都在付这个成本）。
    """
    now_dt = parse_ts(now)
    last: dict[str, dict] = {}
    for r in conn.execute(
        "SELECT source_id, status, ts, error, duration_s FROM ("
        "  SELECT source_id, status, ts, error, duration_s,"
        "         ROW_NUMBER() OVER (PARTITION BY source_id ORDER BY ts DESC, id DESC) AS rn"
        "  FROM source_run) WHERE rn = 1"
    ):
        last[r["source_id"]] = dict(r)
    last_ok = {r[0]: r[1] for r in conn.execute(
        "SELECT source_id, MAX(ts) FROM source_run WHERE status='ok' GROUP BY source_id")}
    # 与搜索、stats使用同一北京时间截止规则；快照保留的过期历史不计为当前在招。
    open_jobs = {r[0]: r[1] for r in conn.execute(
        "SELECT source_id, COUNT(*) FROM job WHERE closed_at IS NULL "
        "AND (apply_end IS NULL OR apply_end>=?) GROUP BY source_id", (shanghai_date(now),))}
    out = []
    for sid in sorted(last):
        row = last[sid]
        ok_ts = last_ok.get(sid)
        age = (now_dt - parse_ts(ok_ts)).total_seconds() / 3600 if ok_ts else None
        skew = age is not None and age < 0
        if skew:
            age = None
        out.append({
            "clock_skew": skew,
            "source_id": sid, "last_status": row["status"], "last_run": row["ts"],
            "last_ok": ok_ts, "age_hours": age, "open_jobs": open_jobs.get(sid, 0),
            "duration_s": row["duration_s"], "error": row["error"],
            "stale": age is None or age > stale_after_hours,
        })
    return out


def data_status_summary(rows, *, limit=10) -> dict:
    """把 277 行压成 agent 真正需要的东西：计数 + 有问题的源。

    原来的整表是 52KB（约 15k tokens），而 95% 的信息是"一切正常"。
    """
    problems = sorted((r for r in rows if r["stale"] or r["last_status"] != "ok"),
                      key=lambda r: (-r["open_jobs"], r.get("last_ok") or "", r["source_id"]))
    size = len(problems) if limit is None else positive(limit)
    return {
        "counts": {
            "sources": len(rows),
            "ok": sum(1 for r in rows if r["last_status"] == "ok"),
            "failed": sum(1 for r in rows if r["last_status"] == "failed"),
            "rejected": sum(1 for r in rows if r["last_status"] == "rejected"),
            "stale": sum(1 for r in rows if r["stale"]),
            "open_jobs": sum(r["open_jobs"] for r in rows),
        },
        "slowest": sorted(
            ({"source_id": r["source_id"], "duration_s": round(r["duration_s"], 1)}
             for r in rows if r["duration_s"]),
            key=lambda d: d["duration_s"], reverse=True)[:5],
        "problems": [{**r, "error": r.get("error", "")[:180] if r.get("error") else None} for r in problems[:size]],
        "omitted_problems": max(0, len(problems) - size),
        "failing": [r["source_id"] for r in problems[:size]],
        "omitted_failing": max(0, len(problems) - size),
    }


def _source_error_kind(error):
    """Avoid passing arbitrary crawler diagnostics or URLs into a conversation."""
    if not error:
        return None
    if error.startswith("ComplianceError:"):
        return "ComplianceError"
    for code in ("ReadTimeout", "ConnectTimeout", "ConnectError", "TimeoutError", "HTTPStatusError",
                 "empty result", "job count dropped", "budget exceeded"):
        if code.casefold() in error.casefold():
            return code
    return "source_error"


def _problem_groups(rows):
    """Each source appears at most once. A failed attempt can also be stale."""
    counts, visible = Counter(), Counter()
    for row in rows:
        status = row["last_status"]
        if status == "ok":
            if not row["stale"]:
                continue
            reason = "clock_skew" if row["clock_skew"] else "stale"
        else:
            reason = row["error"] or "unspecified"
        counts[status, reason] += 1
        visible[status, reason] += row["open_jobs"]
    return [{"status": status, "reason": reason, "sources": counts[status, reason],
             "visible_records": visible[status, reason]}
            for status, reason in sorted(counts, key=lambda k: (-visible[k], -counts[k], k))]


def status_report(conn, *, now, verbose=False, company=None, source_id=None, last_status=None,
                  problems_only=False, include_companies=False, source_state=None):
    """Latest observation per source, optionally scoped to recorded company associations."""
    _company_parameter(company)
    if source_id is not None and (not isinstance(source_id, str) or not source_id.strip()):
        raise ValueError("source_id 必须是完整来源 ID")
    if last_status is not None and last_status not in ("ok", "failed", "rejected"):
        raise ValueError("last_status 请选择 ok、failed 或 rejected")
    if any(type(v) is not bool for v in (problems_only, include_companies, verbose)):
        raise ValueError("problems_only、include_companies 和 verbose 必须是布尔值")
    from jobradar.source_catalog import catalog

    states = SOURCE_FILTERS["source_state"]
    if source_state is not None and source_state not in states:
        raise ValueError("source_state 请选择 enabled、disabled 或 unknown")
    sources = catalog()
    scope = {"source_state": source_state, "last_status": last_status, "company": company, "source_id": source_id,
             "problems_only": problems_only, "association": "recorded_jobs"}
    rows = [{**row, "error": _source_error_kind(row.get("error"))}
            for row in data_status(conn, now=now)
            if (not source_id or source_id == row["source_id"])
            and (not last_status or row["last_status"] == last_status)
            and (not problems_only or row["stale"] or row["last_status"] != "ok")]
    for row in rows:
        row["source_state"] = _source_fields(sources.get(row["source_id"], {}))["source_state"]
    if source_state:
        rows = [row for row in rows if row["source_state"] == source_state]
    match = resolve_company(conn, company) if company else None
    if (include_companies or match is not None) and rows:
        clause, args = _company_sql(match) if match is not None else ("1", [])
        by_id = {row["source_id"]: row for row in rows}
        totals = Counter()
        for row in rows:
            row.update(companies=[], omitted_companies=0)
        sql = (
            "SELECT j.source_id, c.name, COUNT(*) AS records,"
            " SUM(j.closed_at IS NULL AND (j.apply_end IS NULL OR j.apply_end>=?)) AS visible"
            " FROM job j JOIN company c ON c.id=j.company_id"
            f" WHERE {clause} AND j.source_id IN (SELECT value FROM json_each(?))"
            " GROUP BY j.source_id, c.id ORDER BY j.source_id, visible DESC, records DESC, c.name")
        for sid, name, records, visible in conn.execute(sql, (shanghai_date(now), *args, json.dumps(list(by_id)))):
            totals[sid] += visible
            if len(by_id[sid]["companies"]) < 5:
                by_id[sid]["companies"].append({"company": name, "records": records, "visible": visible})
            else:
                by_id[sid]["omitted_companies"] += 1
        if match is not None:
            rows = [row for row in rows if row["source_id"] in totals]
            for row in rows:
                row["open_jobs"] = totals[row["source_id"]]
    scoped = bool(source_state or company or source_id or last_status or problems_only or include_companies)
    summary = data_status_summary(rows, limit=None if verbose else 10)
    totals = Counter(row["source_state"] for row in rows)
    summary["problem_groups"] = _problem_groups(rows)
    summary["by_source_state"] = {state: totals[state] for state in states}
    if match is not None:
        summary["company_match"] = match.as_meta()
    if not scoped and not verbose:
        return [], summary
    if scoped:
        rows.sort(key=lambda row: (-row["open_jobs"], row["source_id"]))
        summary.update(scope=scope, omitted_sources=0 if verbose else max(0, len(rows) - 10))
    if verbose:
        summary.pop("problems", None)
        summary.pop("omitted_problems", None)
    return rows if verbose else rows[:10], summary


def source_freshness(rows, *, limit=10) -> dict:
    """整体快照时间不能代表每个源都已刷新；返回有界的源级新鲜度摘要。"""
    stale = sorted((r for r in rows if r["stale"]),
                   key=lambda r: (-r["open_jobs"], r["last_ok"] or "", r["source_id"]))
    size = len(stale) if limit is None else positive(limit)
    return {
        "counts": data_status_summary(rows)["counts"],
        "stale_open_jobs": sum(r["open_jobs"] for r in stale),
        "stale_sources": [{k: r[k] for k in ("source_id", "last_ok", "age_hours", "open_jobs")}
                          for r in stale[:size]],
        "omitted_stale_sources": max(0, len(stale) - size),
    }


def compare_roles(jobs_conn, text_conn, companies, category=None, *, keyword=None, text=None,
                  per_company=5, meta=None, city=None, recruit_type=None, grad_year=None,
                  include_frontline=False, exclude_categories=None, source_kind=None, record_kind=None,
                  source_state=None, observed_only=False, dedupe=False, degree=None, sort_by=None,
                  cities=None, exclude_cities=None, exclude_keywords=None, include_unknown_grad_year=False,
                  deadline_before=None, deadline_after=None, source_date_after=None, source_date_before=None,
                  source_date_kind=None, missing_field=None, focus=None, title_any=None, exclude_ids=None,
                  latest_ok_only=False, first_seen_period=None, source_id=None, review_unknowns=False) -> dict:
    """每家公司取 per_company 个同类岗位（按职类、标题关键词和/或 JD 全文）及其 JD 原文。对比由调用方（agent）完成。
    空列表需结合 company_matches、company_filters 区分主体未收录、歧义和筛选后无结果。"""
    if not category and not keyword and not text and title_any is None:
        raise ValueError("compare_roles needs category, keyword, title_any or text")
    positive(per_company, "per_company")
    if not isinstance(companies, (list, tuple)) or not companies:
        raise ValueError("公司列表至少提供一家公司")
    for name in companies:
        _company_parameter(name)
    out, matches, totals, filters = {}, {}, {}, {}
    clock = now_ts()
    for name in dict.fromkeys(companies):
        search_meta = {}
        jobs = search_jobs(jobs_conn, company=name, category=category, keyword=keyword,
                           text=text, text_conn=text_conn, limit=per_company, meta=search_meta,
                           city=city, recruit_type=recruit_type, grad_year=grad_year,
                           include_frontline=include_frontline, exclude_categories=exclude_categories,
                           cities=cities, exclude_cities=exclude_cities, exclude_keywords=exclude_keywords,
                           deadline_after=deadline_after, deadline_before=deadline_before,
                           source_date_after=source_date_after, source_date_before=source_date_before,
                           source_date_kind=source_date_kind, missing_field=missing_field,
                           review_unknowns=review_unknowns, source_id=source_id, first_seen_period=first_seen_period,
                           latest_ok_only=latest_ok_only, exclude_ids=exclude_ids, title_any=title_any,
                           source_state=source_state, source_kind=source_kind, record_kind=record_kind,
                           observed_only=observed_only, include_unknown_grad_year=include_unknown_grad_year,
                           dedupe=dedupe, degree=degree, sort_by=sort_by, _with_text=True, _clock=clock, focus=focus)
        matches[name] = search_meta["company_match"]
        totals[name] = {k: search_meta[k] for k in ("total", "returned", "truncated", "count_unit")}
        fields = ("first_seen_window", "frontline_filter", "hints", "filter_coverage", "degree_filter", "source_filters",
                  "sort_by", "empty_reason", "company_coverage", "text_match_semantics", "review_only")
        filters[name] = {k: search_meta[k] for k in fields if k in search_meta}
        out[name] = jobs
    if meta is not None:
        meta.pop("review_only", None)
        if missing_field or review_unknowns:
            meta["review_only"] = True
        common = {k: v for k, v in search_meta["query"].items() if k not in {"company", "limit", "contains"}}
        employers = defaultdict(list)
        for user_term, match in matches.items():
            for employer in match["matched"]:
                employers[employer].append(user_term)
        meta.update(
            shared_employers=[{"company": company, "inputs": terms}
                              for company, terms in employers.items() if len(terms) > 1],
            query={**common, "companies": list(out), "per_company": per_company},
            company_matches=matches,
            company_counts=totals,
            company_filters=filters,
            missing_companies=[n for n, m in matches.items() if m["match"] == "none"],
            ambiguous_companies=[n for n, m in matches.items() if m["match"] == "ambiguous"],
            no_matching_jobs=[n for n, m in matches.items() if m["matched"] and not out[n]],
        )
    return out


# These are passage locators, not eligibility tests. Keep qualifiers and negations
# together. Do not assign structured fields from these free-text matches.
_TOPIC_PATTERNS = {
    "materials": r"作品集|成绩单|推荐信|简历附件|附件简历|申请材料|应聘材料|报名材料|"
                 r"\b(?:portfolio|transcripts?|cover letter|letters? of recommendation)\b",
    "application_window": r"(?:报名|网申|申请|应聘|投递)(?:起止|开放|结束|开始|截止|截至|时间|日期|期限)|"
                          r"\b(?:application deadlines?|applications? (?:close|open)|apply by)\b",
    "travel": r"出差|外派|驻场|驻外|驻点|\b(?:business trips?|travel required|willingness to travel)\b",
    "shifts": r"排班|倒班|轮班|轮休|夜班|白班|晚班|早班|单休|双休|大小周|\b(?:rotating shifts?|night shifts?|shift work)\b",
    "work_permit": r"工作许可|工作签证|签证支持|合法工作|就业许可|\b(?:visa sponsorship|work permits?|"
                   r"work authori[sz]ation|authori[sz]ed to work|right to work)\b",
    "graduation": r"毕业(?:时间|日期|年份|年度|生|于|不限)|(?:年|月|日|前|后|预计)\s*毕业|(?:应|\d{2})\s*届|"
                  r"\b(?:graduation|graduating|graduates?)\b",
    "enrollment": r"在读|在校(?:生|学生|身份|期间|证明)|学籍|返校|\b(?:enrolled|enrol+ment|return to school)\b",
    "attendance": r"每周|每星期|一周.{0,10}[天日]|出勤|全勤|[1-7一二三四五六七]\s*天\s*[/／]\s*周|days?\s+(?:per|a)\s+week",
    "duration": r"实习(?:周期|时长|时限|期限)|[0-9一二三四五六七八九十两]\s*个\s*月|"
                r"实习.{0,16}[0-9一二三四五六七八九十两]\s*周|\d\s*[-+]?\s*(?:weeks?|months?)\b",
    "work_mode": r"(?:在家|居家|远程|现场|线下|线上|混合)\s*(?:实习|办公|工作|到岗)|(?:不支持|不接受|可以|允许)远程|"
                 r"\b(?:remote(?:ly)?|hybrid|on[- ]?site|work from home)\b",
    "conversion": r"转正|留用|正式\s*offer|return offer|full.time conversion",
    "arrival": r"到岗|入职(?:时间|日期)|入组时间|start date|immediate availability",
    "pay": r"薪资|薪酬|月薪|年薪|日薪|时薪|工资|津贴|补贴|待遇|元\s*[/／]\s*[天时日月]|salary|compensation|stipend",
    "experience": r"经验|工作年限|相关经历|实习经历|experience",
    "degree": r"学历|学位|专科|大专|本科|硕士|研究生|博士|bachelor|master.s degree|ph\.?d\b",
    "major": r"专业|学科背景|field of study|\bmajor(?:ing)?\b",
    "language": r"语言能力|英语|英文|外语|日语|法语|德语|雅思|托福|四六级|四级|六级|CET[ -]?[46]|IELTS|TOEFL|English",
}
_EVIDENCE = {key: re.compile(pattern, re.I) for key, pattern in _TOPIC_PATTERNS.items()}
PASSAGE_TOPICS = tuple(_EVIDENCE)
# Keep commas and decimal points. A field's Python string offsets are half-open.
_SENTENCE = re.compile(r"[^。！？；;!?\n\r]+[。！？；;!?]?")


def _focused_passages(row, topics):
    fragments, counts, extra = {}, Counter(), set()
    has_text = False
    for field in ("requirements", "description"):
        body = row.pop(field) or ""
        if not body.strip():
            continue
        has_text = True
        for part in _SENTENCE.finditer(body):
            raw = part.group()
            sentence = raw.strip()
            if not sentence:
                continue
            origin = part.start() + len(raw) - len(raw.lstrip())
            for topic in topics:
                if topic in extra:
                    continue
                match = _EVIDENCE[topic].search(sentence)
                if match is None:
                    continue
                if counts[topic] == 3:
                    extra.add(topic)
                    continue
                left = max(0, min(match.start() - 120, len(sentence) - 360))
                right = min(len(sentence), left + 360)
                key = (field, origin + left, origin + right)
                passage = fragments.setdefault(key, {
                    "field": field, "start": key[1], "end": key[2], "text": sentence[left:right],
                    "clipped": left > 0 or right < len(sentence), "topics": [],
                })
                passage["topics"].append(topic)
                counts[topic] += 1
    row.update(text_mode="passages", has_text=has_text, passages=list(fragments.values()),
               unmatched_topics=[name for name in topics if not counts[name]],
               more_for=[name for name in topics if name in extra])


def _detail_options(focus, previous_as_of):
    if focus is not None:
        focus = _text_list(focus, "focus")
        if not focus or any(item not in _EVIDENCE for item in focus):
            raise ValueError("focus 请选择 " + "、".join(PASSAGE_TOPICS))
    if previous_as_of is not None:
        try:
            stamp = parse_ts(previous_as_of)
            if stamp.strftime("%Y-%m-%dT%H:%M:%SZ") != previous_as_of:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError("previous_as_of 请原样传入上轮查询的 data_as_of") from None
    return focus


def _public_link(value):
    """Check a lookup string only. This function never dereferences or normalizes it."""
    message = "URL 需要公开 HTTP(S) 招聘链接，请勿提供账号、口令或会话参数"
    if (not isinstance(value, str) or not value or len(value) > 4096
            or re.search(r"[\s\x00-\x1f\x7f\\]", value)):
        raise ValueError(message)
    try:
        parts = urlsplit(value)
        if (parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None
                or parts.password is not None or parts.port == 0):
            raise ValueError
        for raw in (parts.query, parts.fragment.split("?", 1)[-1]):
            for key, _ in parse_qsl(raw, keep_blank_values=True):
                if key.casefold().replace("-", "_") in {
                    "access_token", "token", "refresh_token", "id_token", "api_key", "apikey", "password",
                    "auth", "authorization", "session", "session_id", "sessionid", "cookie", "signature",
                    "x_amz_signature", "private_token", "ticket",
                }:
                    raise ValueError
    except ValueError:
        raise ValueError(message) from None


def _match_link(conn, url):
    from jobradar.source_catalog import catalog

    _public_link(url)
    sources = catalog()
    # One audited source maps old, broken detail URLs to a project list.
    # Other sources are matched literally, including any query and fragment.
    clause = "j.url=?"
    if re.fullmatch(r"https://campus\.cec\.com\.cn/position\?positionType=[01]", url):
        clause += " OR j.source_id='jsonportal-cec'"
    sql = ("SELECT j.id, c.name AS company, j.source_id, j.url, j.title, j.cities, j.recruit_type"
           " FROM job j JOIN company c ON c.id=j.company_id WHERE " + clause +
           " ORDER BY j.last_seen DESC, j.id")
    candidates = []
    count = 0
    listing = False
    for record in conn.execute(sql, (url,)):
        row = dict(record)
        original = row["url"]
        _annotate_url(row, sources.get(row["source_id"], {}))
        if url not in (row["url"], original):
            continue
        listing |= row["url_scope"] == "project_listing" and url == row["url"]
        count += 1
        if len(candidates) < 10:
            item = {k: row[k] for k in ("id", "company", "title", "recruit_type")}
            item["cities"] = json.loads(row["cities"])
            candidates.append(item)
    mode = "none" if not count else "listing" if listing else "unique" if count == 1 else "ambiguous"
    return {"match": mode, "total": count, "candidates": candidates, "truncated": count > len(candidates)}


def lookup_job(jobs_conn, text_conn, *, job_id=None, also=None, url=None, focus=None, previous_as_of=None, meta=None):
    """Use IDs when available. Never turn a common landing page into a specific record."""
    if (also is not None and not isinstance(also, (list, tuple))) or (job_id is None) == (url is None) or (
            url is not None and also):
        raise ValueError("请提供岗位 ID 或单独的 URL，also 只能与 ID 一起使用")
    if meta is not None:
        for key in ("url_match", "found", "requested", "returned", "missing_job_ids", "request_slots",
                    "previous_as_of", "data_as_of_changed"):
            meta.pop(key, None)
    if url is not None:
        _detail_options(focus, previous_as_of)
        match = _match_link(jobs_conn, url)
        if meta is not None:
            meta.update(url_match=match, found=False, returned=0)
        if match["match"] != "unique":
            return []
        job_id = match["candidates"][0]["id"]
    return get_jobs(jobs_conn, text_conn, [job_id, *(also or [])], previous_as_of=previous_as_of,
                    focus=focus, meta=meta)


def get_jobs(jobs_conn, text_conn, job_ids, *, previous_as_of=None, focus=None, meta=None) -> list[dict]:
    """Read a displayed shortlist by ID. Keep a one-based map even for missing or repeated entries."""
    focus = _detail_options(focus, previous_as_of)
    if not isinstance(job_ids, (tuple, list)) or not 1 <= len(job_ids) <= 20:
        raise ValueError("每次详情查询需提供 1 至 20 个岗位 ID")
    if any(not isinstance(i, str) or not i.strip() or len(i) > 4096 or re.search(r"[\x00-\x1f\x7f]", i)
           for i in job_ids):
        raise ValueError("岗位 ID 须为原始非空文本，最多 4096 字符，不含控制字符")
    unique = list(dict.fromkeys(job_ids))
    matched = {r["id"]: _job_dict(r) for r in jobs_conn.execute(
        f"SELECT {_JOB_COLS} FROM job j JOIN company c ON c.id = j.company_id "
        "WHERE j.id IN (SELECT value FROM json_each(?))", (json.dumps(unique),))}
    rows = [matched[i] for i in unique if i in matched]
    _annotate_qualifications(text_conn, rows, terms=(), with_text=True)
    from jobradar.source_catalog import catalog

    sources = catalog()
    for item in rows:
        if focus:
            _focused_passages(item, focus)
        item["source"] = sources.get(item["source_id"], {"source_kind": "unknown", "record_kind": "unknown"}).copy()
    if meta is not None:
        positions = {row["id"]: index for index, row in enumerate(rows, 1)}
        missing = [i for i in unique if i not in positions]
        meta.update(found=not missing, requested=len(job_ids), returned=len(rows), missing_job_ids=missing,
                    request_slots=[{"job_id": i, "result_position": positions.get(i)} for i in job_ids])
        meta.pop("previous_as_of", None)
        meta.pop("data_as_of_changed", None)
        if previous_as_of is not None:
            meta.update(previous_as_of=previous_as_of, data_as_of_changed=previous_as_of != data_as_of(jobs_conn))
    return _source_annotations(jobs_conn, rows)


def get_job(jobs_conn, text_conn, job_id) -> dict | None:
    """单个岗位详情，保留已下架记录与缺失正文。"""
    rows = get_jobs(jobs_conn, text_conn, [job_id])
    return rows[0] if rows else None


def data_as_of(conn) -> str | None:
    """数据截至时间 = 最近一次成功抓取的时间。所有对外回答都应带上它。"""
    return conn.execute("SELECT MAX(ts) FROM source_run WHERE status='ok'").fetchone()[0]


def source_record_overlaps(conn, sources, *, minimum_overlap=3, minimum_ratio=.9, clock=None):
    """只读审计跨源重合；相同记录不是同租户或雇主归属的自动确认。"""
    positive(minimum_overlap, "minimum_overlap")
    if type(minimum_ratio) not in (int, float) or not math.isfinite(minimum_ratio) or not 0 < minimum_ratio <= 1:
        raise ValueError("minimum_ratio 必须在0到1之间，且不能为0")
    today = shanghai_date(clock or now_ts())
    records = defaultdict(set)
    counts = Counter()
    companies = defaultdict(set)
    for row in conn.execute("""SELECT j.source_id,j.source_job_id,j.title,j.recruit_type,j.cities,
            j.grad_year,j.degree_min,j.batch,j.department,j.apply_end,c.name AS company
            FROM job j JOIN company c ON c.id=j.company_id
            WHERE j.closed_at IS NULL AND (j.apply_end IS NULL OR j.apply_end>=?)""", (today,)):
        sid = row["source_id"]
        adapter = sources.get(sid, {}).get("adapter")
        if not adapter:
            continue
        key = (adapter, row["source_job_id"], row["title"], row["recruit_type"],
               tuple(sorted(set(json.loads(row["cities"])))), row["grad_year"], row["degree_min"],
               row["batch"], row["department"], row["apply_end"])
        records[key].add(sid)
        counts[sid] += 1
        companies[sid].add(row["company"])
    overlap = Counter()
    samples = defaultdict(list)
    collision_groups = 0
    for key, ids in records.items():
        if len(ids) < 2:
            continue
        collision_groups += 1
        for pair in combinations(sorted(ids), 2):
            overlap[pair] += 1
            if len(samples[pair]) < 3:
                samples[pair].append(key[1])
    pairs = []
    for (a,b), count in sorted(overlap.items(), key=lambda item:(-item[1], item[0])):
        ratio_a, ratio_b = count / counts[a], count / counts[b]
        if count < minimum_overlap or max(ratio_a, ratio_b) < minimum_ratio:
            continue
        same_tenant = b in sources[a].get("tenant_peers", [])
        pairs.append({"source_a":a, "source_b":b, "adapter":sources[a]["adapter"],
                      "companies_a":sorted(companies[a]), "companies_b":sorted(companies[b]),
                      "overlap":count, "records_a":counts[a], "records_b":counts[b],
                      "ratio_a":round(ratio_a,6), "ratio_b":round(ratio_b,6),
                      "same_configured_tenant":same_tenant,
                      "classification":"same_configured_tenant" if same_tenant else "record_overlap_candidate",
                      "sample_job_ids":sorted(samples[(a,b)])})
    return {"data_as_of":data_as_of(conn), "scope":"open_unexpired_records",
            "as_of_date":today, "collision_groups":collision_groups, "pairs":pairs,
            "minimum_overlap":minimum_overlap, "minimum_ratio":minimum_ratio,
            "notice":"岗位重合仅为待核实线索，不自动合并雇主、停用来源或修改岗位状态"}


# ---------- 招聘日历（calendar.db） ----------

BLOCKED_HINT = "{name}希望你去他们的招聘页逛一逛哦~"


def _cal_dict(r) -> dict:
    d = dict(r)
    for k in ("tracks", "cities"):
        d[k] = json.loads(d[k]) if d[k] else []
    d["source"] = {"type": d.pop("source_type"), "name": d.pop("source_name"),
                   "url": d.pop("source_url"), "date": d.pop("source_date")}
    evidence = d.get("field_evidence")
    d["field_evidence"] = json.loads(evidence) if isinstance(evidence, str) else (evidence or {})
    d["deadline_scope"] = (d["field_evidence"].get("apply_end", {}).get("scope")
                           or ("job_evidence" if d["source"]["type"] == "data_layer" else "batch")) \
        if d["apply_end"] else "unknown"
    # 提示语使用公司名，避免把招聘项目名称误写成雇主。
    d["hint"] = BLOCKED_HINT.format(name=d["group_name"]) if d["jd_status"] == "blocked" else None
    rtype = ("social" if d["project_type"] == "社招" else "campus" if d["project_type"] in {
        "提前批", "秋招正式批", "秋招补录", "春招", "校招", "校园大使"} else None)
    if corrected := _cec_listing(d.get("apply_url"), rtype):
        d["recorded_apply_url"], d["apply_url"] = d["apply_url"], corrected
        d["apply_url_scope"] = "project_listing"
    elif re.fullmatch(r"https://campus\.cec\.com\.cn/position\?positionType=[01]", d.get("apply_url") or ""):
        d["apply_url_scope"] = "project_listing"
    elif re.fullmatch(r"https://campus(?:\.game)?\.163\.com/app/job/position\?id=\d+", d.get("apply_url") or ""):
        d["apply_url_scope"] = "project_listing"
    return d


def calendar_entries(cal_conn, *, group=None, company=None, project_type=None, grad_year=None,
                     origin=None, open_on=None, has_tracks=None, has_window=None,
                     city=None, direction=None, deadline_before=None, deadline_after=None,
                     include_expired=False, limit=100, meta=None, confirmed_open_only=False) -> list[dict]:
    """日历条目。

    过滤先按**精确**匹配；没有结果再退化为子串（`--group 字节` 仍能找到「字节跳动」）。
    这样 `--group 京东` 不会把「京东方」一起带出来（2026-10-22 实测的误匹配）。
    简称也会展开：`--group 中建` 能命中「中国建筑」（映射见 taxonomy/company_aliases.yaml）。
    project_type 始终子串：`实习` 要能命中「暑期实习」「日常实习」。
    open_on=YYYY-MM-DD：返回该日**可能**在网申中的条目。带起止日期的按日期过滤；
    没写起止的也保留（否则等于把 99% 的校招藏起来），但会标 `window_status: unknown`——
    回答时不能说"确定还能投"（2026-10-24 外部评审：不加标记等于把未知当已知）。
    has_tracks/has_window：只返回「有方向」/「有网申起止」的条目（None 表示不过滤）。

    city：按城市筛。cities 是 JSON 数组存文本，用 json_each 精确比对一个元素，
    避免 `LIKE '%北京%'` 把「北京」误配到「北京市朝阳区」这类脏值上。
    direction：按方向名筛（`技术类` / `产品类` …），同样走 json_each 比 tracks 里的
    `direction` 字段，不做全文 LIKE——否则 `产品` 会命中岗位名里的「产品经理」。
    deadline_before / deadline_after：按**截止日**筛（YYYY-MM-DD）。只看 apply_end 有值的条目，
    `--deadline-before` 用来找「快截止的」，`--deadline-after` 用来排除已过的。
    没写截止日的条目**不会**被这两个筛选返回——语义是"我知道它什么时候截止，且符合范围"。
    默认按北京时间隐藏已明确截止的批次；include_expired=True 可查历史。
    显式 open_on 时以指定日期为准，不再套用今天的过期筛选。
    """
    positive(limit)
    _filter_domains(grad_year)
    if confirmed_open_only and open_on is None:
        raise ValueError("confirmed_open_only 需要同时提供 open_on 日期")
    if meta is not None:
        meta.pop("window_counts", None)
        meta.pop("hints", None)
    if origin is not None and origin not in {"manual", "auto"}:
        raise ValueError("origin 必须是 manual 或 auto")
    _company_parameter(company)
    _company_parameter(group)
    for value, label in ((open_on, "open_on"), (deadline_before, "deadline_before"), (deadline_after, "deadline_after")):
        _date_parameter(value, label)
    if deadline_before and deadline_after and deadline_before < deadline_after:
        raise ValueError("截止日范围起止颠倒")
    today = shanghai_date(now_ts())
    exact_identity_found = False
    has_evidence = bool(cal_conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='entry_field_evidence'").fetchone())
    scope = "CASE WHEN source_type='data_layer' THEN 'job_evidence' ELSE 'batch' END"
    if has_evidence:
        scope = f"COALESCE(json_extract(ev.fields, '$.apply_end.scope'), {scope})"

    def run(exact: bool) -> list[dict]:
        nonlocal exact_identity_found
        where, args = [], []
        if group:
            names = match_names(group)
            op = " = ?" if exact else " LIKE ? ESCAPE '\\'"
            where.append("(" + " OR ".join(f"group_name{op}" for _ in names) + ")")
            args += [n if exact else _like(n) for n in names]
        if company:
            names = match_names(company)
            if exact:
                where.append("(" + " OR ".join(["company = ?", "product = ?", "group_name = ?"] * len(names)) + ")")
                args += [n for n in names for _ in range(3)]
            else:
                where.append("(" + " OR ".join(["company LIKE ? ESCAPE '\\'", "product LIKE ? ESCAPE '\\'", "group_name LIKE ? ESCAPE '\\'"] * len(names)) + ")")
                args += [_like(n) for n in names for _ in range(3)]
        if exact and where:
            # 精确公司只有过期条目时，也不能退化到另一家名字相似的公司。
            exact_identity_found = bool(cal_conn.execute(
                "SELECT 1 FROM entry WHERE " + " AND ".join(where) + " LIMIT 1", args).fetchone())
        if not include_expired and not open_on:
            # 数据层自动汇总取的是最早岗位截止，不能据此判定整批结束。
            where.append(f"(apply_end IS NULL OR apply_end >= ? OR ({scope}) != 'batch')")
            args.append(today)
        if project_type:
            where.append("project_type LIKE ? ESCAPE '\\'")
            args.append(_like(project_type))
        if grad_year:
            where.append("grad_year = ?")
            args.append(grad_year)
        if origin:
            where.append("origin = ?")
            args.append(origin)
        if has_tracks:
            where.append("tracks IS NOT NULL AND tracks NOT IN ('', '[]')")
        if has_window:
            # 「有网申时间」= 起止任一有值。以前要求两端都必须有，于是写着
            # 「截止 12-31、开始未公布」的批次被判定成"没有网申时间"——
            # 对用户来说恰恰相反：他知道什么时候截止，这正是最有用的一半。
            # 与 release_check.calendar_ratios 的口径保持一致。
            where.append("((apply_start IS NOT NULL AND TRIM(CAST(apply_start AS TEXT)) != '') "
                         "OR (apply_end IS NOT NULL AND TRIM(CAST(apply_end AS TEXT)) != ''))")
        if city:
            where.append(
                "EXISTS (SELECT 1 FROM json_each(entry.cities) c "
                "WHERE c.value = ? OR c.value = ?)")
            args += [city.removesuffix("市"), city.removesuffix("市") + "市"]
        if direction:
            where.append(
                "EXISTS (SELECT 1 FROM json_each(entry.tracks) t "
                "WHERE json_extract(t.value, '$.direction') LIKE ? ESCAPE '\\')")
            args.append(_like(direction))
        if deadline_before:
            where.append("apply_end IS NOT NULL AND apply_end <= ?")
            args.append(deadline_before)
        if deadline_after:
            where.append("apply_end IS NOT NULL AND apply_end >= ?")
            args.append(deadline_after)
        if (deadline_before or deadline_after) and not include_expired and not open_on:
            where.append("apply_end >= ?")
            args.append(today)
        if open_on:
            where.append("(apply_start IS NULL OR apply_start <= ?) AND "
                         f"(apply_end IS NULL OR apply_end >= ? OR ({scope}) != 'batch')")
            args += [open_on, open_on]
            if confirmed_open_only:
                where.append(f"apply_start IS NOT NULL AND apply_end IS NOT NULL AND ({scope}) = 'batch'")
        sql = "SELECT * FROM entry"
        if has_evidence:
            sql = ("SELECT entry.*, ev.fields AS field_evidence FROM entry "
                   "LEFT JOIN entry_field_evidence ev ON ev.entry_id=entry.id")
        if where:
            sql += " WHERE " + " AND ".join(where)
        if meta is not None:
            total = cal_conn.execute("SELECT COUNT(*) FROM (" + sql + ")", args).fetchone()[0]
            meta.update(total=total, truncated=total > limit, returned=min(total, limit))
        # 排序：问到「截止日」的问题就按截止日排，问到「什么时候开放」就按开放日排。
        # 原来一律按 group_name 排，`--deadline-before 2026-12-31` 会把 ABB 排在前面、
        # 而一周内截止的 TCL/三峡 沉在 200 条之后——用户在问「最紧迫的是哪个」，
        # 按字母序回答等于没回答。没有相关日期的条目排最后（NULLS LAST），不占头部。
        if deadline_before or deadline_after or (open_on and not (group or company)):
            sql += (" ORDER BY (apply_end IS NULL), apply_end, group_name, grad_year DESC, "
                    "project_type, id LIMIT ?")
        elif open_on:
            sql += (" ORDER BY (apply_start IS NULL), apply_start DESC, group_name, grad_year DESC, "
                    "project_type, id LIMIT ?")
        else:
            sql += " ORDER BY origin DESC, group_name, grad_year DESC, project_type, id LIMIT ?"
        rows = [_cal_dict(r) for r in cal_conn.execute(sql, [*args, limit])]
        if open_on:
            for d in rows:
                known = (d["apply_start"] is not None and d["apply_end"] is not None
                         and d["deadline_scope"] == "batch")
                d["window_status"] = "open" if known else "unknown"
            if meta is not None:
                known = sum(row["window_status"] == "open" for row in rows)
                unknown = len(rows)-known
                meta["window_counts"] = {"scope": "returned", "open": known, "unknown": unknown}
                if unknown:
                    meta["hints"] = [f"本次匹配{meta['total']}条日历候选，本页{len(rows)}条中{known}条有明确完整批次窗口、"
                                     f"{unknown}条窗口未知；未知候选不能直接称为当前可投，需去原页核实"]
        return rows

    if group or company:
        rows = run(exact=True)
        if rows or exact_identity_found:
            return rows
        if any(len(match_names(term)) > 1 for term in (group, company) if term):
            # 有明确别名的主体未命中时，不能把其子公司当作原主体补上。
            return rows
    return run(exact=False)


def calendar_filter_advice(cal_conn, *, city=None, direction=None, **scope) -> str:
    """城市/方向筛选为空时说清楚「为什么空」。

    这两个字段只在简章或职位列表里明写时才有值，空结果里既有"确实没有"也有"没写"。
    把两者的数量摆出来，调用方才知道能不能下结论。

    措辞不带 `--city` 这种命令行写法：这段文字既给 CLI 用户看、也给 MCP 的 AI 助手看，
    对后者来说「去掉 --city 再查」是一句它做不到的指令。统一说成「去掉城市条件」。
    """
    parts = []
    if city:
        c = city.removesuffix("市")
        rows = calendar_entries(cal_conn, direction=direction, limit=1_000_000, **scope)
        n = sum(city in r["cities"] or c in r["cities"] for r in rows)
        total = len(rows)
        withcity = sum(bool(r["cities"]) for r in rows)
        if n == 0:
            parts.append(
                f"当前范围没有条目写了「{c}」这个城市。注意：只有 {withcity}/{total} 条写了城市，"
                f"所以这不等于「{c} 没有岗位」——去掉城市条件再查一次，或直接看该公司条目的入口")
        else:
            parts.append(f"「{c}」命中 {n} 条")
    if direction:
        rows = calendar_entries(cal_conn, city=city, limit=1_000_000, **scope)
        n = sum(any(direction in t.get("direction", "") for t in r["tracks"]) for r in rows)
        if n == 0:
            dirs = sorted({t["direction"] for r in rows for t in r["tracks"] if t.get("direction")})
            parts.append(f"没有「{direction}」方向。现有方向：{'、'.join(dirs)}")
    return "；".join(parts)


def calendar_supplement_hint(meta, calendar) -> str:
    if (meta.get("company_coverage") or {}).get("recorded_jobs", 0):
        return f"该公司已收录，当前筛选没有匹配岗位；日历另有 {calendar['entries']} 条批次"
    return f"岗位数据里没有，但日历里有 {calendar['entries']} 条"


def empty_result_hints(rows, *, company_match=None, grad_year=None, city=None,
                       category=None) -> list[str]:
    """结果为空时告诉调用方「下一步怎么查」。

    有结果时返回空列表。空结果最常见的两个原因是：字段没写（届别/城市/职类来自标题或 JD，
    很多岗位两处都不写）和公司名没唯一确定——不提示的话，agent 会把它们说成「没有岗位」。

    措辞里写「条件」而不是 `--flag`：这段文字同时出现在 CLI 输出和 MCP 返回给 AI 助手的
    `hints` 里，对后者「加 --contains」是它做不到的指令，只会被原样念给用户。
    """
    if rows:
        return []
    out = []
    cm = company_match or {}
    if cm.get("match") == "none":
        target = cm.get("alias_target")
        out.append((f"该名称映射到「{target}」，但该主体未收录岗位记录" if target else "该名称未收录岗位记录")
                   + "；这不表示没有招聘，可核实完整公司名或查询招聘日历")
    if cm.get("match") == "ambiguous":
        cands = "、".join(cm.get("candidates") or [])
        out.append(f"公司名没有唯一确定（{cm['match']}）" + (f"，候选：{cands}" if cands else "")
                   + "；换完整公司名，或用子串匹配再搜一次")
    for flag, label in ((grad_year, "届别"), (city, "城市"), (category, "职类")):
        if flag:
            out.append(f"按{label}筛只命中写了{label}的岗位（很多校招岗位不写届别/城市）；"
                       f"去掉{label}条件再查一次")
    return out


def calendar_hint(cal_conn, term: str) -> dict | None:
    """岗位搜不到时，把「日历里有这家公司」这件事说出来。

    背景（2026-10-24 实测）：搜「字节跳动」「华为」「小米」「招商银行」只回"数据里没有"，
    但这些公司日历里全都有条目——用户/agent 会误以为整个数据集没有它们。
    返回 None 表示日历里也没有，调用方就不用多说什么了。
    """
    if not term:
        return None
    rows = calendar_entries(cal_conn, company=term, limit=1_000_000)
    reason = calendar_blocked_reason(cal_conn, term)
    if not rows and not reason:
        return None
    types = sorted({r["project_type"] for r in rows if r.get("project_type")})
    years = sorted({r["grad_year"] for r in rows if r.get("grad_year")}, reverse=True)
    names = {_norm_name(name) for name in match_names(term)}
    flag = "group" if all(_norm_name(r["group_name"]) in names for r in rows) else "company"
    hint_term = rows[0]["group_name"] if rows and flag == "group" else term
    out = {
        "entries": len(rows),
        "grad_years": years,
        "project_types": types[:6],
        "apply_url": next((r["apply_url"] for r in rows if r.get("apply_url")), None),
        # cmd 只是「想看完整条目时在终端里怎么敲」，MCP 的 AI 助手用不上也不该照念，
        # 所以字段名写清楚用途，避免被当作用户可执行的下一步。
        "cli_hint": f"jobradar calendar --{flag} {hint_term} --table",
    }
    if reason:
        out["blocked_reason"] = reason
        out["hint"] = f"{term}希望你去他们的招聘页逛一逛哦~"
    return out


def calendar_blocked_reason(cal_conn, term: str) -> str | None:
    """查这家公司是不是「合规上做不了」的目标，返回原因（没有则 None）。

    没有条目的 blocked 目标（BOSS直聘/微博/招商蛇口…）在 `calendar --group` 里会返回空，
    用户看不出是"没数据"还是"不能做"。CLI 用这个把原因带出来。
    """
    names = match_names(term)
    identity_found = False
    for name in names:
        row = cal_conn.execute(
            "SELECT blocked_reason FROM target WHERE name = ?",
            (name,)).fetchone()
        if row:
            identity_found = True
            if row[0]:
                return row[0]
    if identity_found or len(names) > 1:
        return None
    rows = cal_conn.execute(
        "SELECT name, blocked_reason FROM target WHERE name LIKE ? ESCAPE '\\' "
        "AND COALESCE(blocked_reason,'') <> ''", (_like(term),)).fetchall()
    if len(rows) != 1:
        return None
    name = _norm_name(rows[0]["name"])
    lookup = _norm_name(term)
    if name.startswith(lookup) and len(name) - len(lookup) <= _PREFIX_TAIL_GUESS_LIMIT:
        return None
    return rows[0]["blocked_reason"]


def calendar_stats(cal_conn) -> dict:
    """覆盖率：目标公司中有日历条目的、有 JD（数据层关联或官方 JD 页）的。"""
    targets = cal_conn.execute("SELECT name, sector, blocked_reason, data_companies FROM target").fetchall()
    with_cal = {r[0] for r in cal_conn.execute("SELECT DISTINCT group_name FROM entry")}
    with_jd = {r[0] for r in cal_conn.execute(
        "SELECT DISTINCT group_name FROM entry WHERE jd_status IN ('linked', 'official_page')")}
    sectors: dict[str, dict] = {}
    for t in targets:
        s = sectors.setdefault(t["sector"], {"sector": t["sector"], "targets": 0, "calendar_covered": 0,
                                             "jd_covered": 0})
        s["targets"] += 1
        s["calendar_covered"] += t["name"] in with_cal
        s["jd_covered"] += t["name"] in with_jd
    origin = dict(cal_conn.execute("SELECT origin, COUNT(*) FROM entry GROUP BY 1").fetchall())
    covered_any = sum(
        1 for t in targets
        if t["name"] in with_cal or (t["data_companies"] or "[]") not in ("[]", "", None))

    # 字段完整度：10 个用户要求的字段各自填了多少条。
    # 只报总数没用——「覆盖率 62%」看不出到底是缺截止日还是缺城市，
    # 而这两个缺口的成因完全不同（前者是源不说，后者是门户不返回城市字段）。
    total = cal_conn.execute("SELECT COUNT(*) FROM entry").fetchone()[0]
    def _filled(col: str) -> int:
        return cal_conn.execute(
            f"SELECT COUNT(*) FROM entry WHERE {col} IS NOT NULL "
            f"AND TRIM(CAST({col} AS TEXT)) NOT IN ('', '[]', 'null', '{{}}')").fetchone()[0]
    fields = {
        "company": _filled("company"),
        "grad_year": _filled("grad_year"),
        "project_type": _filled("project_type"),
        "tracks": _filled("tracks"),
        "apply_start": _filled("apply_start"),
        "apply_end": _filled("apply_end"),
        "cities": _filled("cities"),
        "apply_url": _filled("apply_url"),
        "source": _filled("source_name"),
        "as_of": _filled("as_of"),
    }
    # 「≥7/10 字段填满」是发布门槛用的口径，这里直接把分数给出来，省得用户自己数
    complete = cal_conn.execute(
        "SELECT COUNT(*) FROM entry WHERE "
        "(company IS NOT NULL AND TRIM(company) != '') + "
        "(grad_year IS NOT NULL) + "
        "(project_type IS NOT NULL AND TRIM(project_type) != '') + "
        "(tracks IS NOT NULL AND TRIM(tracks) NOT IN ('', '[]')) + "
        "(apply_start IS NOT NULL) + (apply_end IS NOT NULL) + "
        "(cities IS NOT NULL AND TRIM(cities) NOT IN ('', '[]')) + "
        "(apply_url IS NOT NULL AND TRIM(apply_url) != '') + "
        "(source_name IS NOT NULL AND TRIM(source_name) != '') + "
        "(as_of IS NOT NULL AND TRIM(as_of) != '') >= 7").fetchone()[0]

    return {
        "targets": len(targets),
        "calendar_covered": sum(t["name"] in with_cal for t in targets),
        # 有日历条目 或 有岗位数据：README/发布自检用的是这个口径（数据可搜到也算覆盖）
        "covered_any": covered_any,
        # 显式别名，避免和「岗位有 JD 正文的比例」混淆
        "calendar_entries_covered": sum(t["name"] in with_cal for t in targets),
        "jd_page_covered": sum(t["name"] in with_jd for t in targets),
        "jd_covered": sum(t["name"] in with_jd for t in targets),
        "entries": {"manual": origin.get("manual", 0), "auto": origin.get("auto", 0)},
        "entries_total": total,
        "field_filled": fields,
        "entries_complete_7of10": complete,
        "field_ratio": {k: (round(v / total, 3) if total else 0.0) for k, v in fields.items()},
        "by_sector": list(sectors.values()),
        "missing_calendar": [t["name"] for t in targets if t["name"] not in with_cal],
        "jd_blocked": [{"name": t["name"], "reason": t["blocked_reason"]} for t in targets if t["blocked_reason"]],
    }


def dead_links(cal_conn, *, include_errors=False) -> list[dict]:
    """探活失败的链接及引用它们的条目。dead = 404/410；error = 网络错误或其他 4xx/5xx。"""
    statuses = ("dead", "error") if include_errors else ("dead",)
    rows = cal_conn.execute(
        f"SELECT url, status, http_status, checked_at, first_failed_at FROM link_check "
        f"WHERE status IN ({','.join('?' * len(statuses))}) ORDER BY status, url", statuses).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["entries"] = [e[0] for e in cal_conn.execute(
            "SELECT id FROM entry WHERE apply_url=? OR jd_url=? OR source_url=? ORDER BY id", (r[0],) * 3)]
        out.append(d)
    return out


def calendar_as_of(cal_conn) -> str | None:
    row = cal_conn.execute("SELECT ts FROM build ORDER BY id DESC LIMIT 1").fetchone()
    return row[0] if row else None


def field_coverage(jobs_conn, *, today=None) -> dict:
    """在招岗位的字段覆盖率（0~1）。让 agent 回答前知道哪些字段不可靠。

    城市/届次缺失是"来源没给"，不是"没有"——见 skill/jobradar/references/fields.md。
    """
    n, city, gy, cat, deg, campus, campus_city, campus_gy, pub, end = jobs_conn.execute("""
        SELECT COUNT(*),
               SUM(cities IS NOT NULL AND cities NOT IN ('', '[]')),
               SUM(grad_year IS NOT NULL),
               SUM(category IS NOT NULL),
               SUM(degree_min IS NOT NULL),
               SUM(recruit_type = 'campus'),
               SUM(recruit_type = 'campus' AND cities IS NOT NULL AND cities NOT IN ('', '[]')),
               SUM(recruit_type = 'campus' AND grad_year IS NOT NULL),
               SUM(publish_at IS NOT NULL),
               SUM(apply_end IS NOT NULL)
        FROM job WHERE closed_at IS NULL AND (apply_end IS NULL OR apply_end >= ?)""",
        (today or shanghai_date(now_ts()),)).fetchone()

    def ratio(x, base):
        return round((x or 0) / base, 3) if base else None

    return {"cities": ratio(city, n), "grad_year": ratio(gy, n), "category": ratio(cat, n),
            "degree_min": ratio(deg, n),
            # 日历要「网申时间: X ~ Y」这一段，所以这两个字段的覆盖率和城市一样关键：
            # 只报城市不报日期，agent 会以为日期是全的（实测全库 publish_at 只有个位数百分比）。
            "publish_at": ratio(pub, n), "apply_end": ratio(end, n),
            "campus_cities": ratio(campus_city, campus), "campus_grad_year": ratio(campus_gy, campus)}


def jd_row_coverage(jobs_conn, text_conn):
    """全部未下架岗位的正文行覆盖，不把缺失正文推断为不同代快照。"""
    ids = [r[0] for r in jobs_conn.execute("SELECT id FROM job WHERE closed_at IS NULL")]
    if not ids:
        return None
    found = 0
    for offset in range(0, len(ids), 2000):
        found += text_conn.execute("SELECT COUNT(*) FROM job_text WHERE job_id IN (SELECT value FROM json_each(?))",
                                  (json.dumps(ids[offset:offset + 2000]),)).fetchone()[0]
    return found / len(ids)


def _observed_texts(text_conn, visible_ids, clock):
    """Read only keys and timestamps, without serializing the entire set into SQL."""
    lower = lookback_since(2, now=clock)
    count = fresh = 0
    oldest = newest = None
    if visible_ids:
        if is_compact_text(text_conn):
            empty = set(empty_body_ids(text_conn))
            sql = "SELECT job_id, fetched_at, body_id FROM jd_ref"
        else:
            empty = set()
            try:
                text_conn.execute("SELECT octet_length('')").fetchone()
            except sqlite3.OperationalError as error:
                if "no such function: octet_length" not in str(error):
                    raise
                present = "COALESCE(description,'') != '' OR COALESCE(requirements,'') != ''"
            else:
                present = "octet_length(description)>0 OR octet_length(requirements)>0"
            sql = f"SELECT job_id, fetched_at, NULL FROM job_text WHERE {present}"
        with closing(text_conn.execute(sql)) as cursor:
            for key, stamp, body_id in cursor:
                if key not in visible_ids or body_id in empty:
                    continue
                count += 1
                fresh += lower <= stamp <= clock
                if oldest is None or stamp < oldest:
                    oldest = stamp
                if newest is None or stamp > newest:
                    newest = stamp
    return count, {"fresh_48h": fresh, "older_than_48h": count - fresh, "oldest": oldest, "newest": newest}


def data_summary(jobs_conn, text_conn=None) -> dict:
    """岗位数据层概况。未下载正文库时，正文条数与观测时间保持未知。"""
    from jobradar.source_catalog import catalog

    clock = now_ts()
    today = shanghai_date(clock)
    visible = "closed_at IS NULL AND (apply_end IS NULL OR apply_end >= ?)"
    ids, companies = set(), set()
    by_type, by_source = Counter(), Counter()
    with closing(jobs_conn.execute(
            f"SELECT id, company_id, recruit_type, source_id FROM job WHERE {visible}", (today,))) as cursor:
        for job_id, company_id, recruit_type, source_id in cursor:
            if text_conn is not None:
                ids.add(job_id)
            if company_id is not None:
                companies.add(company_id)
            by_type[recruit_type] += 1
            by_source[source_id] += 1
    count = sum(by_type.values())
    recorded = jobs_conn.execute("SELECT COUNT(*) FROM job WHERE closed_at IS NULL").fetchone()[0]
    with_text = jd_observation = None
    if text_conn is not None:
        with_text, jd_observation = _observed_texts(text_conn, ids, clock)
    sources = catalog()
    by_record_kind, by_source_kind = Counter(), Counter()
    for source_id, n in sorted(by_source.items()):
        info = sources.get(source_id, {})
        by_record_kind[info.get("record_kind", "unknown")] += n
        by_source_kind[info.get("source_kind", "unknown")] += n
    return {"open_jobs": count, "companies": len(companies), "with_jd_text": with_text,
            "jd_observation": jd_observation,
            "recorded_open_jobs": recorded, "expired_hidden": recorded - count,
            "count_as_of": today,
            "by_recruit_type": dict(sorted(by_type.items())),
            "category_vocabulary": category_vocabulary(jobs_conn),
            "by_record_kind": dict(by_record_kind), "by_source_kind": dict(by_source_kind),
            "data_as_of": data_as_of(jobs_conn), "fields": field_coverage(jobs_conn, today=today)}
