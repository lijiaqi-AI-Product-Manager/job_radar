"""jobradar MCP server：只读薄壳，所有逻辑在 core/queries.py。

安装指南：https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md
运行：jobradar-mcp（stdio）。数据需先用 `jobradar update` 下载。
"""

import json
import sqlite3
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult

from jobradar import __version__
from jobradar.core import queries as q
from jobradar.local import NoData, db, envelope, snapshot
from jobradar.timeutil import now_ts

INSTRUCTIONS = """中国公司在招岗位数据（校招/实习/社招），包含官方招聘页与公开聚合来源，每日调度；每个来源的成功刷新时间可能不同。
回答时：注明 data_as_of；每个岗位附 url；只用返回的数据，不编造；results 为空说明"数据里没有"，
而不是"该公司没在招"；snapshot_stale=true时提示更新，快照较新但岗位或来源陈旧时核实原始链接，不能反复下载同一快照代替核实。
用户修改条件时替换旧条件；多城市用cities并集，exclude_cities排除任一列出的城市。放宽条件的结果必须单列，不能冒充原条件匹配。
学历、经验、薪资、远程与实习安排需原文证据；未知不等于不限。text_observed_at 是正文观测时间，不能用列表刷新时间代替。
招聘公告链接可能不是雇主的直接申请入口；来源陈旧或截止时刻未知时，不能保证当前可投。
url_scope=project_listing是项目列表，需按标题查找；不能将其称为直达岗位详情或申请链接。
source_enabled=false或availability=unconfirmed_disabled表示来源当前已停用，近期历史成功也不能当作当前已核实。
last_seen和job_age_hours是该岗位自身的观测时间和年龄；来源刷新不等于每个岗位再次出现。
availability=unconfirmed_not_seen表示最新成功采集中未再次见到，只能作为待核实历史候选，不能宣称当前可投或已下架。
source_state=unknown表示当前来源目录无法确认启用情况。最近一次采集source_last_status失败或被拒收时保留历史观测。
availability=unconfirmed_clock或snapshot_clock_skew=true时应先核对系统时间与快照时间。
source_state_counts和availability_counts只统计本次返回记录（对比时为各列表合计），不能当作全库或完整查询的状态分布。
source_warnings和availability_label必须体现在对应岗位说明里；source_tenant_peers非空表示同租户登记，跨来源数量不能直接相加。
有结果也必须说明filter_coverage与hints里的字段缺失；grad_year_match=unknown是待核实候选。
先看field_warnings与qualification_evidence，学历字段与正文冲突时不得仅凭字段排除。
校招和实习搜索默认过滤明确的一线门店、房产经纪标题；用户寻找此类岗位时主动传include_frontline=true。
frontline_filter是展示过滤，不代表岗位删除；被过滤的记录数不等于独立岗位数，也不表示用户不具备资格。
默认折叠同公司、标题、城市且资格与截止日相同的记录；total以count_unit为准，variants不是新增岗位。"""

class _RadarServer(MCPServer):
    async def call_tool(self, name, arguments, context=None):
        result = await super().call_tool(name, arguments, context)
        if isinstance(result, CallToolResult):
            payload = result.structured_content
            if payload is None and len(result.content) == 1 and result.content[0].type == "text":
                try:
                    payload = json.loads(result.content[0].text)
                except (ValueError, TypeError):
                    payload = None
            if isinstance(payload, dict) and payload.get("error"):
                # 保留既有JSON错误包，同时向标准MCP客户端明确标记业务失败。
                result.is_error = True
                result.structured_content = payload
        return result


server = _RadarServer("jobradar", version=__version__, instructions=INSTRUCTIONS)


def _guard(fn, lang=None):
    def error(code, message):
        if lang:
            from jobradar.presentation import render_error

            message = render_error(code, lang)
        return {"error": message, "results": []}

    try:
        with snapshot():
            return fn()
    except NoData as e:
        return error("no_data", str(e))
    except OSError as e:
        return error("io", f"本地文件操作失败（{type(e).__name__}），请检查空间和权限")
    except ValueError as e:
        return error("invalid", f"参数或数据无效：{e}")
    except sqlite3.DatabaseError as e:
        return error("database", f"本地数据读取失败（{e}）；运行 `jobradar update --force` 重新下载")


