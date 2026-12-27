# 招聘日历与时间

## 先确定在问哪种日期

| 用户意图 | 调用与判据 |
|---|---|
| 具体岗位何时截止 | `search_jobs` 或 `get_job` 的 `apply_end`，有时刻按原文，只有日期就保留日期粒度 |
| 集团、品牌、批次或投递入口 | `calendar` 的 `group` 查集团，`company` 查公司或产品，`project_type` 查项目，如秋招或实习 |
| 指定某天的网申窗口 | `calendar(open_on="YYYY-MM-DD")`。仅要已知完整窗口时同时设 `confirmed_open_only=true` |
| 本周收录、重新开放、发生变化、确认下架 | `recent_changes` 依次用 `types` 里的 `open`、`reopen`、`change`、`close` |
| 某时段首次收录的职类 | `new_jobs_by_category` 的 `n` 以当前职类归组，`total` 是职类数。单列未分类 |
| 招聘规模变化 | `company_trend` 的采样日及 `open` 记录数，报告覆盖起止与采样间隔。不要换算成招聘人数 |

时间按北京时间理解。相对日期换成具体年月日后再说清区间。默认检索隐藏已经明确截止的记录，截止当天保留，未知日期留空。问历史岗位才开 `include_closed`，历史日历用 `include_expired`。截至本周末和本周内是不同范围。筛选快截止用 `deadline_before`，有下界再给 `deadline_after`。仅按 `sort_by=deadline` 排序仍会在末尾看到未知日期。

## 日历能证明什么

- 每条按项目或批次解释。给出 `source` 的名称及链接、`as_of` 核实日期和 `apply_url`。社招板可能汇集大量岗位，不能按校招批次讲。
- `origin=manual` 源自人工整理，`auto` 来自岗位汇总。检查 `field_evidence` 和 `deadline_scope`。`job_evidence` 只支持岗位样本日期。即使最早截止日已过，仍不能判定整批结束。高校公告的展示期限、备注中的旧日期、采集的 `observed_from/to` 均不能代替企业网申时间。
- `has_window=true` 表示起止至少有一端。`open_on` 默认包含未知窗口。读 `window_status` 和 `window_counts`，后者仅统计返回页。完整日期范围不能证明系统还接受申请。
- `jd_status=linked` 时用 `jd_company` 继续查岗位。`blocked` 时给出可确认的日历事实、原入口及 `hint` 的限制，不尝试绕过访问限制。
- 城市、届次、方向、截止日可能缺失。筛选为空时先说明哪些字段限制了命中，再单列去掉该字段后的补查。`advice` 的含义要带给用户。

## “只看这周新发布的”

用 `search_jobs`，`source_date_after` 和 `source_date_before` 给出本周一至今天的本地日期，含两端。
传 `source_date_kind=published`、`sort_by=source_date`。只看官方单个岗位时再限定 `source_kind=official` 与 `record_kind=position`。
CLI 的同名选项用连字符，例如 `--source-date-kind published --sort-by source_date`。
回答“来源标注在这段时间发布”，保留原始日期与入口。不要承诺首次发布。

`publish_at` 是历史字段，不能按字面一概视为发布日。`source_date_kind` 按当前适配器判断日期口径，
并未保存每条历史记录的原始字段。`updated` 表示更新时间，`mixed` 表示发布和更新共用一列，
`notice` 属于公告，`unverified` 是口径待核对，`missing` 是没有来源日期。未知不等于没有发布。
补查这几类时另列，不能把它们计入用户要求的发布数量。按来源日期排序而没有限定日期时，缺失排最后。

## “最近三天哪些公司下架了校招岗位？”

调用 `recent_changes(days=3, types=["close"], recruit_type="campus", by="company")`，
等价命令为 `jobradar diff --days 3 --types close --type campus --by company`。公司和招聘类型采用岗位当前记录，
不能断言事件发生时的标签完全相同。`total` 按公司计，`matching_events` 为全部匹配事件次数，
`distinct_jobs` 为涉及的不同记录数。岗位重开后再次下架可能产生多次事件。按公司看 `by_type` 和 `latest_event_at`。
用户要具体链接时保留公司、类型、时间、事件名，移除 `by` 后查明细。返回受限时说明只列了部分公司。

## “这家公司上个月的校招岗位数怎么变？”

`company_trend` 传公司全名、`recruit_type=campus`、上个月首尾 `start_date` / `end_date` 和采样间隔 `step_days`。
先读 `trend_scope.sample_start` 与 `sample_end`。`history_short=true` 表示起点早于最早观测，不能把缺少的日期填零。
只有一个点时只报该点。变化按实际首尾计，基数为零不报百分比。
底层依据收录、下架、重开事件恢复间隔。缺少状态事件的记录按首次观测与确认下架日估算，
`records_without_state_events` 给出数量。公司、渠道和截止日沿用当前记录，无法完整还原历史字段变更。
`open` 的单位是记录，同岗多条和公告可能影响数量，不能解读为招聘人数或已录取人数。

## 时间窗口

- “本周新收录且仍可见的上海实习”直接用 `search_jobs(first_seen_period="this_week", city="上海", recruit_type="intern")`。本地使用 `--first-seen-period this-week`。按 `first_seen_window` 核实北京时间范围，可叠加城市、截止日与公司。公司对比也支持。此处只看首次发现，重开另用 `recent_changes`，雇主标注的日期另查 `source_date_kind`。
- `period` 可选 `today`、`yesterday`、`this_week`、`last_week`、`this_month`、`last_month`。周一零点起算，当前周期只算到查询时刻。CLI 用连字符，例如 `--period this-week`。
- 最近七天用滚动 `days=7`。指定日期用 `start_date` 与 `end_date`，含两端。三种方式互斥。说明实际的 `window` 和数据截至时间，快照晚于事件不代表原文有更新。
- `first_seen` 只说明首次观测。`last_seen` 只说明最近观测。追问“企业什么时候发布”须有企业发布日期或明确原文。找不到则说缺少发布日期，不能用观测时间代替。
- `close` 是系统确认时点，连续成功采集缺席才会确认。历史窗没有事件、公司未收录、没有符合的当前岗位分开答。不能用两次搜索自行拼接变更记录。

## 零事件与水平曲线

只要指定了公司，就核对 `observation_coverage`。这项统计使用同一查询时段和招聘类型，只考虑截至时段末已收录过该类岗位的关联来源，从第一条关联记录起计。它衡量来源采集，无法证明某条岗位当天出现或雇主没有变化。

- `days` 是触及的北京时间自然日期数。滚动 72 小时可能跨四个日期。按天看 `days_with_success`（至少一个关联来源成功）与 `days_all_sources`（所有关联来源均成功），同日多次成功只算一天。
- `unknown` 没有可确认的关联来源。`no_success` 窗口内没有成功记录，报告 `last_success_before` 或说明未知。`partial` 说明存在缺口。此时即使跨日数量相同，也不能断言招聘稳定。
- `daily_activity` 只说明每天都有相应来源的成功记录。共享平台、采集间隔、期间新接入的数据源、时段首尾不足一天和历史保留范围都会影响解读。比较本周与上周时指出本周是否已结束。