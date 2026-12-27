# 个人求职条件与连续追问

## 条件变更

每次查询前核对当前的公司、城市、招聘类型、届次、学历、岗位方向、截止范围和排序方式。
用户明确修改一项时替换旧值，保留其他仍然有效的条件；不把旧城市或旧届次继续带入。
“第二个”“刚才那三个”对应上次实际展示的岗位ID，不能重新搜索后按新排序取同一序号。
切换到另一个求职者时，不沿用前一个人的身份条件。

每轮在当前对话里保留实际展示顺序与对应的 `id`、`data_as_of` 和 `query`。用户让比较第 2、4、1 条时，
按这个顺序传 `get_job(job_id=第二条ID, also=[第四条ID, 第一条ID], previous_as_of=上轮时间)`。
每批至多 20 个。`request_slots` 与传入顺序一致，`result_position` 从 1 开始，空值表示本次没有取回。
重复 ID 共享一份结果。按槽位对应原序号，缺失的条目留空。`data_as_of_changed=true` 时告诉用户
最新数据截至何时，重新核对状态和原文。时间相同也不能保证招聘方页面没有变化。
只有链接或同名标题、没有足够信息定位旧结果时，先核对公司和标题，仍有歧义再追问。

“明年毕业”“今年毕业”按本次北京时间换算；海外毕业月份、实习还是全职等决定资格但未说清时，
先澄清关键歧义。毕业年份命中不等于满足全部资格，仍需检查专业、经验与原文要求。

“改成英文”只改变回答和展示语言。“先看最近确认的”改变排序，不自动取消原有的学历、城市或截止条件。“只看两天内仍在来源出现的”则需要另加 `observed_only=true`。如果还要排除最近尝试失败或被拒收的来源，用 `latest_ok_only=true`（`--latest-ok-only`），它包含上述 48 小时条件。默认不排除这类历史观测，两种结果都要回原站确认。若要求只看官方单岗，另加 `source_kind=official` 与 `record_kind=position`。如果用户问“新发布”，不能用最近观测代替公开发布日期。

## “我之前关注的链接现在还能投吗？”

有先前展示的 ID 时优先按 ID 查。只有公开链接时调用 `get_job(url=原始公开链接)`，或本地 `show --url`，
不同时传 ID。先排除账号、会话、签名或私密链接，不把它们送入命令参数。工具只匹配本地快照，不打开网址。

- `url_match.match=unique` 时核对公司、标题、`closed_at`、截止日、岗位与正文各自的观测时间。命中历史记录不代表页面还能访问。
- `listing` 表示项目列表，即使库里只对应一条也需确认。`ambiguous` 表示共用链接。按 `candidates` 里的公司、岗位和地点澄清后用对应 ID 复查，最多展示十个备选。勿默认第一条。
- `none` 表示快照里没有精确匹配。保留原链接的查询参数和片段，不擅自删除它们匹配其他岗位。用已知公司和标题另查，仍不能定位时说明需要哪项信息。无法匹配不能推断已下架。

## “只从刚才那几条里挑”

给 `search_jobs` 传 `within_ids`（CLI 重复 `--within-id`），只传实际展示的原始 ID，最多 100 项。按本次条件和排序重新筛选，逐项核实时传 `dedupe=false`。`shortlist.missing_ids` 仅表示本库找不到这些 ID。其他未返回的项目可能未通过条件、已下架、被折叠或在下一页；按旧序号或需查历史状态时仍用 `get_job`。旧清单为空就说明范围为空，不可省略限制去全库检索。

## “再给我几条”

“排除我已看的几条”用 `exclude_ids`（本地重复 `--exclude-id`），只传本次对话已知的原 ID，不索取投递截图或账号。按记录排除，不自动排除同组其他 ID 或相近岗位。变更排除清单必须清掉旧 `after`。

先处理已取回但还没展示的候选，避免重复或漏掉。若需要继续查询，沿用同一组原始工具参数和排序，
把上次 `next_page` 原样传给 `after`（CLI 用 `--after`）。`limit` 可以改，`next_page` 为空就停止。
`query` 是核对用的实际范围，含时间等只读字段，不能把它整个作为调用参数。
`page.first`、`last` 是本页在结果集中从 1 开始的序号，`remaining` 是后续条数，按 `count_unit` 理解。
`truncated` 说明这次只返回了全量中的一部分，最后一页也可能为真。