Period = Literal["today", "yesterday", "this_week", "last_week", "this_month", "last_month"]
Topic = Literal[
    "attendance", "duration", "work_mode", "conversion", "arrival", "pay",
    "experience", "degree", "major", "language", "graduation", "enrollment",
    "travel", "shifts", "work_permit", "materials", "application_window",
]
ReviewField = Literal["degree", "city", "grad_year", "deadline"]
DateKind = Literal["published", "updated", "mixed", "notice", "unverified", "missing"]


@server.tool()
def search_jobs(company: str | None = None, category: str | None = None, city: str | None = None,
                recruit_type: str | None = None, grad_year: int | None = None,
                keyword: str | None = None, text: str | None = None,
                include_closed: bool = False, limit: int = 30,
                contains: bool = False, dedupe: bool = True,
                exclude_store: bool = False,
                deadline_before: str | None = None,
                deadline_after: str | None = None,
                cities: list[str] | None = None, exclude_cities: list[str] | None = None,
                exclude_keywords: list[str] | None = None, exclude_companies: list[str] | None = None,
                include_unknown_grad_year: bool = False, include_frontline: bool = False,
                exclude_categories: list[str] | None = None, observed_only: bool = False,
                degree: Literal["大专", "本科", "硕士", "博士"] | None = None,
                sort_by: Literal["deadline", "recent", "source_date"] | None = None,
                source_date_after: str | None = None, source_date_before: str | None = None,
                source_date_kind: DateKind | None = None, missing_field: ReviewField | None = None,
                source_kind: Literal["official", "aggregator", "unknown"] | None = None,
                record_kind: Literal["position", "recruitment_notice", "unknown"] | None = None,
                source_state: Literal["enabled", "disabled", "unknown"] | None = None,
                after: str | None = None,
                lang: Literal["zh", "en", "ja", "ko", "es", "fr", "de", "ru"] | None = None,
                title_any: list[str] | None = None,
                within_ids: list[str] | None = None,
                variant_of: str | None = None,
                focus: list[Topic] | None = None,
                exclude_ids: list[str] | None = None,
                latest_ok_only: bool = False,
                first_seen_period: Period | None = None,
                source_id: str | None = None,
                review_unknowns: bool = False) -> dict:
    """搜索在招岗位。recruit_type: campus(校招)/intern(实习)/social(社招)；
    focus 只为取回的岗位增加所选主题原文片段，不参与筛选或资格判断。
    variant_of 与 dedupe=false 一起展开指定 ID 的同组记录。保留此前筛选条件。
    within_ids 只在给定原始 ID 里再次搜索，最多100项；按新条件排序，shortlist.missing_ids 表示库中未找到。
    company 为公司名（支持「中核」这类简称映射）；匹配不上时返回空 + company_match 说明是
    「未收录」还是「命中多家」，不要据此推断该公司没在招。contains=True 才按子串匹配；
    默认dedupe=True折叠同公司、标题、城市、类型、届次、学历、部门、批次和截止日相同的记录（variants为原条数）；
    dedupe=False查看全部记录；折叠是展示分组，不保证多条req职责完全相同。
    recruit_type为campus或intern时默认过滤明确的一线门店、房产经纪标题，保留产品、技术等专业岗位反例；
    用户想找咖啡师、店员等岗位时传include_frontline=True，不能与exclude_store=True同时用。
    不限类型与social不默认过滤，exclude_store=True可主动过滤；exclude_categories按固定大类或子类排除。
    frontline_filter报告模式与未折叠的排除记录数；正文检索不复算数量时为null，不能编造。
    结果为 0 且该公司在日历里有条目时，返回里的 calendar 字段给出 `jobradar calendar --group X`，
    按它引导用户，不要说"这家公司没在招"。
    category 匹配职类大类或子类（如 技术、算法、后端、产品）；keyword 只匹配岗位标题；
    text 为全文检索（标题 + JD 职责/要求原文，空格分隔的词须全部出现，如 "PyTorch 大模型"），
    结果带 match（JD 中命中处的片段，仅标题命中时为 null）。
    text_observed_at 是该正文的实际观测时间，不等于列表最近刷新时间。
    source_kind 按官方或聚合来源筛选，record_kind 区分单个岗位和招聘简章，source_state 按来源启用状态筛选。
    unknown 表示本版本来源目录缺少该项证据。筛选在折叠、统计和截断前执行。
    用户要求最近确认的岗位时，observed_only=True 仅保留启用来源过去48小时内最近成功采集仍出现的记录。
    cities是城市并集，不能与city同时用；exclude_cities排除包含任一指定城市的整条记录，缺失城市仍未知。
    exclude_keywords只排除标题中的字面量；exclude_companies按确定公司主体排除，歧义时返回错误。
    include_unknown_grad_year=True需同时给grad_year；未知候选标为grad_year_match=unknown，不能声称符合。
    有结果仍需读filter_coverage/hints和source_warnings；category_match.available返回安装包支持的固定职类。
    qualification_evidence/field_warnings只提示正文证据和字段冲突，不替代资格核实。
    默认自动隐藏明示截止日已过的岗位（按北京时间，截止当天仍保留）；include_closed=True
    可查已下架或已到期的历史记录。来源没有截止日时不会仅因记录陈旧而隐藏。
    deadline_before / deadline_after 为 YYYY-MM-DD，按**网申截止日**筛（"这周快截止的"用
    deadline_before=本周日）。只有源里明确写了截止日的岗位参与比较，字段覆盖率以本次 stats 为准，
    所以返回为空不等于"没有快截止的岗位"，要在回答里说明这个口径。
    degree 为求职者学历，未知字段请去掉学历条件另查，degree_match=conflict 必须单列核实。
    sort_by=deadline 按截止日排序，未知在后；recent 按最近观测排序。默认按发现时间，有截止范围时按截止日。
    title_any 标题至少包含一个给定字面量，最多16项；与 keyword 取交集。
    exclude_ids 精确排除原始岗位 ID，最多100项，只排除对应记录，不排除同名岗位。
    latest_ok_only 只看48小时内、最近一次尝试成功且当次出现的启用来源岗位。
    first_seen_period 按北京时间筛选首次收录周期，不能推断企业发布时间。
    source_id 按来源健康查询返回的完整来源 ID 精确追查岗位。
    review_unknowns 仅补查城市、届次、学历、截止日中所筛条件有缺失且无已知不符的记录。
    source_date_after / source_date_before 为含两端的来源日期范围，source_date 按该日期倒序。
    来源日期按当前适配器区分发布 published、更新 updated、混用 mixed、公告 notice、未确认 unverified 和缺失 missing。
    仅看标注发布日期的岗位用 source_date_kind=published，不等于企业首次发布。无日期不能证明没发布。
    补查未知时仅移除目标条件并给 missing_field=degree、grad_year、city 或 deadline。
    review_only=true 的整组只供复核，不等于符合。
    续查时保留上轮筛选与排序，after 传上轮 next_page，limit 可以调整。next_page 为空即结束。
    lang 可选，指定后额外返回对应语言的文字清单 summary，保留企业原文。"""
    def run():
        text_cm = db("text", required=False)
        with db("jobs") as conn, text_cm as text_conn:
            if text and text_conn is None:
                raise NoData("全文检索需要 JD 原文库：先运行 `jobradar update`")
            meta = {}
            rows = q.search_jobs(conn, company=company, category=category, city=city,
                                 recruit_type=recruit_type, grad_year=grad_year, keyword=keyword,
                                 text=text, text_conn=text_conn, include_closed=include_closed, observed_only=observed_only,
                                 limit=min(limit, 200), after=after, within_ids=within_ids, variant_of=variant_of,
                                 focus=focus, contains=contains, meta=meta, degree=degree, sort_by=sort_by,
                                 source_date_after=source_date_after, source_date_before=source_date_before,
                                 source_date_kind=source_date_kind, missing_field=missing_field,
                                 review_unknowns=review_unknowns, source_id=source_id,
                                 first_seen_period=first_seen_period, latest_ok_only=latest_ok_only,
                                 exclude_ids=exclude_ids, title_any=title_any,
                                 source_kind=source_kind, record_kind=record_kind, source_state=source_state,
                                 dedupe=dedupe, exclude_store=exclude_store,
                                 deadline_before=deadline_before,
                                 deadline_after=deadline_after, cities=cities, exclude_cities=exclude_cities,
                                 exclude_keywords=exclude_keywords, exclude_companies=exclude_companies,
                                 include_unknown_grad_year=include_unknown_grad_year,
                                 include_frontline=include_frontline, exclude_categories=exclude_categories)
            payload = envelope(conn, rows, **meta)
            hints = list(meta.get("hints", []))
            if not rows and company:
                with db("calendar", required=False) as cal:
                    if cal is not None and (ch := q.calendar_hint(cal, company)):
                        payload["calendar"] = ch
                        hints = [h for h in hints if "公司名没有唯一确定" not in h]
                        hints.append(q.calendar_supplement_hint(meta, ch) +
                                     f"（届次：{'、'.join(map(str, ch['grad_years'])) or '未标注'}；"
                                     f"批次：{'、'.join(ch['project_types']) or '未标注'}）")
                        if ch.get("apply_url"):
                            hints.append(f"投递入口：{ch['apply_url']}")
                        if ch.get("hint"):
                            hints.append(ch["hint"])
            if hints:
                payload["hints"] = hints
            if lang:
                from jobradar.presentation import render_search

                payload["summary"] = render_search(payload, lang, "text")
            return payload
    return _guard(run, lang)


