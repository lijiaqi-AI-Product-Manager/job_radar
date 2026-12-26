# 对话里的工具调用

每组先给 MCP 的工具名和参数，再给等价的本地命令。选择已连接的一种入口即可。不要让求职者照抄命令。

## 先确认数据

记录本次数据时间。只有来源异常时先定位受影响记录，避免重复下载。

```json
{"tool":"data_status","arguments":{}}
```

```bash
jobradar sources --summary
```

## “上海的产品经理实习，本科，只看最近官网还列出的具体岗位”

先按已知最低学历筛选。保留实际展示顺序，不把学历初筛当作完整资格。

```json
{"tool":"search_jobs","arguments":{"city":"上海","recruit_type":"intern","keyword":"产品经理","degree":"本科","source_kind":"official","record_kind":"position","observed_only":true,"sort_by":"recent","limit":5}}
```

```bash
jobradar search --city 上海 --type intern --keyword 产品经理 --degree 本科 --source-kind official --record-kind position --observed-only --sort-by recent --limit 5
```

## “一周最多三天，能做两个月。先看第二个，再看第一个。”

先从上轮实际给出的清单取值。将 `<ID2>`、`<ID1>` 换成对应岗位的 ID，`<AS_OF>` 换成该轮 `data_as_of`。若上轮只展示一条，说明缺少第二条。不要调用占位符。CLI 把值作为单独参数传入。

```json
{"tool":"get_job","arguments":{"job_id":"<ID2>","also":["<ID1>"],"previous_as_of":"<AS_OF>","focus":["attendance","duration"]}}
```

```bash
jobradar show "<ID2>" --also "<ID1>" --previous-as-of "<AS_OF>" --focus attendance --focus duration
```

逐项引用。每周至少四天与三天上限冲突，每周三天优先不能推出最低三天。至少三个月与两个月冲突。没写的项标未知。涉及否定、条件、冲突或截断时继续读取完整原文。

## “其他条件不变，换成深圳”

用深圳替换上海。出勤与时长仍需逐条核对，不能只复用结构化参数。

```json
{"tool":"search_jobs","arguments":{"city":"深圳","recruit_type":"intern","keyword":"产品经理","degree":"本科","source_kind":"official","record_kind":"position","observed_only":true,"sort_by":"recent","limit":5}}
```

```bash
jobradar search --city 深圳 --type intern --keyword 产品经理 --degree 本科 --source-kind official --record-kind position --observed-only --sort-by recent --limit 5
```

## “比较腾讯和京东的算法岗要求，每家看三条”

这是新的比较请求。若实际提问仍指上轮条件，保留原条件。给出各自有效样本量、相同点、差异、关键原句和链接。

```json
{"tool":"compare_roles","arguments":{"companies":["腾讯","京东"],"category":"算法","per_company":3}}
```

```bash
jobradar compare 腾讯 京东 --category 算法 --per-company 3
```

## “腾讯有哪些招聘批次？历史的也看看。”

按批次列出来源和核实日期。日历只有样本截止日时，继续查具体岗位，不能确定整批何时结束。

```json
{"tool":"calendar","arguments":{"group":"腾讯","include_expired":true,"limit":5}}
```

```bash
jobradar calendar --group 腾讯 --include-expired --limit 5
```

## “腾讯这周首次收录了什么岗位？”

本周从北京时间周一零点算。重新开放须另查 `reopen`。零条只说明此范围找不到事件，先核对企业名称匹配情况。

```json
{"tool":"recent_changes","arguments":{"company":"腾讯","period":"this_week","types":["open"],"limit":10}}
```

```bash
jobradar diff --company 腾讯 --period this-week --types open --limit 10
```

## “全部公司过去七天哪些职类新增较多？”

这里用滚动七天。按每类的 `n` 说明，`total` 表示职类数量。

```json
{"tool":"new_jobs_by_category","arguments":{"days":7,"limit":5}}
```

```bash
jobradar diff --days 7 --by category --limit 5
```

## “腾讯的岗位规模最近怎么变化？”

报告实际可见的历史跨度和采样间隔。样本不足时只给观测值。

```json
{"tool":"company_trend","arguments":{"company":"腾讯","step_days":7}}
```

```bash
jobradar trends 腾讯 --step-days 7
```

## “有多少岗位写了工作城市？”

分清岗位字段、固定目标公司与有日历的公司。按返回的分母、范围、时间说明，别把缺少城市解释为不限工作地。

```json
{"tool":"stats","arguments":{}}
```

```bash
jobradar stats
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
