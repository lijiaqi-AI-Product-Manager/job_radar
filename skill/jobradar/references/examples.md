# 从提问到交付

## “本科，先看快截止的上海实习，给我一页英文清单”

先调用 `search_jobs` 读取结构化字段。MCP 参数示例：

```json
{"city":"上海","recruit_type":"intern","degree":"本科","sort_by":"deadline","lang":"en","limit":10}
```

不带学历再查询一次，区分原筛选和补查。查看候选详情，单列资格矛盾、没写截止日期或需要回原站核实的记录。只返回文字时，可直接使用以下命令的摘要：

```bash
jobradar search --city 上海 --type intern --degree 本科 --sort-by deadline --lang en --format text --limit 10
```

用户明确需要网页且平台支持本地执行和交付文件时，用相同条件导出。文件只包含本次搜索返回的候选，另行补查的岗位不会自动加入。确认文件生成且用户能访问后再给链接。若文件名已存在就另选新名称。

```bash
jobradar search --city 上海 --type intern --degree 本科 --sort-by deadline --lang en --format html --limit 10 --output shortlist.html
```

## 同一意图的八种表达

以下都表示“保留其他条件，换到深圳，按最近观测排序”。对应 `city=深圳`、`sort_by=recent`，替换旧城市，不能推断为仅看最近发布的岗位。

| 语言 | 提问 |
|---|---|
| zh | 其他条件不变，换成深圳，最近看到的排前面。 |
| en | Keep the other filters, switch to Shenzhen and show the most recently observed listings first. |
| ja | 他の条件はそのままで、勤務地を深圳に変え、最近確認した順に並べてください。 |
| ko | 다른 조건은 유지하고 선전으로 바꿔서 최근 확인된 순으로 보여 주세요. |
| es | Mantén los demás filtros, cambia a Shenzhen y ordena por última observación. |
| fr | Garde les autres critères, passe à Shenzhen et affiche les annonces les plus récemment observées en premier. |
| de | Behalte die anderen Filter bei, wechsle nach Shenzhen und zeige die zuletzt gesehenen Stellen zuerst. |
| ru | Сохрани остальные фильтры, смени город на Шэньчжэнь и покажи сначала вакансии, которые видели в источнике последними. |

## “一周最多三天，只能做两个月”

仅将原文明示能满足两个条件的岗位列入已核实组。“每周至少四天”明确不符；“三天优先”不能当作硬性最低要求；“实习至少三个月”与两个月冲突。没写出勤或时长时指出缺哪一项，不拿它凑足推荐数。

## "腾讯这周新开了什么岗？"

```bash
jobradar diff --period this-week --company 腾讯 --types open --limit 100
```

本周按北京时间周一零点算起，MCP 使用 `period="this_week"`。只有“过去七天”才用 `days=7`。明确日期范围使用 `start_date` 和 `end_date`，两端都包含，时间口径互斥。
说明窗口和数据截至时间。`open` 只代表首次收录，`reopen` 单列。用 `total` 说明事件总量，列出有链接的代表性岗位。若 `results` 为空，先用 `jobradar search --company 腾讯 --limit 1` 查看 `company_match` 与 `empty_reason`，区分未收录、无当前岗位和本次筛选无匹配。

## "阿里和字节的算法岗要求有什么差异？"

```bash
jobradar compare 阿里巴巴 字节跳动 --category 算法 --per-company 8
```

回答结构：
1. 样本说明：每家取了几个岗位、数据截至何时。
2. 共同要求（引用原文关键词）。
3. 差异：分点列出，每点注明"阿里 JD 原文：……" / "字节 JD 原文：……"。
4. 你的归纳（明确标注为归纳），以及样本有限的提醒。

## "某某科技在招什么？"（库里没有）

只有 `company_match.match=none` 才说明该名称未收录；匹配为 exact/alias/contains 但结果为空，只能说明当前筛选无匹配。`compare` 的 `missing_companies`、`no_matching_jobs` 与 `ambiguous_companies` 分别解释，不能仅凭 `not_found` 判断未收录。

列表里的 `returned` 是返回条数，`total` 是本次筛选总记录数；`truncated=true` 表示只返回了样本，不能把样本数当总数。

## 严格比较同一城市、届次和招聘类型

```bash
jobradar compare 腾讯 京东 --category 算法 --city 深圳 --type campus --grad-year 2027 --per-company 3
```

所有条件同时生效；严格结果为空时不能拿放宽条件的记录冒充符合要求。
