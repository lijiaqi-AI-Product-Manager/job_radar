![Job Radar で中国の求人を検索](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/radar-3.png)

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest"><img src="https://img.shields.io/github/v/release/lijiaqi-AI-Product-Manager/job_radar?cacheSeconds=300&color=58bfa5" alt="Latest release"></a>
  <a href="https://pypi.org/project/jobsearchradar/"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpypi.org%2Fpypi%2Fjobsearchradar%2Fjson&query=%24.info.version&label=PyPI&prefix=v&color=58bfa5&cacheSeconds=300" alt="PyPI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml"><img src="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-7bb7ff" alt="Python 3.11+"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-7bb7ff" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.md">简体中文</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.en.md">English</a> · 日本語 · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ko.md">한국어</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.es.md">Español</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.fr.md">Français</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.de.md">Deutsch</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ru.md">Русский</a>
</p>

# 中国の求人を、いつものアシスタントに聞いてみよう

希望の勤務地や職種、譲れない条件を伝えるだけ。Job Radar は中国の新卒採用、インターン、中途採用、応募日程を手元のデータから検索し、募集要項の原文に案内します。

## 初回の設定

スキルまたは MCP 経由でローカルツールを実行できるアシスタントを使います。通常のウェブチャットやリモート URL 専用の接続では、手元のツールを直接実行できません。

> https://github.com/lijiaqi-AI-Product-Manager/job_radar の求人検索スキルをここで使えるか確認し、手順に沿って設定したら、上海のプロダクト企画のインターンを3件、原文リンク、応募締切、データの確認日時と一緒に教えてください。

ファイルが必要なら[最新版](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest)から **jobradar-skill.zip** を入手してください。初回は検索ツールの導入とデータの取得も必要です。履歴書の送信は不要で、自動応募も行いません。

[対応環境](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/PLATFORMS.md) · [導入ガイド](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/GETTING-STARTED.md) · [ダウンロードと容量](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/STORAGE.md)

## 続けて聞いてみる

> 2027年に大学を卒業予定です。蘇州か無錫で新卒の経理職を探しています。勤務地に上海を含む求人は除いて、締切の近い順に。卒業年の記載がない求人は別にしてください。

> 直近2日間に掲載を確認できたものに絞ってください。2件目の専攻条件を原文とリンク付きで教えてください。

前の回答の求人IDを使って確認できます。記載のない条件は未確認として扱います。締切日が明記された求人は、北京時間でその日の終了後、通常の検索結果から外れます。

以下は卒業年と採用区分を絞らず、先頭12グループを書き出した別の例です。デモでは蘇州・無錫の経理職から上海を含む求人を除外し、学部卒の条件で絞って締切順に表示します。2件を保存すると横に並べて比較できます。ページを閉じると選択は解除されます。

![経理職の求人を2件選んで比較するデモ。再生時間は実際の処理時間とは異なります](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/search-3.gif)

## 候補を比較する

| 気になる点 | 確認のしかた |
| :--- | :--- |
| 学部卒でも応募できる？ | 最低学歴で絞り込んだ後、条件を外して再検索します。学歴の記載漏れや矛盾は原文で確認しましょう。 |
| どれから見る？ | 締切の近い順では日付不明の求人が最後に並びます。最終確認順も選べます。確認日と企業の公開日は異なります。 |
| 週3日、在宅で働ける？ | 該当する原文を引用してもらい、必須条件、歓迎条件、記載なしを区別します。 |
| どこから応募する？ | 大学の告知には複数の職種が含まれることがあります。一覧ページでは職種名を探し、企業の募集要項を確認します。 |

## テキストとオフラインページ

要約を読んだり、候補を手元のブラウザで開いたりできます。表示は8言語に対応し、求人の原文はそのまま残ります。保存後の変更は再検索して確認してください。

![ブラウザで開いた求人一覧](https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/job_radar/main/docs/assets/readme/shortlist-3.png)

<details>
<summary><strong>手動インストールとローカル MCP</strong></summary>

Python 3.11+ · Windows · macOS · Linux

```bash
python -m pip install --upgrade "jobsearchradar[mcp]"
jobradar update
jobradar doctor
```

初回更新で求人、募集要項、日程を取得します。保存先を変更する場合は端末とクライアントで同じ `JOBRADAR_HOME` を指定します。スキルかローカル MCP のどちらかを選びます。

以下の stdio サービスを登録します。必要に応じて実行ファイルの絶対パスを指定してください。検索、詳細、変更、職種別の新着、企業比較、推移、データ状態、日程、統計の9つのツールがあります。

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
<summary><strong>コマンド例と保存</strong></summary>

標準出力形式は JSON です。テキストとウェブページの例を示します。ファイルがすでにある場合は別名を指定します。表示言語は `--lang` で選び、検索語は必要に応じて中国語に訳します。

`zh` · `en` · `ja` · `ko` · `es` · `fr` · `de` · `ru`

```bash
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --format text --lang ja
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --limit 12 --format html --lang ja --output shortlist.html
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

## データと対象範囲

| 集計時点 | 求人記録の総数 | 通常表示の件数 | 本文ありの割合 | 日程の件数 | うち手動登録 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-14T10:07:01Z` | 376,312 | 304,909 | 97.5% | 5,617 | 2,081 |

| 有効な情報源 | 登録企業 | アダプター | 対象企業リストの網羅率 | 公式 / 集約 |
| :--- | :--- | :--- | :--- | :--- |
| 2,202 | 2,168 | 27 | 916 / 1,655 · 55.35% | 597 / 319 |

通常表示の件数は北京時間の 2026-12-15 時点です。登録企業が現在募集中とは限りません。収集は毎日ですが、更新時刻は情報源ごとに異なります。取得に失敗しても履歴は残ります。再確認できなかった求人は掲載元で確認してください。

[最新データ](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) · [集計方法](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/COVERAGE.md) · [配布状況](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DISTRIBUTION.md) · `jobradar stats`

## ガイドと参加方法

[スキルの使い方](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/SKILL.md) · [条件設定](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/CANDIDATE-SEARCH.md) · [項目一覧](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/fields.md) · [トラブル対応](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md) · [リリース確認](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/RELEASE.md) · [デモの説明](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/SHOWCASE.md)

[ドキュメント](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/README.md) · [よくある質問](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/FAQ.md) · [変更履歴](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CHANGELOG.md) · [貢献方法](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CONTRIBUTING.md) · [開発](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DEVELOPMENT.md) · [ロードマップ](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/ROADMAP.md) · [問題を報告](https://github.com/lijiaqi-AI-Product-Manager/job_radar/issues/new/choose)

コードのライセンスは [MIT](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE) です。求人情報の権利は各権利者に帰属します。リンク切れの報告にはデータの日時、掲載元 URL、再現手順を添えてください。

[収集方針](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/COMPLIANCE.md) · [データ利用](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DATA-LICENSE.md)

<!-- project-growth:start -->

## プロジェクトの推移

Star 履歴は毎日自動更新されます。更新日は UTC、Star の日付は GitHub の集計基準です。 PyPI の日別ダウンロードリクエスト数も表示します。

<a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/stargazers">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-light.svg" width="960" alt="job_radar · GitHub Star 履歴">
</picture>
</a>

<a href="https://pypistats.org/packages/jobsearchradar">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-light.svg" width="960" alt="job_radar · 日別ダウンロードリクエスト数">
</picture>
</a>

リクエストには重複や自動アクセスが含まれ、ユニークユーザー数やアクティブユーザー数ではありません。

[データソースと指標の定義](https://github.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/blob/main/docs/growth.md)

<!-- project-growth:end -->
