# Job Radar Skill · 4.1.0

把城市、方向和硬性条件告诉助手。Job Radar 在本地查校招、实习、社招和招聘日历，帮你比较岗位要求，找到对应的招聘原文。

**[下载求职技能 · jobradar-skill.zip](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/download/v4.1.0/jobradar-skill.zip)** · [安装和使用](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/SKILL-GUIDE.md) · [对话示例](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/examples.md)

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest"><img src="https://img.shields.io/github/v/release/lijiaqi-AI-Product-Manager/job_radar?cacheSeconds=300&color=58bfa5" alt="Latest release"></a>
  <a href="https://pypi.org/project/jobsearchradar/"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpypi.org%2Fpypi%2Fjobsearchradar%2Fjson&query=%24.info.version&label=PyPI&prefix=v&color=58bfa5&cacheSeconds=300" alt="PyPI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml"><img src="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-7bb7ff" alt="Python 3.11+"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-7bb7ff" alt="MIT license"></a>
</p>

<p align="center">
  简体中文 · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.en.md">English</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ja.md">日本語</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ko.md">한국어</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.es.md">Español</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.fr.md">Français</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.de.md">Deutsch</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ru.md">Русский</a>
</p>

## 第一次用，复制这句话

在支持本地工具的助手里打开技能或 MCP 模式，例如 WorkBuddy、千问办公等平台的兼容模式。普通网页聊天或只接受远程地址的客户端无法直接运行本地工具。

> 请检查能否在这里接入 https://github.com/lijiaqi-AI-Product-Manager/job_radar 的求职技能，按指南准备好后，帮我找上海的产品实习，列三条并附原文链接、截止日和数据时间。

如果需要上传技能，请在[最新版](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest)下载 **jobradar-skill.zip**。首次还需安装查询工具并单独下载数据，之后就能直接追问。查询无需上传简历，也不会代投。

> 先看第二条，再看第一条。每周我只能去三天，最多做两个月。把有冲突的要求和没写明的条件单列。

[平台选择](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/PLATFORMS.md) · [首次使用](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/GETTING-STARTED.md) · [下载与空间](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/STORAGE.md)

## 试着接连问两句

> 我 2027 届本科毕业，想找苏州或无锡的财务校招，排除含上海的岗位。先列快截止的，没写届次的另外列。

> 只保留最近两天在来源里见过的。第二个岗位要求什么专业？把原文和链接给我。

助手按岗位编号接着查。企业没写的条件保留为“待核实”，有明确截止日的岗位过了当天就退出默认搜索，按北京时间计算。

> 只看刚才的清单，按截止日期排序。再单独查一组学历或城市没写全的。

[按原清单筛选与补查](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/candidate-workflow.md) · `within_ids` · `review_unknowns`

## 从候选到投递

| 你关心什么 | 怎么看结果 |
| :--- | :--- |
| 本科能投吗？ | 按已知最低学历初筛。去掉学历条件再查一次，找出缺失或矛盾的要求，逐条读原文。 |
| 该先看哪条？ | 可以按明确截止日从近到远排，未知日期放最后。也可按最近观测时间排，和企业发布日期分开看。 |
| 能远程、每周三天吗？ | 让助手引用具体条款，区分“必须”“优先”和“没写”。关键词命中只提供线索。 |
| 在哪里申请？ | 每条都看来源。学校公告可能包含多个职位，项目列表需要再按标题查找，申请前请核对雇主页面。 |

## 追问时，助手怎么核实

助手按你看到的顺序找回岗位，引用职责和要求中的原句。可以接着说“再看五条”，也可以贴公开招聘链接查询历史状态。共用同一招聘入口的多个职位需要再核对标题和地点。

“本周新收录”和“企业本周发布”分开统计。即使岗位数量没变，也要看这段时间有几天成功采集。

<details>
<summary><strong>手动安装与本地 MCP 配置</strong></summary>

Python 3.11+ · Windows · macOS · Linux

```bash
python -m pip install --upgrade "jobsearchradar[mcp]"
jobradar --version
jobradar doctor --quick
jobradar update
jobradar doctor
```

安装后第一次更新会下载岗位、正文和日历。自定义数据目录时，给客户端和终端设置相同的 `JOBRADAR_HOME`。使用技能或本地 MCP 任选其一。

