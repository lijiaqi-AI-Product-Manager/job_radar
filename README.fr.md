# Job Radar Skill · 4.1.0

Indiquez à votre assistant vos villes, votre métier et vos contraintes. Job Radar consulte sur votre appareil les offres pour jeunes diplômés, les stages, les postes expérimentés et les calendriers de recrutement. Chaque piste renvoie à sa source.

**[Télécharger la compétence · jobradar-skill.zip](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/download/v4.1.0/jobradar-skill.zip)** · [Guide d’installation](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/SKILL-GUIDE.md) · [Exemples de dialogue](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/examples.md)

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

## Première connexion

Choisissez un assistant qui peut exécuter des outils locaux via une compétence ou MCP. Un simple chat en ligne ou un connecteur limité aux URL distantes ne peut pas lancer seul le service local.

> Vérifie si la compétence de recherche d’emploi de https://github.com/lijiaqi-AI-Product-Manager/job_radar fonctionne ici, suis le guide d’installation et trouve trois stages en gestion de produit à Shanghai avec liens d’origine, dates limites et date des données.

Si un fichier est demandé, téléchargez **jobradar-skill.zip** depuis la [dernière version](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest). Au premier lancement, installez aussi les outils et récupérez les données. Aucun CV à envoyer, aucune candidature automatique.

> Compare la deuxième offre à la première, dans cet ordre. Je peux travailler trois jours par semaine pendant deux mois. Distingue les incompatibilités des informations manquantes.

[Compatibilité](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/PLATFORMS.md) · [Prise en main](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/GETTING-STARTED.md) · [Téléchargement et espace disque](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/STORAGE.md)

## Essayez ces deux demandes

> J’obtiendrai ma licence en 2027. Cherche des postes en finance pour jeunes diplômés à Suzhou ou Wuxi. Écarte les annonces qui mentionnent aussi Shanghai comme lieu de travail. Trie par date limite et mets à part les annonces sans année de diplôme.

> Garde uniquement les annonces vues à la source ces deux derniers jours. Quelle spécialité exige la deuxième ? Cite le passage et donne le lien.

L’assistant retrouve la deuxième annonce grâce à son identifiant. Les détails manquants restent à vérifier. Les offres dont la date limite est connue quittent les résultats par défaut à la fin de cette journée, heure de Pékin.

> Classe uniquement les offres déjà présentées par date limite. Cherche à part celles qui ne précisent pas le diplôme ou la ville.

[Affiner la sélection et vérifier les informations manquantes](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/candidate-workflow.md) · `within_ids` · `review_unknowns`

## Comparer les offres

| Votre question | Point à vérifier |
| :--- | :--- |
| Ma licence suffit-elle ? | Filtrez selon le niveau minimal indiqué. Relancez sans filtre pour repérer les exigences absentes ou contradictoires, puis consultez le texte d’origine. |
| Par où commencer ? | Triez par échéance, dates inconnues en dernier, ou par dernière observation. Celle-ci peut différer de la publication. |
| Trois jours de télétravail par semaine ? | Demandez la citation exacte et distinguez obligation, préférence et absence de précision. |
| Où postuler ? | Une annonce universitaire peut couvrir plusieurs postes. Sur une page de campagne, recherchez l’intitulé et vérifiez l’offre chez l’employeur. |

## Poursuivre la recherche

L’assistant reprend les offres dans l’ordre affiché et cite le texte d’origine. Demandez cinq résultats de plus ou collez une offre publique pour consulter son historique. Si plusieurs postes partagent un lien, précisez le poste et la ville.

Une offre repérée cette semaine peut avoir été publiée plus tôt. Si le nombre de postes reste stable, vérifiez combien de jours les sources ont pu être consultées.

<details>
<summary><strong>Installation manuelle et MCP local</strong></summary>

Python 3.11+ · Windows · macOS · Linux

```bash
python -m pip install --upgrade "jobsearchradar[mcp]"
jobradar --version
jobradar doctor --quick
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
<summary><strong>Requêtes locales de la compétence</strong></summary>

Les résultats sont au format JSON par défaut. Le premier exemple demande une synthèse en français. Remplacez `<job_id>` par l’identifiant du poste pour consulter les extraits par thème.

`zh` · `en` · `ja` · `ko` · `es` · `fr` · `de` · `ru`

```bash
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --format text --lang fr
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

## Données et couverture

| Date des données | Total des fiches | Visibles par défaut | Fiches visibles avec description | Entrées du calendrier | Saisies manuelles |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-27T02:12:06Z` | 384,318 | 300,212 | 97.4% | 5,593 | 2,081 |

| Sources actives | Entreprises configurées | Adaptateurs | Couverture du groupe cible | Officielles / agrégateurs |
| :--- | :--- | :--- | :--- | :--- |
| 2,202 | 2,168 | 27 | 916 / 1,655 · 55.35% | 597 / 319 |

Le décompte des fiches visibles correspond au 2026-12-27, heure de Pékin. Une entreprise référencée peut ne pas recruter. La collecte est quotidienne, mais chaque source a son propre rythme. Les données antérieures sont conservées en cas d’échec. Vérifiez à la source les annonces qui n’ont pas été revues récemment.

[Dernières données](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) · [Méthode](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/COVERAGE.md) · [Distribution](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DISTRIBUTION.md) · `jobradar stats`

## Guides et contributions

[Compétence](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/SKILL.md) · [Filtres personnels](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/CANDIDATE-SEARCH.md) · [Champs](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/fields.md) · [Dépannage](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md) · [Vérifications avant publication](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/RELEASE.md) · [Exemples de dialogue](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/examples.md)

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
