![Job Radar pour la recherche d’emploi en Chine](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/radar-3.png)

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest"><img src="https://img.shields.io/github/v/release/lijiaqi-AI-Product-Manager/job_radar?cacheSeconds=300&color=58bfa5" alt="Latest release"></a>
  <a href="https://pypi.org/project/jobsearchradar/"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpypi.org%2Fpypi%2Fjobsearchradar%2Fjson&query=%24.info.version&label=PyPI&prefix=v&color=58bfa5&cacheSeconds=300" alt="PyPI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml"><img src="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-7bb7ff" alt="Python 3.11+"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-7bb7ff" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.md">简体中文</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.en.md">English</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ja.md">日本語</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ko.md">한국어</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.es.md">Español</a> · Français · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.de.md">Deutsch</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ru.md">Русский</a>
</p>

# Chercher un emploi en Chine en une question

Indiquez à votre assistant vos villes, votre métier et vos contraintes. Job Radar consulte sur votre appareil les offres pour jeunes diplômés, les stages, les postes expérimentés et les calendriers de recrutement. Chaque piste renvoie à sa source.

## Première connexion

Choisissez un assistant qui peut exécuter des outils locaux via une compétence ou MCP. Un simple chat en ligne ou un connecteur limité aux URL distantes ne peut pas lancer seul le service local.

> Vérifie si la compétence de recherche d’emploi de https://github.com/lijiaqi-AI-Product-Manager/job_radar fonctionne ici, suis le guide d’installation et trouve trois stages en gestion de produit à Shanghai avec liens d’origine, dates limites et date des données.

Si un fichier est demandé, téléchargez **jobradar-skill.zip** depuis la [dernière version](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest). Au premier lancement, installez aussi les outils et récupérez les données. Aucun CV à envoyer, aucune candidature automatique.

[Compatibilité](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/PLATFORMS.md) · [Prise en main](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/GETTING-STARTED.md) · [Téléchargement et espace disque](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/STORAGE.md)

## Essayez ces deux demandes

> J’obtiendrai ma licence en 2027. Cherche des postes en finance pour jeunes diplômés à Suzhou ou Wuxi. Écarte les annonces qui mentionnent aussi Shanghai comme lieu de travail. Trie par date limite et mets à part les annonces sans année de diplôme.

> Garde uniquement les annonces vues à la source ces deux derniers jours. Quelle spécialité exige la deuxième ? Cite le passage et donne le lien.

L’assistant retrouve la deuxième annonce grâce à son identifiant. Les détails manquants restent à vérifier. Les offres dont la date limite est connue quittent les résultats par défaut à la fin de cette journée, heure de Pékin.

Cet autre exemple exporte les 12 premiers groupes sans filtrer par année de diplôme ni par type de recrutement. La démo présente des postes en finance à Suzhou ou Wuxi, sans Shanghai, filtrés pour un niveau licence et triés par échéance. Sélectionnez deux fiches pour les comparer côte à côte. La sélection disparaît à la fermeture de la page.

![Sélection et comparaison de deux postes en finance, sans mesure de vitesse](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/search-3.gif)

## Comparer les offres

| Votre question | Point à vérifier |
| :--- | :--- |
| Ma licence suffit-elle ? | Filtrez selon le niveau minimal indiqué. Relancez sans filtre pour repérer les exigences absentes ou contradictoires, puis consultez le texte d’origine. |
| Par où commencer ? | Triez par échéance, dates inconnues en dernier, ou par dernière observation. Celle-ci peut différer de la publication. |
| Trois jours de télétravail par semaine ? | Demandez la citation exacte et distinguez obligation, préférence et absence de précision. |
| Où postuler ? | Une annonce universitaire peut couvrir plusieurs postes. Sur une page de campagne, recherchez l’intitulé et vérifiez l’offre chez l’employeur. |

## Résumé texte ou page hors ligne

Lisez le résumé ou ouvrez la sélection dans votre navigateur. L’interface propose huit langues et conserve le texte original des annonces. La page ne contient que les résultats exportés. Relancez la recherche pour voir les changements.