只要变更了条件、候选人或排序就从头查。跨北京时间日期、数据时间或结果边界变化使位置失效时，
说明变化，按当前条件重新检索，并用已经展示过的 ID 排除重复。勿猜位置、拼造标记或把续查失败当作没有岗位。

## 多个职位名称

“研发或开发，排除销售”用 `title_any=["研发","开发"]` 搭配 `exclude_keywords=["销售"]`，本地重复 `--title-any`。最多 16 种标题字面量。只需命中其中一个，同时命中仍只算一条记录。额外的 `keyword`、城市等条件均须满足。用户没有授权扩展方向时不添加相近工种。对比公司也可传同样的条件。

## 多城市与排除项

用户接受多个城市时用 `cities` 数组取并集（CLI为 `--cities`），不同时传旧的 `city`。
`exclude_cities` 排除记录列出的任一禁选城市，包含可选与禁选城市的多城市岗位也会整条排除。
未知城市仍未知，不能说已确认工作地符合。多个独立查询仍须按岗位ID合并，不能直接相加总数。
“优先北京，没有再看天津”按优先顺序检索，不把两个城市混成同级推荐。
公司总部和岗位工作地点分别解释，不从总部推断地点。
查一座或多座城市时，`filter_coverage.cities` 仅去掉正向城市条件，仍保留禁选城市和其他筛选。
`known` 表示列出了地点，不能推断地点一定精确到城市，也不表示符合目标城市。
`unknown` 是城市数组为空的记录数，补查用 `missing_field=city`。该数字与列表折叠后的组数分开，正文检索不复算时保留未知。

`exclude_companies` 按确定主体排除，歧义名称必须先澄清；未匹配主体时不能声称排除成功。
`exclude_keywords` 只排除标题字面量，不能表达“不要求英语”“非芯片软件岗”等完整语义。
这些语义条件仍需对实际结果逐条核对。筛选后不足需要继续取样时明确说明，
不把单页排除后数量说成全库数量，也不把未展示的结果当作已检查。

## 必须读取原文的要求

“找实习，把每周出勤要求也列出来”可直接给 `search_jobs` 传 `focus=["attendance"]`，CLI 用 `search --focus attendance`。只给本页附原文，不会排除没有证据的记录，也不判断是否满足。翻页时保留主题。

只核对一两项时可以给 `get_job` 传 `focus` 数组。出勤用 `attendance`，实习时长用 `duration`，
到岗用 `arrival`，办公方式用 `work_mode`，留用用 `conversion`，薪资用 `pay`。其他主题有
`degree`、`major`、`language`、`experience`。跨学年、留学或实习资格分别用 `graduation` 查毕业时间范围、`enrollment` 查在读要求。用原句核对月份与身份，不补填 `grad_year`；没有明确毕业月份时也不能从届次反推。
异地与跨境机会还可核实 `travel`（出差或外派）、`shifts`（排班）、`work_permit`（工作许可或签证支持）。一并核对频率、适用地区和否定词。仅说明雇主写明的条件，不能据此判断法律身份。
申请前用 `materials` 核对作品集等材料，`application_window` 查投递窗口原句。材料只列要求，不索取附件。原文时间与 `apply_end` 不一致时并列时间、范围和原始链接，提醒先核实，不反推一方正确。CLI 可重复传 `--focus`。
多公司比较同一主题时可直接给 `compare_roles` 传同一组 `focus`（CLI `compare --focus`），无需先拉取全部正文。分别说明各公司的样本量及主题缺失。
`passages` 给出原字段、原句和从 0 开始的左闭右开字符区间。每个主题最多三段，片段可能仅为检索线索。
当 `clipped` 为真、`more_for` 或 `unmatched_topics` 列出所问主题、限定词可能跨段或条款冲突时，
去掉 `focus` 读完整职责和要求。`has_text=false` 表示没有可读正文。未命中时不可推断该项没有限制。

全文查询的 `term_evidence` 为每个词提供一处命中。`start`、`end` 对应原字段里的命中词，`context` 是邻近文本，不保证完整。只命中 `title` 时不能说正文要求该项。注意否定和限定范围，必要时按 ID 复核完整原文。

