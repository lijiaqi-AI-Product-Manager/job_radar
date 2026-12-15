![Job Radar for recruitment in China](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/radar-3.png)

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest"><img src="https://img.shields.io/github/v/release/lijiaqi-AI-Product-Manager/job_radar?cacheSeconds=300&color=58bfa5" alt="Latest release"></a>
  <a href="https://pypi.org/project/jobsearchradar/"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpypi.org%2Fpypi%2Fjobsearchradar%2Fjson&query=%24.info.version&label=PyPI&prefix=v&color=58bfa5&cacheSeconds=300" alt="PyPI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml"><img src="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-7bb7ff" alt="Python 3.11+"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-7bb7ff" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.md">简体中文</a> · English · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ja.md">日本語</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ko.md">한국어</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.es.md">Español</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.fr.md">Français</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.de.md">Deutsch</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ru.md">Русский</a>
</p>

# Find work in China with one question

Tell your assistant where you want to work and what matters to you. Job Radar searches graduate roles, internships, experienced hires and recruitment calendars locally, with links back to the original listings.

## Connect once

Use an assistant that can run local tools via a skill or MCP. A plain web chat or a connector that only accepts remote URLs cannot run the local service on its own.

> Check if this assistant can run the job search skill from https://github.com/lijiaqi-AI-Product-Manager/job_radar and follow its setup guide. Find three product internships in Shanghai with source links, deadlines and the data timestamp.

If asked for a file, download **jobradar-skill.zip** from the [latest release](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest). The query tools and data require separate setup the first time. No résumé upload or automatic applications.

[Compatible clients](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/PLATFORMS.md) · [Getting started](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/GETTING-STARTED.md) · [Downloads and storage](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/STORAGE.md)

## Try a two-step search

> I’ll graduate in 2027 with a bachelor’s degree. Find graduate finance jobs in Suzhou or Wuxi. Exclude listings that also mention Shanghai as a location. Show the nearest deadlines first and separate listings with no graduation year.

> Keep only jobs seen in the last two days. What major does the second one require? Show me the wording and the link.

Your assistant can follow up by listing ID. Missing details stay unconfirmed. Jobs with a stated closing date leave default results after that day in Beijing time.

This separate example exports the first 12 groups across all graduation years and hiring channels. The demo shows finance roles in Suzhou or Wuxi, excluding listings that also name Shanghai. It applies a bachelor’s filter and sorts by deadline. Save two listings to compare them side by side. Selections clear when you close the page.

![Saving and comparing two finance roles, with illustrative playback timing](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/search-3.gif)

## Read the shortlist

| Your question | What to check |
| :--- | :--- |
| Is a bachelor’s degree enough? | Screen by the recorded minimum. Repeat without the degree filter to find missing or conflicting requirements, then read the listing. |
| Which should I open first? | Sort by the earliest stated deadline, with unknown dates last, or by last observation. Observation dates can differ from publication dates. |
| Can I work remotely three days a week? | Ask for the exact wording. Distinguish requirements, preferences and missing details. Keywords alone are only clues. |
| Where do I apply? | A university notice can cover several roles. On a project page, search for the title and verify availability with the employer. |

## Text summary or offline page

Read a summary in your assistant or open a local shortlist in a browser. Eight interface languages are available. Listings keep their original wording. Each page captures just the exported results. Search again for updates.

![Job shortlist in a local browser](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/shortlist-3.png)

<details>
<summary><strong>Manual setup and local MCP</strong></summary>

Python 3.11+ · Windows · macOS · Linux

```bash
python -m pip install --upgrade "jobsearchradar[mcp]"
jobradar update
jobradar doctor
```

The first update downloads jobs, descriptions and calendars. For a custom directory, set the same `JOBRADAR_HOME` in your terminal and client. Choose either a skill or local MCP.

Add this stdio service to your client. Use the absolute executable path if necessary. Nine tools cover search, details, changes, new jobs by category, comparisons, trends, data status, calendars and statistics.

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
<summary><strong>Terminal examples and export</strong></summary>

JSON is the default. These examples produce a text summary and a local page. Pick a new filename if it already exists. Change `--lang` to select a language. Use Chinese search values where shown or ask your assistant to translate them.

`zh` · `en` · `ja` · `ko` · `es` · `fr` · `de` · `ru`

```bash
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --format text --lang en
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --limit 12 --format html --lang en --output shortlist.html
```

**CLI · JSON · SQLite**

```bash
jobradar search --city 上海 --type intern --sort-by recent --limit 5
jobradar search --company 复星医药 --type campus --grad-year 2027 --limit 3 --table
jobradar search --text "PyTorch 大模型" --type campus --limit 3 --table
jobradar search --city 上海 --category 算法 --type intern --dedupe --table
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --table
jobradar calendar --group 阿里巴巴 --grad-year 2027 --table
jobradar diff --days 7 --types open --table
jobradar diff --days 7 --by category --company 腾讯
jobradar trends 美团 --step-days 7
```

`jobradar show <job_id>` · `jobradar --help` · `jobradar update --prepare-index`

</details>

## Data and coverage

| Snapshot | All job records | Visible by default | Visible records with descriptions | Calendar entries | Manually curated |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-14T10:07:01Z` | 376,312 | 304,909 | 97.5% | 5,617 | 2,081 |

| Enabled sources | Configured companies | Adapters | Fixed target coverage | Official / aggregator |
| :--- | :--- | :--- | :--- | :--- |
| 2,202 | 2,168 | 27 | 916 / 1,655 · 55.35% | 597 / 319 |

Visibility is calculated for 2026-12-15 in Beijing time. Configured employers may have no current openings. Collection runs daily, but individual sources refresh at different times. Earlier records survive failed checks. Verify listings missing from the latest successful check at the source.

[Latest data](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) · [Methodology](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/COVERAGE.md) · [Distribution](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DISTRIBUTION.md) · `jobradar stats`

## Guides and contributions

[Skill workflow](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/SKILL.md) · [Personal filters](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/CANDIDATE-SEARCH.md) · [Fields](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/fields.md) · [Troubleshooting](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md) · [Release checks](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/RELEASE.md) · [Demo notes](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/SHOWCASE.md)

[Documentation](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/README.md) · [FAQ](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/FAQ.md) · [Changelog](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CHANGELOG.md) · [Contribute](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CONTRIBUTING.md) · [Development](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DEVELOPMENT.md) · [Roadmap](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/ROADMAP.md) · [Report an issue](https://github.com/lijiaqi-AI-Product-Manager/job_radar/issues/new/choose)

Code is licensed under [MIT](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE). Job descriptions remain the property of their rights holders. To report an outdated link, include the data timestamp, original URL and steps to reproduce.

[Collection policy](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/COMPLIANCE.md) · [Data usage](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DATA-LICENSE.md)

<!-- project-growth:start -->

## Project growth

Star history updates daily. Refresh dates use UTC; Star dates follow GitHub's aggregates. Daily PyPI download requests are also shown.

<a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/stargazers">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-light.svg" width="960" alt="job_radar · GitHub Star history">
</picture>
</a>

<a href="https://pypistats.org/packages/jobsearchradar">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-light.svg" width="960" alt="job_radar · Daily download requests">
</picture>
</a>

Download requests include repeated and automated traffic; they are not unique or active users.

[Data sources and metric definitions](https://github.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/blob/main/docs/growth.md)

<!-- project-growth:end -->