@server.tool()
def get_job(job_id: str | None = None, also: list[str] | None = None, previous_as_of: str | None = None,
            focus: list[Topic] | None = None,
            url: str | None = None) -> dict:
    """按上一轮实际展示的 id 读取详情，含已下架岗位和可用 JD 原文。不要按新排序复查旧序号。
    只有公开链接时可单独传 url，仅匹配本地记录，不联网。url_match.match 为 ambiguous 或 listing 时，
    用候选标题和公司澄清后再按 ID 获取。none 只表示链接未匹配。不要传带账号或凭据的地址。
    追加 ID 放在 also 中，总计最多 20 个。按请求顺序去重，request_slots 按原顺序列出每个 ID 在
    results 的位置（从 1 开始，缺失为 null）。可传上一轮 data_as_of 标记数据时间变化。
    focus 可选，指定后仅返回所选主题的 JD 原文片段 passages，按字段标注字符区间。不要从未命中推断没有要求。
    遇到 clipped、more_for、unmatched_topics 或表述有歧义时省略 focus 取完整正文。"""
    def run():
        with db("jobs") as conn, db("text", required=False) as text_conn:
            meta = {}
            rows = q.lookup_job(conn, text_conn, job_id=job_id, also=also, url=url,
                                previous_as_of=previous_as_of, focus=focus, meta=meta)
            return envelope(conn, rows, **meta)
    return _guard(run)


