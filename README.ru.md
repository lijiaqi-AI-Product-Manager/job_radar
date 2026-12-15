![Job Radar для поиска работы в Китае](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/radar-3.png)

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest"><img src="https://img.shields.io/github/v/release/lijiaqi-AI-Product-Manager/job_radar?cacheSeconds=300&color=58bfa5" alt="Latest release"></a>
  <a href="https://pypi.org/project/jobsearchradar/"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpypi.org%2Fpypi%2Fjobsearchradar%2Fjson&query=%24.info.version&label=PyPI&prefix=v&color=58bfa5&cacheSeconds=300" alt="PyPI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml"><img src="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-7bb7ff" alt="Python 3.11+"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-7bb7ff" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.md">简体中文</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.en.md">English</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ja.md">日本語</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ko.md">한국어</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.es.md">Español</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.fr.md">Français</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.de.md">Deutsch</a> · Русский
</p>

# Поиск работы в Китае начинается с одного вопроса

Сообщите помощнику желаемый город, профессию и важные условия. Job Radar ищет на вашем устройстве вакансии для выпускников и опытных специалистов, стажировки и сроки подачи заявок. У каждой записи есть ссылка на источник.

## Первое подключение

Выберите помощника, который запускает локальные инструменты через навык или MCP. Обычный веб-чат или подключение только по удалённому URL не смогут самостоятельно запустить локальный сервис.

> Проверь, можно ли подключить здесь навык поиска работы из https://github.com/lijiaqi-AI-Product-Manager/job_radar и настрой его по инструкции. Найди три стажировки в управлении продуктом в Шанхае, укажи ссылки на источники, сроки и дату обновления данных.

Если нужен файл, скачайте **jobradar-skill.zip** из [последнего выпуска](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest). При первом запуске отдельно установите инструменты и загрузите данные. Резюме не требуется, автоматической отправки заявок нет.

[Совместимость](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/PLATFORMS.md) · [Начало работы](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/GETTING-STARTED.md) · [Загрузка и место на диске](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/STORAGE.md)

## Попробуйте два запроса подряд

> В 2027 году я получу диплом бакалавра. Найди вакансии в сфере финансов для выпускников в Сучжоу или Уси. Исключи объявления, где среди мест работы указан Шанхай. Сначала покажи ближайшие сроки, а вакансии без года выпуска вынеси отдельно.

> Оставь только объявления, которые были видны в источнике за последние два дня. Какую специальность требует второй работодатель? Приведи цитату и ссылку.

Помощник находит нужное объявление по идентификатору. Если сведений нет, вопрос остаётся открытым. После окончания указанного дня по пекинскому времени вакансии с известным сроком исчезают из обычной выдачи.

В этом отдельном примере сохранены первые 12 групп без ограничений по году выпуска и типу найма. В примере показаны вакансии в сфере финансов в Сучжоу или Уси без Шанхая с фильтром по степени бакалавра и сортировкой по сроку подачи. Сохраните две вакансии, чтобы сравнить их рядом. При закрытии страницы выбор сбрасывается.

![Выбор и сравнение двух вакансий в сфере финансов без измерения скорости](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/search-3.gif)

## Как сравнить вакансии

| Ваш вопрос | Что проверить |
| :--- | :--- |
| Достаточно ли диплома бакалавра? | Примените фильтр по образованию. Повторите поиск без него, чтобы проверить пропуски и расхождения с оригиналом. |
| С чего начать? | Сортируйте по ближайшему сроку подачи, оставив неизвестные даты в конце, или по последнему наблюдению. Оно может отличаться от даты публикации. |
| Можно работать удалённо три дня в неделю? | Попросите точную цитату. Различайте требования, пожелания и условия, о которых ничего не сказано. |
| Куда подавать заявку? | Университет может опубликовать несколько вакансий в одном объявлении. На странице со списком найдите название и проверьте условия у работодателя. |

## Текстовая сводка или страница для просмотра без сети

