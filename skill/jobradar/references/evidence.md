# 判断证据与补查

## 先辨认失败发生在哪一步

1. 没有可执行工具或返回 `error` 时说明限制，先修复接入。不可用、调用失败与零命中分开回答。
2. 检查 `company_match.match`。`exact` 或 `alias` 表示确定主体。`contains` 说明子串命中，核对 `matched`。仅用户要求模糊范围时传 `contains=true`。`ambiguous` 展示候选供辨认，`none` 只说明此名称在本库未匹配，不代表该公司停止招聘。
3. 确认主体但筛选无结果时检查 `empty_reason`、`category_match` 和 `filter_coverage`。职类按标题归类，缺失时用 `keyword` 查标题，再用 `text` 查正文线索，空格分词要求全部命中。保留原请求中其余条件，说明补查范围变化。不要用技能词命中代替资格判断。
4. 有结果也要读 `hints`。届次和日期缺失可能使部分记录落在筛选外。有意保留未知届次时传 `include_unknown_grad_year=true`，按 `grad_year_match` 拆开说明。`unit=records` 是原记录口径，与折叠组数分开。未计算的数量保留未知。

5. 用户给的是事业群或子公司名时，先查该名称和日历。若没有结果，可在已确认的集团下用标题或正文分别补查部门名。命中可能只是在介绍合作方，只有明确归属的岗位才放进主清单。
6. 职类相同也可能做不同工作。找软件后端时，芯片“数字后端设计”不应混入。先读标题和职责，再用 `keyword=后端开发` 核对一个较窄的样本。保留原范围里符合要求的同义标题，如“后台开发”。宽搜数量与补查数量不可相加。

## 来源、岗位与时间分开核对

- 只查官方具体岗位用 `source_kind=official` 和 `record_kind=position`。只看启用配置加 `source_state=enabled`。`aggregator` 保留公开聚合出处，`recruitment_notice` 按公告计，一则可能含多个岗位。`unknown` 不能靠名称猜测。租户重叠或别名合并时不能直接相加。
- 用户要最近仍出现的记录时传 `observed_only=true`，要求启用来源在过去 48 小时内成功采集且该条在最近成功采集中出现。`sort_by=recent` 只按最近观测排序。即使观测很新，也须分别检查截止时间、正文和入口。
- 先看 `closed_at`、`apply_end`，再看 `source_enabled`、`source_last_ok`、`last_seen` 和 `availability`。来源停用、过旧、状态未知、最近一次成功时没再见到，都标明原因并当作待核实的历史记录。缺席一次不能直接判定下架。
- `snapshot_stale=true` 时核对快照时间。时间缺失、超过 48 小时或超前都可触发，`snapshot_clock_skew=true` 时先核对时钟。若只有 `stale=true`，读个别岗位的限制和 `source_warnings`。`data_status` 默认仅展开部分异常，查单个来源才考虑 `verbose=true`。合规复核日期、正文观测时间、列表观测时间分开引用。

## 同一条件下比较

- 用 `compare_roles`，保留城市、招聘类型、届次、学历、来源和排除项。每家公司按 `per_company` 说明实际样本量。对比默认逐条，搜索默认折叠。要统一展示口径应显式指定相同的 `dedupe`。只比较已展示的几条则直接用 `get_job`，避免混入新样本。
- 先核对双方职责和招聘类型。比如算法大类可能含评测与产品，研发大类可能含采购。可另取标题包含“算法”的实习岗，或都含“研发项目管理”的校招岗，显式说明缩小了范围。分清资格要求、优先项和工作描述。没有同类样本就分开陈述。按“论文”找出的样本只能举例，不能用来估算论文要求占比。
- 先读 `shared_employers`。若英文名、简称和全名指向同一个收录主体，合并说明，不能当作多家公司比较或将记录数相加。规范化后的同名候选要请用户确认原样公司名。
- `missing_companies` 表示未匹配主体，`no_matching_jobs` 表示本次无匹配，`ambiguous_companies` 需确认主体。不要根据汇总字段 `not_found` 断言公司未收录。
- 引用每家的关键原句与链接，标明归纳和样本局限。`requirements` 为空仍需读 `description`。正文缺失、职位名称相近、样本数量不均时不要猜测门槛高低。
- 实习与校招默认过滤明确的一线门店及房产经纪标题。找此类岗位显式设 `include_frontline=true`，不要与 `exclude_store=true` 同用。解释 `frontline_filter` 的范围。全文检索的排除数量为空时保留未知。

## 哪些数据源最近抓取失败

- `by_source_state` 区分全部匹配来源的启用、暂停和未知数量。`source_state_counts` 仅统计本页。只查启用来源传 `source_state=enabled`（CLI `--source-state enabled`）。目录来自当前软件包，来源运行取自快照，未观测来源不在此表，不能将它当作全量采集日志。
- 用 `data_status(last_status="failed", include_companies=true)`，或 `jobradar sources --last-status failed --include-companies --summary`。这是快照中各来源最近一次尝试的状态。指定时间范围时再核对 `last_run`，不能当作某天运行的统计。已恢复的来源不列入本次失败。`rejected` 是未采纳结果，`stale` 检查距最近成功的时长，三者不可相加。
- `problem_groups` 以最新异常类型统计全部匹配的异常来源和各自的可见记录数。失败或拒收优先归入对应组；最近一次成功但过旧或超前才归入时间组。`ComplianceError` 表示访问规则检查未通过，不能据此判断站点停招。诊断只返回归类，不提供原始日志。
- 按受影响的可见记录数优先展示。默认最多十个来源，`omitted_sources` 为其余数量。要列全来源可用 `verbose=true`，CLI 去掉 `--summary`。核对具体来源传完整 `source_id`，按企业查用 `company`。
- 问“这个来源影响我的哪些岗位”时，原样传 `source_id` 给 `search_jobs`（CLI `--source-id`），保留个人硬条件。需要与健康报告的可见记录数核对时，要使用同样的公司范围、取消额外筛选并设 `dedupe=false`。结果只说明历史来源关联，不表示该公司已停招。
- 每个来源最多列五家关联公司，`omitted_companies` 为省略数。关联取自历史岗位，`records` 含已过期记录，`visible` 只排除已关闭和截止日已过的记录。共享来源要保留归属限制，空列表写“未找到关联公司”。无法据此判断企业目前是否招人。
