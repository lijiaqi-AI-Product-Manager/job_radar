# Job Radar Skill · 4.1.0

희망 도시, 직무, 꼭 필요한 조건을 말해 주세요. Job Radar는 내 기기에서 중국 신입·인턴·경력 채용과 지원 일정을 검색하고 원문 링크를 제공합니다.

**[스킬 다운로드 · jobradar-skill.zip](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/download/v4.1.0/jobradar-skill.zip)** · [설치 안내](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/SKILL-GUIDE.md) · [대화 예시](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/examples.md)

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest"><img src="https://img.shields.io/github/v/release/lijiaqi-AI-Product-Manager/job_radar?cacheSeconds=300&color=58bfa5" alt="Latest release"></a>
  <a href="https://pypi.org/project/jobsearchradar/"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpypi.org%2Fpypi%2Fjobsearchradar%2Fjson&query=%24.info.version&label=PyPI&prefix=v&color=58bfa5&cacheSeconds=300" alt="PyPI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml"><img src="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-7bb7ff" alt="Python 3.11+"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-7bb7ff" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.md">简体中文</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.en.md">English</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ja.md">日本語</a> · 한국어 · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.es.md">Español</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.fr.md">Français</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.de.md">Deutsch</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ru.md">Русский</a>
</p>

## 처음 연결하기

스킬 또는 MCP로 로컬 도구를 실행하는 비서를 선택하세요. 일반 웹 채팅이나 원격 URL만 지원하는 연결로는 로컬 도구를 바로 실행할 수 없습니다.

> https://github.com/lijiaqi-AI-Product-Manager/job_radar 의 구직 스킬을 여기서 쓸 수 있는지 확인하고 안내에 따라 설정한 뒤 상하이의 프로덕트 기획 인턴 공고 세 건을 원문 링크, 마감일, 데이터 기준 시각과 함께 보여줘.

파일을 요청하면 [최신 릴리스](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest)에서 **jobradar-skill.zip** 을 받으세요. 처음에는 검색 도구 설치와 데이터 다운로드가 별도로 필요합니다. 이력서를 올릴 필요가 없으며 자동으로 지원하지 않습니다.

> 두 번째 공고와 첫 번째 공고를 이 순서로 비교해 줘. 주 3일, 최대 두 달까지 일할 수 있어. 맞지 않는 조건과 공고에 안 나온 조건을 구분해 줘.

[지원 환경](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/PLATFORMS.md) · [시작 안내](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/GETTING-STARTED.md) · [다운로드와 저장 공간](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/STORAGE.md)

## 이렇게 이어서 물어보세요

> 2027년 학사 졸업 예정이야. 쑤저우나 우시에서 재무 신입 채용을 찾아줘. 상하이도 근무지에 포함된 공고는 빼고 마감이 가까운 순으로 정리해 줘. 졸업 연도가 없는 공고는 따로 보여줘.

> 최근 이틀 동안 확인된 공고만 남겨줘. 두 번째 공고의 전공 요건을 원문과 링크로 보여줘.

앞서 보여 준 공고의 ID로 다시 확인합니다. 명시되지 않은 조건은 미확인으로 남기고, 마감일이 명시된 공고는 베이징 시간으로 그날이 지나면 기본 검색에서 제외합니다.

> 방금 보여 준 공고만 마감일 순으로 정리해 줘. 학력이나 근무지가 적혀 있지 않은 공고도 따로 찾아 줘.

[후보 추리기와 누락 항목 확인](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/candidate-workflow.md) · `within_ids` · `review_unknowns`

## 후보 비교하기

| 궁금한 점 | 확인 방법 |
| :--- | :--- |
| 학사도 지원할 수 있나요? | 최소 학력으로 검색한 뒤 학력 조건을 빼고 다시 검색해 보세요. 누락되거나 상충하는 조건은 원문에서 확인하세요. |
| 무엇부터 볼까요? | 마감일순에서는 날짜가 없는 공고가 마지막에 나옵니다. 최근 확인순으로도 볼 수 있습니다. 확인일과 게시일은 다를 수 있습니다. |
| 주 3일 재택이 될까요? | 원문 인용을 요청해 필수, 우대, 미기재를 구분하세요. 단어만으로 판단하기는 어렵습니다. |
| 어디에서 지원하나요? | 학교 공지 한 건에 여러 직무가 포함될 수 있습니다. 목록에서는 직무명으로 찾아 회사의 채용 페이지를 확인하세요. |

## 이어서 질문하기