Прочитайте сводку или откройте подборку в браузере. Интерфейс доступен на восьми языках, текст объявлений сохраняется в оригинале. Страница содержит только сохранённые результаты. Для обновления повторите поиск.

![Подборка вакансий в локальном браузере](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/shortlist-3.png)

<details>
<summary><strong>Ручная установка и локальный MCP</strong></summary>

Python 3.11+ · Windows · macOS · Linux

```bash
python -m pip install --upgrade "jobsearchradar[mcp]"
jobradar update
jobradar doctor
```

При первом обновлении загружаются вакансии, описания и календари. Если меняете папку, укажите одинаковый `JOBRADAR_HOME` в терминале и клиенте. Выберите навык или локальный MCP.

Добавьте службу stdio, при необходимости указав полный путь к программе. Девять инструментов охватывают поиск, детали, изменения, новые вакансии по категориям, сравнения, тенденции, состояние данных, календари и статистику.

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
<summary><strong>Команды и экспорт</strong></summary>

По умолчанию выводится JSON. Примеры создают текстовую сводку и локальную страницу. Если файл уже есть, укажите другое имя. Язык задаётся через `--lang`. При необходимости попросите помощника перевести параметры поиска на китайский.

`zh` · `en` · `ja` · `ko` · `es` · `fr` · `de` · `ru`

```bash
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --format text --lang ru
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --limit 12 --format html --lang ru --output shortlist.html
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

## Данные и охват

| Дата данных | Всего записей | Видны по умолчанию | С описанием среди видимых | Записи календаря | Добавлены вручную |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-14T10:07:01Z` | 376,312 | 304,909 | 97.5% | 5,617 | 2,081 |

| Активные источники | Компании | Адаптеры | Охват целевого списка | Официальные / агрегаторы |
| :--- | :--- | :--- | :--- | :--- |
| 2,202 | 2,168 | 27 | 916 / 1,655 · 55.35% | 597 / 319 |

Число видимых записей рассчитано на 2026-12-15 по пекинскому времени. У компании в списке может не быть открытых вакансий. Сбор идёт ежедневно, время обновления источников различается. При сбоях история сохраняется. Проверьте объявления без свежего подтверждения у работодателя.

[Свежие данные](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) · [Методика](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/COVERAGE.md) · [Каналы загрузки](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DISTRIBUTION.md) · `jobradar stats`

## Руководства и участие

[Навык](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/SKILL.md) · [Фильтры](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/CANDIDATE-SEARCH.md) · [Поля](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/fields.md) · [Устранение неполадок](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md) · [Проверка выпуска](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/RELEASE.md) · [Обзор](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/SHOWCASE.md)

[Документация](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/README.md) · [Вопросы](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/FAQ.md) · [История изменений](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CHANGELOG.md) · [Участие](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CONTRIBUTING.md) · [Разработка](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DEVELOPMENT.md) · [Планы](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/ROADMAP.md) · [Сообщить об ошибке](https://github.com/lijiaqi-AI-Product-Manager/job_radar/issues/new/choose)

Код распространяется по лицензии [MIT](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE). Права на объявления принадлежат правообладателям. При сообщении о неработающей ссылке укажите дату данных, исходный URL и шаги для воспроизведения.

[Правила сбора](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/COMPLIANCE.md) · [Использование данных](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DATA-LICENSE.md)

<!-- project-growth:start -->

## Динамика проекта

История Stars обновляется ежедневно. Даты обновления указаны в UTC, а даты Stars следуют агрегатам GitHub. Также показаны ежедневные запросы на скачивание из PyPI.

<a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/stargazers">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-light.svg" width="960" alt="job_radar · История GitHub Stars">
</picture>
</a>

<a href="https://pypistats.org/packages/jobsearchradar">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-light.svg" width="960" alt="job_radar · Ежедневные запросы на скачивание">
</picture>
</a>

Запросы включают повторные и автоматические обращения и не равны числу уникальных или активных пользователей.

[Источники данных и определения показателей](https://github.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/blob/main/docs/growth.md)

<!-- project-growth:end -->