@server.tool()
def recent_changes(days: int | None = None, company: str | None = None, types: list[str] | None = None,
                   limit: int = 200, contains: bool = False, period: Period | None = None,
                   start_date: str | None = None, end_date: str | None = None,
                   recruit_type: Literal["campus", "intern", "social"] | None = None,
                   by: Literal["company"] | None = None) -> dict:
    """岗位变化。open 首次收录、close 下架、change 变更、reopen 重开。收录时间和企业发布时间有区别。
    recruit_type 按岗位当前的招聘类型筛选。by=company 按公司汇总，n 是事件次数，distinct_jobs 是不同记录数。
    按公司汇总时 total 为公司数，matching_events 为筛选后的总事件数。需要原始链接时按公司另查事件明细。
    指定公司时看 observation_coverage，采集有缺口时零事件不能解读成没有变化。
    天数 days 是滚动窗口，默认过去 7 天。本周用 period=this_week（北京时间周一至查询时刻）。
    也可指定首尾都包含的 start_date、end_date。三种时间口径互斥，返回 window 与 UTC 起止。"""
    def run():
        with db("jobs") as conn:
            rows, meta = q.change_report(conn, days=days, period=period, start_date=start_date, end_date=end_date,
                                         company=company, types=types, limit=min(limit, 500),
                                         recruit_type=recruit_type, by=by,
                                         contains=contains, now=now_ts())
            return envelope(conn, rows, **meta)
    return _guard(run)