在客户端添加此 stdio 服务，找不到命令时改用安装环境中的绝对路径。九个工具覆盖岗位搜索、详情、变化、职类新增、公司对比、趋势、数据状态、日历和统计。

```json
{
  "mcpServers": {
    "jobradar": {
      "command": "jobradar-mcp"
    }
  }
}
```

</details>

<details>
<summary><strong>查看 Skill 调用的本地查询</strong></summary>

默认返回 JSON。第一条例子请求一段中文摘要。把 `<job_id>` 换成刚才看到的岗位编号，按主题核实原文。

`zh` · `en` · `ja` · `ko` · `es` · `fr` · `de` · `ru`

```bash
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --format text --lang zh
jobradar show "<job_id>" --focus attendance --focus duration
```

**CLI · JSON**

```bash
jobradar sources --summary
jobradar search --city 上海 --type intern --sort-by recent --limit 5
jobradar search --company 复星医药 --type campus --grad-year 2027 --limit 3
jobradar search --text "PyTorch 大模型" --type campus --limit 3
jobradar search --city 上海 --category 算法 --type intern --dedupe
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务
jobradar calendar --group 阿里巴巴 --grad-year 2027
jobradar diff --company 腾讯 --period this-week --types open --limit 5
jobradar diff --days 3 --types close --type campus --by company --limit 10
jobradar diff --days 7 --by category --company 腾讯
jobradar trends 美团 --step-days 7
jobradar compare 药明康德 正大天晴 --type campus --keyword 研发 --per-company 2
```

`jobradar --help` · `jobradar show --help` · `jobradar search --help` · `jobradar update --prepare-index`

</details>

## 数据与覆盖

| 统计时间 | 全部岗位记录 | 默认可见记录 | 可见记录有正文 | 招聘日历 | 其中人工整理 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-27T02:12:06Z` | 384,318 | 300,212 | 97.4% | 5,593 | 2,081 |

| 启用来源 | 配置公司 | 采集适配器 | 固定目标池覆盖 | 官方 / 聚合 |
| :--- | :--- | :--- | :--- | :--- |
| 2,202 | 2,168 | 27 | 916 / 1,655 · 55.35% | 597 / 319 |

默认可见记录按北京时间 2026-12-27 计算。配置覆盖只表示已接入，岗位可见也不保证此刻可投。每日安排采集，各来源刷新时间可能不同。失败时保留已有记录，未再次见到的岗位需回原站确认。

[最新数据](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) · [统计口径](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/COVERAGE.md) · [下载渠道](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DISTRIBUTION.md) · `jobradar stats`

## 更多用法与贡献

[技能工作流](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/SKILL.md) · [个人条件查询](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/CANDIDATE-SEARCH.md) · [字段说明](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/fields.md) · [安装排错](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md) · [发布与兼容](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/RELEASE.md) · [对话示例](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/examples.md)

[使用文档](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/README.md) · [常见问题](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/FAQ.md) · [更新日志](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CHANGELOG.md) · [贡献指南](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CONTRIBUTING.md) · [开发规范](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DEVELOPMENT.md) · [路线图](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/ROADMAP.md) · [反馈问题](https://github.com/lijiaqi-AI-Product-Manager/job_radar/issues/new/choose)

代码按 [MIT](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE) 授权。岗位内容归原权利人所有。欢迎附上数据时间、原始链接和复现步骤，帮助纠正过期入口和缺失信息。

[采集约定](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/COMPLIANCE.md) · [数据使用](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DATA-LICENSE.md)

<!-- project-growth:start -->

## 项目增长

Star 历史每天自动更新。更新日期采用 UTC，Star 日期沿用 GitHub 聚合口径。 同时展示 PyPI 每日下载请求量。

<a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/stargazers">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-light.svg" width="960" alt="job_radar · GitHub Star 历史">
</picture>
</a>

<a href="https://pypistats.org/packages/jobsearchradar">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-light.svg" width="960" alt="job_radar · 每日下载请求趋势">
</picture>
</a>

下载请求包含重复与自动化访问，不等于独立用户或活跃用户。

[数据来源与统计口径](https://github.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/blob/main/docs/growth.md)

<!-- project-growth:end -->
