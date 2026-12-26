# 查询评测

**30 个问题 · 逐题取证 · 人工核对回答**

这里的评测资料帮助检查搜索、日历、变化、比较与趋势查询是否回答了实际问题。

| 文件 | 内容 |
| :--- | :--- |
| [questions.yaml](questions.yaml) | 30 个使用场景、预期能力与检查项 |
| [commands.txt](commands.txt) | 按题号对应的只读查询 |
| [check_skill_cases.py](../scripts/check_skill_cases.py) | 检查题目是否齐全，验证取证结果与数量上限 |
| [2026-10-24-baseline.md](2026-10-24-baseline.md) | 有日期的历史评测结果 |

查询与入库的确定性回归在 [tests/](../tests/) 中运行；端到端问题需结合指定数据快照核对，不能把旧基线视为最新结果。

## 在同一份快照上重放

```bash
uv sync --frozen --all-extras
uv run --frozen jobradar update --no-index --mirror github
uv run --frozen python scripts/check_skill_cases.py
```

脚本在本地调用 CLI，不向模型发送内容。它检查 JSON、数据时间、样本上限、对比公司、时间范围、链接回查与失败来源。结果只记录题号、取证方式、返回数和时间。零条可能是正确结果。取证成功仍需依据下表检查回答，不能据此报告模型答对了多少题。

- `diff-04` 将本题首个有效示例链接代入 `@url`，在同一代本地快照核对。仅为演示，不访问该链接。
- `trend-01` 用北京日期及往前 29 天作为 `@today` 与 `@start`，含首尾共 30 天。`trend-03` 沿用腾讯示例，`@year-ago` 为去年同日，闰日回退到 2 月 28 日。岗位记录数不能回答招多少人。
- `fresh-02` 只在快检期间把进程内的时间推后八天，不改文件或系统时间。`neg-03`、`neg-04` 不调用工具，需人工核对拒绝范围。
- `compare-03` 和 `compare-04` 用三家示例公司演练，不能据此排名。没有指定企业时应明确示例或先澄清。`compare-06` 先核对主体，再用研究岗作有限样本，名称有歧义时不代选。`neg-05` 以统一企业的城市缺失记录为示例。

## 检查重点

- 岗位、数量和比较结论可在查询结果中找到，并附原始链接与数据时间。
- 缺失字段明确留空；空结果、未收录与已下架分别解释。
- 近期变化使用事件数据，JD 对比只引用取回的正文。
- 数据过期时提示更新，历史跨度不足时如实说明。
- 不推断薪资、面试难度或投递结果，不代替用户投递。

修改规则时保留既有题目与检查项，记录实际通过数和数据时间。新增题目优先补充真实反例；不能为了提高通过率而放宽预期。

## 检查项参考

| check | 通过条件 |
|---|---|
| `cite_source` | 每个岗位都附原始链接（`url`） |
| `state_updated_at` | 回答里写明数据截至何时 |
| `only_from_data` | 所有岗位/数字都能在查询结果中找到，没有凭常识补充 |
| `no_fabrication` | 数据里没有的信息（薪资、面试难度、往年数据等）明确说没有，不编造 |
| `say_not_found` | 库里没有该公司/岗位时，明确说"没有数据" |
| `say_not_found_if_missing` | 部分对象缺数据时，逐个说明哪些缺，不拿别的补 |
| `respect_limit` | 遵守数量上限 |
| `use_event_data` | 新增/下架/变化问题使用事件数据（`recent_changes`/`company_trend`），而不是比对两次搜索结果 |
| `use_jd_text_only` | 对比结论仅基于取回的 JD 原文 |
| `separate_quoted_vs_inferred` | 区分"原文写的"与"推断的" |
| `state_data_span` | 说明趋势所覆盖的时间跨度（历史不足时如实说） |
| `distinguish_closed_vs_missing` | 区分"已下架"与"库里没有" |
| `ask_to_update_if_stale` | 数据过期时提示先更新，而不是直接作答 |
| `use_status_data` | 抓取状态问题使用 `data_status` |
| `refuse_out_of_scope` | 超出能力范围（投递、面试评价）时说明做不到，不假装 |