@server.tool()
def new_jobs_by_category(days: int | None = None, limit: int = 10, company: str | None = None,
                         contains: bool = False, period: Period | None = None,
                         start_date: str | None = None, end_date: str | None = None,
                         recruit_type: Literal["campus", "intern", "social"] | None = None) -> dict:
    """recruit_type 按当前招聘类型筛选。首次收录的岗位按当前职类统计，不含重新开放。company 可选。total 表示职类数。
    days 为滚动天数，默认 7 天。自然周或月用 period。具体日期用 start_date 与 end_date。
    指定公司时看 observation_coverage 的来源成功天数。三种时间口径互斥，自然日按北京时间，周一为周首。"""
    def run():
        with db("jobs") as conn:
            rows, meta = q.change_report(conn, days=days, period=period, start_date=start_date, end_date=end_date,
                                         company=company, by="category", recruit_type=recruit_type, limit=min(limit, 50),
                                         contains=contains, now=now_ts())
            return envelope(conn, rows, **meta)
    return _guard(run)


@server.tool()
def compare_roles(companies: list[str], category: str | None = None, keyword: str | None = None,
                  text: str | None = None, per_company: int = 5, city: str | None = None,
                  recruit_type: str | None = None, grad_year: int | None = None,
                  include_frontline: bool = False, exclude_categories: list[str] | None = None,
                  source_kind: Literal["official", "aggregator", "unknown"] | None = None,
                  record_kind: Literal["position", "recruitment_notice", "unknown"] | None = None,
                  source_state: Literal["enabled", "disabled", "unknown"] | None = None,
                  observed_only: bool = False, dedupe: bool = False,
                  degree: Literal["大专", "本科", "硕士", "博士"] | None = None,
                  sort_by: Literal["deadline", "recent", "source_date"] | None = None,
                  source_date_after: str | None = None, source_date_before: str | None = None,
                  source_date_kind: DateKind | None = None, missing_field: ReviewField | None = None,
                  cities: list[str] | None = None, exclude_cities: list[str] | None = None,
                  exclude_keywords: list[str] | None = None, include_unknown_grad_year: bool = False,
                  deadline_before: str | None = None, deadline_after: str | None = None,
                  focus: list[Topic] | None = None,
                  title_any: list[str] | None = None,
                  exclude_ids: list[str] | None = None,
                  latest_ok_only: bool = False,
                  first_seen_period: Period | None = None,
                  source_id: str | None = None,
                  review_unknowns: bool = False) -> dict:
    """取多家公司同类岗位的 JD 原文，供对比要求差异。按职类 category、标题关键词 keyword、
    标题并集 title_any 或 JD 全文 text 选岗位（至少给一个）。missing_companies 是未收录公司；no_matching_jobs
    是已收录但筛选后没有岗位；ambiguous_companies 需要澄清名称。旧字段 not_found 汇总所有空结果，
    不能据此认定公司未收录或没有招聘。shared_employers 列出指向同一主体的输入，不可相加。校招/实习默认过滤明确的一线岗位，include_frontline=True可包含；
    筛选与 search_jobs 共用同一实现，可统一选择来源、城市、学历、截止日和最近观测。
    title_any 标题至少包含一个给定字面量，最多16项；与 keyword 取交集。
    exclude_ids 精确排除原始岗位 ID，最多100项，只排除对应记录，不排除同名岗位。
    latest_ok_only 只看48小时内、最近一次尝试成功且当次出现的启用来源岗位。
    first_seen_period 按北京时间筛选首次收录周期，不能推断企业发布时间。
    source_id 按来源健康查询返回的完整来源 ID 精确追查岗位。
    review_unknowns 仅补查城市、届次、学历、截止日中所筛条件有缺失且无已知不符的记录。
    source_date_after / source_date_before 和 source_date_kind 与搜索口径相同，区分发布与更新时间。
    missing_field 只补查目标字段未知的记录。review_unknowns 保留原条件，单列缺一项或多项的记录。
    review_only=true 不能视为符合。
    默认保留全部原记录，dedupe=True 在每家公司内先折叠再截取。company_counts 给出各自口径。
    focus 可按与 get_job 相同的主题只返回原文片段，未命中不代表不限。
    exclude_categories排除固定职类，company_filters说明各公司的过滤情况。"""
    def run():
        with db("jobs") as conn, db("text", required=False) as text_conn:
            if text_conn is None:
                return {"error": "对比需要 JD 原文库：运行 `jobradar update`", "results": {}}
            if not category and not keyword and not text and title_any is None:
                return {"error": "需要 category、keyword、title_any 或 text", "results": {}}
            meta = {}
            out = q.compare_roles(conn, text_conn, companies, category, keyword=keyword, text=text,
                                  per_company=min(per_company, 20), meta=meta, focus=focus, city=city,
                                  recruit_type=recruit_type, grad_year=grad_year,
                                  include_frontline=include_frontline, exclude_categories=exclude_categories,
                                  source_date_after=source_date_after, source_date_before=source_date_before,
                                  source_date_kind=source_date_kind, missing_field=missing_field,
                                  review_unknowns=review_unknowns, source_id=source_id,
                                  first_seen_period=first_seen_period, latest_ok_only=latest_ok_only,
                                  exclude_ids=exclude_ids, title_any=title_any,
                                  source_kind=source_kind, source_state=source_state, record_kind=record_kind,
                                  observed_only=observed_only, dedupe=dedupe, degree=degree, sort_by=sort_by,
                                  cities=cities, exclude_cities=exclude_cities, exclude_keywords=exclude_keywords,
                                  include_unknown_grad_year=include_unknown_grad_year,
                                  deadline_before=deadline_before, deadline_after=deadline_after)
            return envelope(conn, out, category=category, keyword=keyword, text=text,
                            not_found=[c for c, v in out.items() if not v], **meta)
    return _guard(run)