薪资、工作经验、实习天数/时长、到岗日、转正、远程、出差和证书没有统一的结构化筛选。
可用标题或正文检索找线索，再读取详情核对；词语出现不等于条件成立，
例如“远程”可能出现在“不支持远程”，“经验”也可能出现在“经验不限”。
区分必需、优先、可协商和未知，不把“优先”写成硬性门槛。

用户问“本科能投吗”，用 `degree=本科` 查已知最低学历不高于本科的记录，再去掉该条件并加 `missing_field=degree` 只查未归类项。如果用户只问“哪些岗位写明要求本科”，须另核对具体要求，不能把接受大专的结果混入。“在读”“即将毕业”与已取得学历需按岗位原文分别判断。

最低学历只能提供部分信息，不能代替专业、在校身份等要求；空值不等于不限。
`qualification_evidence.degree.conflict=true` 时并列说明已存学历字段和正文候选要求；
正文提取只是定位证据，不能覆盖原字段或代替资格确认，必须注明其观测时间。
薪资未公开时保留未知，不根据公司、职级或市场行情补值。
`text_state` 指正文是否在 48 小时内取得。`older_than_48h`、`undated` 或 `clock_skew` 需说明时效限制。`not_loaded` 表示未加载正文库，`missing` 表示该条没有可读正文。`text_before_listing=true` 表示正文早于岗位最近观测，不能称刚更新。正文的 `text_observed_at` 与岗位的 `last_seen` 分开说明，旧正文不能当成本次刚核实。

## 只查信息不全的候选

先保留严格结果。若要补查多项同时缺失的情况，完整保留原城市、学历、届次和截止日条件，去掉 `after`，启用 `review_unknowns=true`（`--review-unknowns`）。该清单至少缺少一项已筛字段，其他有值的筛选字段均须通过初筛。逐条列出 `review_fields`，不能称为严格匹配。其他条件仍保留。不与 `missing_field` 或 `include_unknown_grad_year` 合用。

用户担心遗漏或 `filter_coverage` 提示有未知项时，另开一次补查。删除下表中对应的条件，保留其他限定、排除项和口径，清掉旧的 `after`。缺失从未被解释成符合或不限。

| 需要核对 | 只移除 | `missing_field` |
|---|---|---|
| 最低学历未归入四档 | `degree` | `degree` |
| 届次不明 | `grad_year`、`include_unknown_grad_year` | `grad_year` |
| 工作地点未给 | `city` 或 `cities` | `city` |
| 截止日未写 | `deadline_after` 和 `deadline_before` | `deadline` |

CLI 用 `--missing-field`。`review_only=true` 时单列“待核实”，每条 `review_field` 指出缺口。
请核对原始值，如“中专”“不限”都可能未归入四档。多个补查集合可能相交，不能相加。
单项补查保留了其他硬条件，不能据此断言已覆盖多个字段都缺失的记录。

## 筛选过窄与推荐

保留用户原条件的结果；放宽城市、届次、类型或公司后的结果属于另一个范围，单独标明差异。
用于了解缺失字段的补充查询不能自动成为“符合要求”的推荐。
未经确认，不用往届、其他城市、社招或无明确届次的记录填满清单。

CLI与MCP默认折叠同公司、标题、城市、招聘类型、届次、学历、部门、批次和截止日相同的记录。
`count_unit=folded_groups` 是展示分组，`variants` 是组内记录数，不能称为独立机会数量。
`variants` 大于一且需要核实时，给 `search_jobs` 传 `variant_of=代表岗位ID` 并设 `dedupe=false`（CLI `--variant-of` 配合 `--no-dedupe`），沿用原筛选，清掉旧 `after`。新列表包含代表记录。`variant_reference_found=false` 表示参考 ID 已无法定位，不能拿相似标题替代。逐条按 ID 核实差异。
同组职责仍可能不同；需要完整逐条核验或事件统计时设 `dedupe=false`（CLI为 `--no-dedupe`）。
职类词不匹配时读 `category_match.available`；财务/会计映射到具体财务审计，不能默认放宽到全部职能。

选择“最适合”“最值得投”的岗位时说明比较维度，逐项对应已知条件及原文依据，
同时列出尚未确认的要求。不把先出现、公司名气或关键词命中当作资格保证。
展示数量、实际核对数量与全部匹配数量分别表述。