![Sélection d’offres dans le navigateur local](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/shortlist-3.png)

<details>
<summary><strong>Installation manuelle et MCP local</strong></summary>

Python 3.11+ · Windows · macOS · Linux

```bash
python -m pip install --upgrade "jobsearchradar[mcp]"
jobradar update
jobradar doctor
```

La première mise à jour télécharge les offres, les descriptions et les calendriers. Pour un autre répertoire, attribuez la même valeur à `JOBRADAR_HOME` dans le terminal et le client. Choisissez la compétence ou MCP local.

Ajoutez ce service stdio en indiquant au besoin le chemin absolu de l’exécutable. Neuf outils couvrent la recherche, le détail, les changements, les nouveautés par métier, les comparaisons, les tendances, l’état des données, les calendriers et les statistiques.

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
<summary><strong>Exemples de commandes et export</strong></summary>

Le format par défaut est JSON. Ces exemples produisent un résumé texte et une page locale. Choisissez un autre nom si le fichier existe. Sélectionnez la langue avec `--lang`. Votre assistant peut traduire les critères en chinois.

`zh` · `en` · `ja` · `ko` · `es` · `fr` · `de` · `ru`

```bash
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --format text --lang fr
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --limit 12 --format html --lang fr --output shortlist.html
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

## Données et couverture

| Date des données | Total des fiches | Visibles par défaut | Fiches visibles avec description | Entrées du calendrier | Saisies manuelles |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-14T10:07:01Z` | 376,312 | 304,909 | 97.5% | 5,617 | 2,081 |

| Sources actives | Entreprises configurées | Adaptateurs | Couverture du groupe cible | Officielles / agrégateurs |
| :--- | :--- | :--- | :--- | :--- |
| 2,202 | 2,168 | 27 | 916 / 1,655 · 55.35% | 597 / 319 |

Le décompte des fiches visibles correspond au 2026-12-15, heure de Pékin. Une entreprise référencée peut ne pas recruter. La collecte est quotidienne, mais chaque source a son propre rythme. Les données antérieures sont conservées en cas d’échec. Vérifiez à la source les annonces qui n’ont pas été revues récemment.

[Dernières données](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) · [Méthode](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/COVERAGE.md) · [Distribution](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DISTRIBUTION.md) · `jobradar stats`

## Guides et contributions

[Compétence](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/SKILL.md) · [Filtres personnels](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/CANDIDATE-SEARCH.md) · [Champs](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/fields.md) · [Dépannage](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md) · [Vérifications avant publication](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/RELEASE.md) · [Démo](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/SHOWCASE.md)

[Documentation](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/README.md) · [FAQ](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/FAQ.md) · [Historique](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CHANGELOG.md) · [Contribuer](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CONTRIBUTING.md) · [Développement](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DEVELOPMENT.md) · [Feuille de route](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/ROADMAP.md) · [Signaler un problème](https://github.com/lijiaqi-AI-Product-Manager/job_radar/issues/new/choose)

Code sous licence [MIT](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE). Les annonces restent la propriété de leurs ayants droit. Pour signaler un lien périmé, précisez la date des données, l’URL d’origine et les étapes à reproduire.

[Politique de collecte](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/COMPLIANCE.md) · [Utilisation des données](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DATA-LICENSE.md)

<!-- project-growth:start -->

## Évolution du projet

L’historique des Stars est actualisé chaque jour. Les dates de mise à jour sont en UTC ; celles des Stars suivent les agrégats GitHub. Les demandes quotidiennes de téléchargement sur PyPI sont également affichées.

<a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/stargazers">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-light.svg" width="960" alt="job_radar · Historique des Stars GitHub">
</picture>
</a>

<a href="https://pypistats.org/packages/jobsearchradar">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-light.svg" width="960" alt="job_radar · Demandes quotidiennes de téléchargement">
</picture>
</a>

Les demandes incluent les accès répétés et automatisés ; elles ne correspondent pas à des utilisateurs uniques ou actifs.

[Sources des données et définition des indicateurs](https://github.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/blob/main/docs/growth.md)

<!-- project-growth:end -->
