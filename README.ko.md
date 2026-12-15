![Job Radar 중국 채용 검색](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/radar-3.png)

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

# 평소 쓰는 비서에게 중국 일자리를 물어보세요

희망 도시, 직무, 꼭 필요한 조건을 말해 주세요. Job Radar는 내 기기에서 중국 신입·인턴·경력 채용과 지원 일정을 검색하고 원문 링크를 제공합니다.

## 처음 연결하기

스킬 또는 MCP로 로컬 도구를 실행하는 비서를 선택하세요. 일반 웹 채팅이나 원격 URL만 지원하는 연결로는 로컬 도구를 바로 실행할 수 없습니다.

> https://github.com/lijiaqi-AI-Product-Manager/job_radar 의 구직 스킬을 여기서 쓸 수 있는지 확인하고 안내에 따라 설정한 뒤 상하이의 프로덕트 기획 인턴 공고 세 건을 원문 링크, 마감일, 데이터 기준 시각과 함께 보여줘.

파일을 요청하면 [최신 릴리스](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest)에서 **jobradar-skill.zip** 을 받으세요. 처음에는 검색 도구 설치와 데이터 다운로드가 별도로 필요합니다. 이력서를 올릴 필요가 없으며 자동으로 지원하지 않습니다.

[지원 환경](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/PLATFORMS.md) · [시작 안내](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/GETTING-STARTED.md) · [다운로드와 저장 공간](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/STORAGE.md)

## 이렇게 이어서 물어보세요

> 2027년 학사 졸업 예정이야. 쑤저우나 우시에서 재무 신입 채용을 찾아줘. 상하이도 근무지에 포함된 공고는 빼고 마감이 가까운 순으로 정리해 줘. 졸업 연도가 없는 공고는 따로 보여줘.

> 최근 이틀 동안 확인된 공고만 남겨줘. 두 번째 공고의 전공 요건을 원문과 링크로 보여줘.

앞서 보여 준 공고의 ID로 다시 확인합니다. 명시되지 않은 조건은 미확인으로 남기고, 마감일이 명시된 공고는 베이징 시간으로 그날이 지나면 기본 검색에서 제외합니다.

아래는 졸업 연도나 채용 유형을 제한하지 않고 처음 12개 그룹을 내보낸 별도의 예입니다. 예시는 쑤저우와 우시의 재무 공고에서 상하이를 제외하고 학사 조건을 적용해 마감일순으로 정렬한 화면입니다. 두 공고를 저장하면 나란히 비교할 수 있습니다. 페이지를 닫으면 선택이 사라집니다.

![재무 공고 두 건을 저장해 비교하는 예시로 실제 처리 속도와 다릅니다](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/search-3.gif)

## 후보 비교하기

| 궁금한 점 | 확인 방법 |
| :--- | :--- |
| 학사도 지원할 수 있나요? | 최소 학력으로 검색한 뒤 학력 조건을 빼고 다시 검색해 보세요. 누락되거나 상충하는 조건은 원문에서 확인하세요. |
| 무엇부터 볼까요? | 마감일순에서는 날짜가 없는 공고가 마지막에 나옵니다. 최근 확인순으로도 볼 수 있습니다. 확인일과 게시일은 다를 수 있습니다. |
| 주 3일 재택이 될까요? | 원문 인용을 요청해 필수, 우대, 미기재를 구분하세요. 단어만으로 판단하기는 어렵습니다. |
| 어디에서 지원하나요? | 학교 공지 한 건에 여러 직무가 포함될 수 있습니다. 목록에서는 직무명으로 찾아 회사의 채용 페이지를 확인하세요. |

## 텍스트 요약과 오프라인 웹페이지

요약을 읽거나 내 브라우저에서 목록을 여세요. 화면 언어는 8개이며 공고 원문은 유지됩니다. 내보낸 뒤 바뀐 정보는 다시 검색해 확인하세요.

![로컬 브라우저의 공고 목록](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/shortlist-3.png)

<details>
<summary><strong>직접 설치 및 로컬 MCP 설정</strong></summary>

Python 3.11+ · Windows · macOS · Linux

```bash
python -m pip install --upgrade "jobsearchradar[mcp]"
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
<summary><strong>명령 예시와 내보내기</strong></summary>

기본 형식은 JSON입니다. 아래는 텍스트와 웹페이지 예시입니다. 파일이 이미 있으면 다른 이름을 사용하세요. `--lang` 으로 화면 언어를 고릅니다. 필요하면 검색어를 중국어로 바꿔 달라고 요청하세요.

`zh` · `en` · `ja` · `ko` · `es` · `fr` · `de` · `ru`

```bash
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --format text --lang ko
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --limit 12 --format html --lang ko --output shortlist.html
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

## 데이터와 범위

| 기준 시각 | 전체 공고 기록 | 기본 표시 | 본문 보유율 | 일정 | 직접 정리한 일정 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-14T10:07:01Z` | 376,312 | 304,909 | 97.5% | 5,617 | 2,081 |

| 활성 출처 | 등록 회사 | 어댑터 | 대상 기업 중 등록 비율 | 공식 / 취합 |
| :--- | :--- | :--- | :--- | :--- |
| 2,202 | 2,168 | 27 | 916 / 1,655 · 55.35% | 597 / 319 |

기본 표시 건수는 베이징 시간으로 2026-12-15 기준입니다. 등록된 회사가 모두 채용 중인 것은 아닙니다. 매일 수집하지만 출처마다 갱신 시각이 다릅니다. 수집 실패 시 기존 기록을 보존하므로 다시 확인되지 않은 공고는 원문을 확인하세요.

[최신 데이터](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) · [집계 방식](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/COVERAGE.md) · [배포 경로](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DISTRIBUTION.md) · `jobradar stats`

## 안내 및 기여

[스킬 사용법](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/SKILL.md) · [개인 조건](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/CANDIDATE-SEARCH.md) · [필드](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/fields.md) · [문제 해결](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md) · [출시 점검](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/RELEASE.md) · [데모 설명](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/SHOWCASE.md)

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