## 时间与投递入口

`days_to_deadline` 是记录的截止日减去北京时间查询日的自然日差。`deadline_state` 为 `today` 表示当天、`past` 已过、`upcoming` 尚未到、`unknown` 时间未知。优先核对 `closed_at`，已下架不能因日期未到而推荐。不要把自然日差换算成剩余小时。

临近截止的比较使用明确的 `apply_end`，优先展示更早的日期；未知截止日单列，不能混入日期范围。
最近新发现时间不等于企业发布日期。截止当天保留不意味着当前时刻一定可投，
没有具体时刻或原页确认时说明仅有日期证据。

岗位来源为招聘公告时，原链接可能先到学校或其他公告页；说明这是信息来源，
只在明确找到雇主申请入口后将其称为直接投递链接。
`url_scope=project_listing` 需要到项目列表按标题查找；若返回 `recorded_url`，它是保留的历史链接，
优先展示修正后的 `url` 并说明列表作用域，不能称为直达该岗位的申请页。
日历的 `company` 或 `product` 可以是子品牌或招聘项目，查询项目名称时使用公司/产品范围，
不要强行同时要求集团同名。


## 连续追问示例

以下调用需要 4.1.0 或更新版本。每步只选一种入口。先查数据时间。`<ID1>`、`<ID2>` 用第一步实际展示的原始 ID 替换；不够两条就明确说明，不填别的记录，不执行占位符。

### 1. 深圳研发或者开发都行，本科，先看两条，只看最新一次采集成功的

```json
{"tool":"search_jobs","arguments":{"title_any":["研发","开发"],"city":"深圳","degree":"本科","latest_ok_only":true,"limit":2}}
```

```bash
jobradar search --title-any 研发 --title-any 开发 --city 深圳 --degree 本科 --latest-ok-only --limit 2
```

### 2. 地点或学历没写全的也帮我找出来

单列“信息待确认”。若为空，说明只检查了上述条件的交集。

```json
{"tool":"search_jobs","arguments":{"title_any":["研发","开发"],"city":"深圳","degree":"本科","latest_ok_only":true,"review_unknowns":true,"limit":5}}
```

```bash
jobradar search --title-any 研发 --title-any 开发 --city 深圳 --degree 本科 --latest-ok-only --review-unknowns --limit 5
```

### 3. 最开始两条按截止日期先后列，没写的排后面

```json
{"tool":"search_jobs","arguments":{"within_ids":["<ID1>","<ID2>"],"sort_by":"deadline","dedupe":false,"limit":2}}
```

```bash
jobradar search --within-id "<ID1>" --within-id "<ID2>" --sort-by deadline --no-dedupe --limit 2
```

### 4. 按最初的第二、第一，核对毕业月份和申请材料

```json
{"tool":"get_job","arguments":{"job_id":"<ID2>","also":["<ID1>"],"focus":["graduation","enrollment","materials","application_window"]}}
```

```bash
jobradar show "<ID2>" --also "<ID1>" --focus graduation --focus enrollment --focus materials --focus application_window
```

### 5. 这两条我都看过了，按最初的条件继续推荐

重新查询时不传旧翻页位置，核实剩余记录是否与已看岗位同组。

```json
{"tool":"search_jobs","arguments":{"title_any":["研发","开发"],"city":"深圳","degree":"本科","latest_ok_only":true,"exclude_ids":["<ID1>","<ID2>"],"limit":3}}
```

```bash
jobradar search --title-any 研发 --title-any 开发 --city 深圳 --degree 本科 --latest-ok-only --exclude-id "<ID1>" --exclude-id "<ID2>" --limit 3
```

### 6. 单独比较腾讯和京东的开发岗，先不限制城市、学历和观测时间，只关心出差和排班

```json
{"tool":"compare_roles","arguments":{"companies":["腾讯","京东"],"keyword":"开发","focus":["travel","shifts"],"per_company":2}}
```

```bash
jobradar compare 腾讯 京东 --keyword 开发 --focus travel --focus shifts --per-company 2
```

只有原文明确写出时才判断是否要出差或轮班。若有一方没写，保留未知；各抽两条不能推断整家公司的制度。