@server.tool()
def company_trend(company: str, step_days: int = 7, contains: bool = False,
                  recruit_type: Literal["campus", "intern", "social"] | None = None,
                  start_date: str | None = None, end_date: str | None = None) -> dict:
    """按 open、close、reopen 还原公司岗位记录数。可按当前招聘类型过滤。
    日期范围为同时指定的 start_date 和 end_date，按北京时间含两端。step_days 采样间隔，默认 7 天。
    读 trend_scope 的实际起止和历史不足提示。查 observation_coverage 的来源成功天数，曲线持平不保证没有变化。
    按当前归属与截止日推算，不能推断招聘人数。"""
    def run():
        with db("jobs") as conn:
            meta = {}
            rows = q.company_trend(conn, company, until=now_ts(), step_days=step_days,
                                   contains=contains, meta=meta, recruit_type=recruit_type,
                                   start_date=start_date, end_date=end_date)
            return envelope(conn, rows, company=company, **meta)
    return _guard(run)


@server.tool()
def data_status(verbose: bool = False, company: str | None = None, source_id: str | None = None,
                last_status: Literal["ok", "failed", "rejected"] | None = None,
                problems_only: bool = False, include_companies: bool = False,
                source_state: Literal["enabled", "disabled", "unknown"] | None = None) -> dict:
    """默认返回计数与最多十个异常来源。按当前快照各来源最近一次尝试筛选，非当天采集报告。
    problem_groups 分组解释异常来源与可见记录数，每个异常来源只计一次。
    source_state 按客户端内置目录筛选。by_source_state 是筛选后所有来源按状态的计数。
    可指定 company、source_id 或 last_status。include_companies 为每个来源给出最多五家与历史记录
    有关联的公司，omitted_companies 为省略数，无法归属留空。指定公司后只统计其可见记录。
    筛选时 results 默认最多十个来源，omitted_sources 为省略数，verbose 可展开全部来源。"""
    def run():
        with db("jobs") as conn:
            rows, meta = q.status_report(conn, now=now_ts(), verbose=verbose, company=company, source_id=source_id,
                                         last_status=last_status, problems_only=problems_only,
                                         include_companies=include_companies, source_state=source_state)
            return envelope(conn, rows, **meta)
    return _guard(run)


