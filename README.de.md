# Job Radar Skill · 4.1.0

Nenne deinem Assistenten Wunschort, Beruf und Bedingungen. Job Radar durchsucht lokal Stellen für Berufseinsteiger und Berufserfahrene, Praktika und Bewerbungszeiträume in China. Zu jedem Treffer gibt es eine Quelle.

**[Skill herunterladen · jobradar-skill.zip](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/download/v4.1.0/jobradar-skill.zip)** · [Einrichtung](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/SKILL-GUIDE.md) · [Beispieldialoge](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/examples.md)

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest"><img src="https://img.shields.io/github/v/release/lijiaqi-AI-Product-Manager/job_radar?cacheSeconds=300&color=58bfa5" alt="Latest release"></a>
  <a href="https://pypi.org/project/jobsearchradar/"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpypi.org%2Fpypi%2Fjobsearchradar%2Fjson&query=%24.info.version&label=PyPI&prefix=v&color=58bfa5&cacheSeconds=300" alt="PyPI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml"><img src="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-7bb7ff" alt="Python 3.11+"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-7bb7ff" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.md">简体中文</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.en.md">English</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ja.md">日本語</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ko.md">한국어</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.es.md">Español</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.fr.md">Français</a> · Deutsch · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ru.md">Русский</a>
</p>

## Einmal einrichten

Wähle einen Assistenten, der lokale Werkzeuge über Skills oder MCP ausführen kann. Ein einfacher Webchat oder ein Anschluss ausschließlich für Remote-URLs kann den lokalen Dienst nicht selbst starten.

> Prüfe, ob du den Skill zur Jobsuche aus https://github.com/lijiaqi-AI-Product-Manager/job_radar hier einrichten kannst. Folge der Anleitung und finde drei Praktika im Produktmanagement in Shanghai mit Quellenlinks, Bewerbungsfristen und Datenstand.

Falls eine Datei nötig ist, lade **jobradar-skill.zip** aus der [aktuellen Version](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest) herunter. Suchwerkzeuge und Daten müssen beim ersten Mal separat eingerichtet werden. Kein Lebenslauf nötig, keine automatische Bewerbung.

> Vergleiche die zweite Stelle mit der ersten, in dieser Reihenfolge. Ich kann zwei Monate lang an drei Tagen pro Woche arbeiten. Zeig mir getrennt, welche Anforderungen ich nicht erfülle und welche Angaben fehlen.

[Kompatible Programme](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/PLATFORMS.md) · [Erste Schritte](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/GETTING-STARTED.md) · [Download und Speicherplatz](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/STORAGE.md)

## Probiere diese beiden Fragen

> Ich mache 2027 meinen Bachelor. Suche Einstiegsjobs im Finanzwesen in Suzhou oder Wuxi. Schließe Angebote aus, die auch Shanghai als Arbeitsort nennen. Zeige die nächsten Fristen zuerst und trenne Anzeigen ohne Abschlussjahr.

> Zeige nur Stellen, die in den letzten zwei Tagen bei der Quelle zu sehen waren. Welche Fachrichtung verlangt die zweite Stelle? Bitte mit Originalzitat und Link.

Die Stellen-ID ermöglicht Rückfragen zu einem bestimmten Treffer. Fehlende Angaben bleiben offen. Stellen mit bekannter Frist verschwinden nach Ablauf des genannten Tages nach Pekinger Zeit aus der Standardsuche.

> Sortiere nur die eben gezeigten Stellen nach Bewerbungsfrist. Liste Stellen mit fehlenden Angaben zum Abschluss oder Arbeitsort separat auf.

[Auswahl eingrenzen und Lücken prüfen](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/candidate-workflow.md) · `within_ids` · `review_unknowns`

## Treffer vergleichen

| Deine Frage | Worauf du achten solltest |
| :--- | :--- |
| Reicht ein Bachelor? | Filtere nach der erfassten Mindestanforderung. Suche danach ohne Filter und prüfe fehlende oder widersprüchliche Angaben im Original. |
| Welche Anzeige zuerst? | Sortiere nach der nächsten Frist, unbekannte Termine zuletzt, oder nach der letzten Sichtung. Diese kann vom Veröffentlichungsdatum abweichen. |
| Drei Tage pro Woche im Homeoffice? | Lass dir die genaue Textstelle zeigen und unterscheide Pflicht, Wunsch und fehlende Angaben. |
| Wo bewerbe ich mich? | Eine Hochschulmeldung kann mehrere Stellen enthalten. Suche auf Übersichtsseiten nach dem Titel und prüfe die Ausschreibung beim Arbeitgeber. |

## So funktionieren Rückfragen

Der Assistent behält die angezeigte Reihenfolge bei und zitiert die Ausschreibungen. Frag nach fünf weiteren Ergebnissen oder füge den öffentlichen Link einer Stelle ein, um den Verlauf zu prüfen. Bei einem gemeinsamen Link helfen Titel und Arbeitsort.