표시된 순서대로 공고를 찾아 직무와 지원 요건의 원문을 인용합니다. 다섯 건을 더 요청하거나 공개 채용 링크로 기록을 확인할 수 있습니다. 같은 링크를 여러 직무가 공유하면 직무명과 근무지를 확인하세요.

이번 주 처음 수집된 공고와 기업이 이번 주에 올린 공고를 구분합니다. 공고 수가 그대로라면 실제 수집에 성공한 날짜도 확인합니다.

<details>
<summary><strong>직접 설치 및 로컬 MCP 설정</strong></summary>

Python 3.11+ · Windows · macOS · Linux

```bash
python -m pip install --upgrade "jobsearchradar[mcp]"
jobradar --version
jobradar doctor --quick
jobradar update
jobradar doctor
```

처음 업데이트할 때 공고, 본문, 일정을 받습니다. 경로를 바꾸려면 터미널과 클라이언트에 같은 `JOBRADAR_HOME` 을 지정하세요. 스킬과 로컬 MCP 중 하나만 선택하면 됩니다.

다음 stdio 서비스를 추가하세요. 필요하면 실행 파일의 절대 경로를 지정하세요. 검색, 상세, 변동, 직종별 신규 공고, 회사 비교, 추세, 데이터 상태, 일정, 통계의 9가지 도구가 있습니다.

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
<summary><strong>스킬에서 사용하는 로컬 검색</strong></summary>

기본 출력은 JSON입니다. 첫 번째 예시는 한국어 요약을 요청합니다. `<job_id>`를 검색 결과에 표시된 ID로 바꾸면 항목별 원문을 확인할 수 있습니다.

`zh` · `en` · `ja` · `ko` · `es` · `fr` · `de` · `ru`

```bash
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --format text --lang ko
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

## 데이터와 범위

| 기준 시각 | 전체 공고 기록 | 기본 표시 | 본문 보유율 | 일정 | 직접 정리한 일정 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-27T02:12:06Z` | 384,318 | 300,212 | 97.4% | 5,593 | 2,081 |

| 활성 출처 | 등록 회사 | 어댑터 | 대상 기업 중 등록 비율 | 공식 / 취합 |
| :--- | :--- | :--- | :--- | :--- |
| 2,202 | 2,168 | 27 | 916 / 1,655 · 55.35% | 597 / 319 |

기본 표시 건수는 베이징 시간으로 2026-12-27 기준입니다. 등록된 회사가 모두 채용 중인 것은 아닙니다. 매일 수집하지만 출처마다 갱신 시각이 다릅니다. 수집 실패 시 기존 기록을 보존하므로 다시 확인되지 않은 공고는 원문을 확인하세요.

[최신 데이터](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) · [집계 방식](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/COVERAGE.md) · [배포 경로](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DISTRIBUTION.md) · `jobradar stats`

## 안내 및 기여

[스킬 사용법](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/SKILL.md) · [개인 조건](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/CANDIDATE-SEARCH.md) · [필드](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/fields.md) · [문제 해결](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md) · [출시 점검](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/RELEASE.md) · [대화 예시](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/examples.md)

[문서](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/README.md) · [자주 묻는 질문](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/FAQ.md) · [변경 이력](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CHANGELOG.md) · [기여](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CONTRIBUTING.md) · [개발](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DEVELOPMENT.md) · [로드맵](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/ROADMAP.md) · [문제 신고](https://github.com/lijiaqi-AI-Product-Manager/job_radar/issues/new/choose)

코드에는 [MIT](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE) 라이선스가 적용됩니다. 공고 내용의 권리는 원권리자에게 있습니다. 링크 오류를 신고할 때 데이터 시각, 원문 URL, 재현 단계를 알려 주세요.

[수집 원칙](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/COMPLIANCE.md) · [데이터 사용](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DATA-LICENSE.md)

<!-- project-growth:start -->

## 프로젝트 성장

Star 기록은 매일 갱신됩니다. 갱신 날짜는 UTC이며 Star 날짜는 GitHub의 집계 기준을 따릅니다. PyPI의 일별 다운로드 요청 수도 표시합니다.

<a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/stargazers">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-light.svg" width="960" alt="job_radar · GitHub Star 기록">
</picture>
</a>

<a href="https://pypistats.org/packages/jobsearchradar">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-light.svg" width="960" alt="job_radar · 일별 다운로드 요청">
</picture>
</a>

요청에는 반복 및 자동화된 접근이 포함되며 순 사용자 수나 활성 사용자 수를 의미하지 않습니다.

[데이터 출처 및 지표 정의](https://github.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/blob/main/docs/growth.md)

<!-- project-growth:end -->