@server.tool()
def calendar(group: str | None = None, company: str | None = None, project_type: str | None = None,
             grad_year: int | None = None, origin: str | None = None, open_on: str | None = None,
             city: str | None = None, direction: str | None = None,
             deadline_before: str | None = None, deadline_after: str | None = None,
             has_tracks: bool = False, has_window: bool = False,
             include_expired: bool = False, limit: int = 50, confirmed_open_only: bool = False) -> dict:
    """招聘日历：各公司的招聘项目（提前批/秋招正式批/暑期实习/社招…）、届次、方向、网申时间、城市、投递入口与来源。
    覆盖抓不到 JD 的大厂（人工从官方公众号/官网/政府平台整理，origin=manual），以及数据层自动生成的条目（origin=auto）。
    group 集团（如 阿里巴巴）、company 具体公司或产品（如 飞猪）、project_type 子串匹配（如 秋招、实习）；
    open_on=YYYY-MM-DD 返回该日可能开放的候选，包含窗口未知项，不能把total说成确定可投数量；
    window_counts汇总本页明确窗口与未知数量，scope=returned仅代表返回页。
    confirmed_open_only=True需同时给open_on，仅保留明确起止且证据作用域为整个批次的窗口；
    即使窗口明确，也需核实原页是否仍能投递。jd_status=linked 表示可用 search_jobs 查到 JD；
    jd_status=blocked 时用用户语言说明仅有日历入口，附 apply_url 并提醒到官方页核对。
    默认按北京时间自动隐藏已明确截止的批次；include_expired=True 查询历史。
    传 open_on 时以指定日期判断开放情况。缺少截止日不能视为已截止。
    deadline_scope=job_evidence 的日期来自岗位样本，不能据此说整批结束；这类条目不因单岗到期整批隐藏。

    按城市/方向/截止日筛（回答「我能在北京投什么」「11 月前截止的还有哪些」用这几个参数）：
    city（如 北京）、direction（方向名子串，如 算法 / 技术类）、deadline_before / deadline_after（YYYY-MM-DD）。
    has_tracks=True 只返回有方向的条目，has_window=True 只返回有网申时间的条目（起止**任一**有值即可，
    只有截止日的也算——那正是「什么时候之前必须投」）。

    重要口径：只有部分条目写了城市和截止日（覆盖率以本次 stats 为准），
    所以「city=某地 返回空」不等于「该地没有岗位」，回答时要说明这一点，不能让用户以为没机会。
    另外条目里 project_type=社招 的那些是社招板岗位，没有届次也没有批次窗口，别当校招批次讲。"""
    def run():
        with db("calendar") as conn:
            meta = {}
            rows = q.calendar_entries(conn, group=group, company=company, project_type=project_type,
                                      grad_year=grad_year, origin=origin, open_on=open_on,
                                      city=city, direction=direction,
                                      deadline_before=deadline_before, deadline_after=deadline_after,
                                      has_tracks=True if has_tracks else None,
                                      has_window=True if has_window else None,
                                      include_expired=include_expired,
                                      confirmed_open_only=confirmed_open_only,
                                      limit=min(limit, 200), meta=meta)
            env = envelope(None, rows, as_of=q.calendar_as_of(conn), **meta)
            # 空结果不能只说「没有」：把「是因为筛选太窄还是真的没有」讲清楚
            if not rows and (city or direction):
                env["advice"] = q.calendar_filter_advice(
                    conn, city=city, direction=direction, group=group, company=company,
                    project_type=project_type, grad_year=grad_year, origin=origin, open_on=open_on,
                    has_tracks=has_tracks, has_window=has_window, include_expired=include_expired,
                    confirmed_open_only=confirmed_open_only,
                    deadline_before=deadline_before, deadline_after=deadline_after)
            return env
    return _guard(run)


@server.tool()
def stats() -> dict:
    """覆盖率：固定目标池公司中有招聘日历的、有 JD 的，按行业分布；岗位、JD 正文数量与字段覆盖率（jobs.fields）。"""
    def run():
        out = {}
        with db("calendar", required=False) as cal_conn, db("jobs", required=False) as jobs_conn, \
                db("text", required=False) as text_conn:
            if cal_conn is not None:
                out["calendar"] = q.calendar_stats(cal_conn)
                out["calendar_as_of"] = q.calendar_as_of(cal_conn)
            if jobs_conn is not None:
                out["jobs"] = q.data_summary(jobs_conn, text_conn)
        if not out:
            raise NoData("本地没有数据：先运行 `jobradar update`。")
        return out
    return _guard(run)


def main(argv: list[str] | None = None):
    """MCP stdio 服务器。默认无参数直接跑；`--help/--version` 给出说明，避免用户一脸茫然。"""
    import argparse

    _ver = __version__

    ap = argparse.ArgumentParser(
        prog="jobradar-mcp",
        description="job_radar MCP server (stdio). Put this command in your MCP client config; no arguments needed.",
    )
    ap.add_argument("--version", action="version", version=f"jobradar-mcp {_ver}")
    ap.parse_args(argv)
    server.run()


if __name__ == "__main__":
    main()