Eine diese Woche erstmals erfasste Stelle kann schon länger ausgeschrieben sein. Bei gleichbleibender Stellenzahl ist entscheidend, an wie vielen Tagen die Quellen tatsächlich abgerufen wurden.

<details>
<summary><strong>Manuelle Einrichtung und lokales MCP</strong></summary>

Python 3.11+ · Windows · macOS · Linux

```bash
python -m pip install --upgrade "jobsearchradar[mcp]"
jobradar --version
jobradar doctor --quick
jobradar update
jobradar doctor
```

Die erste Aktualisierung lädt Stellen, Beschreibungen und Termine herunter. Bei einem eigenen Verzeichnis muss `JOBRADAR_HOME` im Terminal und im Client identisch sein. Wähle den Skill oder lokales MCP.

Füge diesen stdio-Dienst hinzu, bei Bedarf mit dem absoluten Programmpfad. Neun Werkzeuge bieten Suche, Details, Änderungen, neue Stellen nach Kategorie, Vergleiche, Trends, Datenstatus, Termine und Statistiken.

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
<summary><strong>Lokale Abfragen des Skills</strong></summary>

Die Standardausgabe ist JSON. Das erste Beispiel fordert eine deutsche Zusammenfassung an. Ersetze `<job_id>` durch die Kennung aus der Trefferliste, um Textstellen zu einem Thema zu prüfen.

`zh` · `en` · `ja` · `ko` · `es` · `fr` · `de` · `ru`

```bash
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --format text --lang de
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

## Daten und Abdeckung

| Datenstand | Datensätze insgesamt | Standardmäßig sichtbar | Sichtbare mit Beschreibung | Kalendereinträge | Manuell erfasst |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-27T02:12:06Z` | 384,318 | 300,212 | 97.4% | 5,593 | 2,081 |

| Aktive Quellen | Erfasste Unternehmen | Adapter | Abdeckung der Zielliste | Offiziell / Aggregatoren |
| :--- | :--- | :--- | :--- | :--- |
| 2,202 | 2,168 | 27 | 916 / 1,655 · 55.35% | 597 / 319 |

Die sichtbaren Einträge wurden am 2026-12-27 nach Pekinger Zeit gezählt. Erfasste Unternehmen haben nicht zwangsläufig offene Stellen. Die Erfassung läuft täglich, die Quellen aktualisieren sich zu unterschiedlichen Zeiten. Bei Fehlern bleiben frühere Daten erhalten. Prüfe länger nicht bestätigte Anzeigen an der Quelle.

[Aktuelle Daten](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) · [Methodik](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/COVERAGE.md) · [Bezugsquellen](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DISTRIBUTION.md) · `jobradar stats`

## Anleitungen und Mitarbeit

[Skill verwenden](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/SKILL.md) · [Persönliche Filter](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/CANDIDATE-SEARCH.md) · [Felder](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/fields.md) · [Fehlerbehebung](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md) · [Versionsprüfung](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/RELEASE.md) · [Beispieldialoge](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/examples.md)

[Dokumentation](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/README.md) · [FAQ](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/FAQ.md) · [Änderungen](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CHANGELOG.md) · [Mitmachen](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CONTRIBUTING.md) · [Entwicklung](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DEVELOPMENT.md) · [Planung](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/ROADMAP.md) · [Problem melden](https://github.com/lijiaqi-AI-Product-Manager/job_radar/issues/new/choose)

Der Code steht unter der [MIT-Lizenz](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE). Die Rechte an den Anzeigen liegen bei den jeweiligen Rechteinhabern. Bitte nenne bei fehlerhaften Links Datenstand, Original-URL und Schritte zur Reproduktion.

[Erfassungsregeln](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/COMPLIANCE.md) · [Datennutzung](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DATA-LICENSE.md)

<!-- project-growth:start -->

## Projektentwicklung

Der Star-Verlauf wird täglich aktualisiert. Aktualisierungsdaten verwenden UTC; Star-Daten folgen den GitHub-Aggregaten. Zusätzlich werden tägliche PyPI-Downloadanfragen angezeigt.

<a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/stargazers">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-light.svg" width="960" alt="job_radar · GitHub-Star-Verlauf">
</picture>
</a>

<a href="https://pypistats.org/packages/jobsearchradar">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-light.svg" width="960" alt="job_radar · Tägliche Downloadanfragen">
</picture>
</a>

Downloadanfragen umfassen wiederholte und automatisierte Zugriffe und entsprechen nicht eindeutigen oder aktiven Nutzern.

[Datenquellen und Kennzahlendefinitionen](https://github.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/blob/main/docs/growth.md)

<!-- project-growth:end -->
