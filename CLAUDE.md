# kaikatu_scrp_app（快活CLUB 店舗比較）

快活CLUB公式サイトの店舗マスタ（`/shop/data/shop.js`）と店舗別の料金JSON（`/public/{店舗コード}.json`）を `scraper/scrape.py` で取り、`docs/data/stores.json`（取得日時は `docs/data/meta.json`）に保存し、`docs/`（素の HTML/CSS/JS、Leaflet 同梱）で比較する。
取得は GitHub Actions の手動実行のみ（定期実行なし）。料金画像しか無い店舗は Gemini Vision で数値化（`GEMINI_API_KEY` Secret、無くても動く）、座標は国土地理院API。公開は GitHub Pages（main / docs）。詳しくは README。

- 本人のリポジトリなので、ブランチを分けずに main へ直接 commit・push してよい（2026-12-23 本人の指示）。
- 秘密情報・APIキー（`GEMINI_API_KEY` など）はコミットしない。Secret は GitHub 側にだけある。
- デプロイ（Pages）や Actions・公開設定は、本人が言うまで変えない。
- `docs/data/stores.json` / `meta.json` の手直しは本人が言うまで入れない（ふだんは Actions の取得結果だけが書き換える）。

## クラウドで作業するとき（2026-12-25 に確かめた）

最初に `bash tools/cloud/setup.sh`（依存の pip インストール）、作業の前後に `python tools/cloud/check.py`（ネットワークを使わない点検：店舗マスタ・料金JSON・引き継ぎ処理の見本テスト、app.js の構文、データの要約）。

| 作業 | クラウドで | 理由・代わり |
| --- | --- | --- |
| コードを読む・直す（scrape.py、docs/ の UI、workflow）・commit・push | 行う | |
| 見本テスト・app.js の構文・データの集計（check.py） | 行う | |
| データ（JSON）の照合・集計 | 行う | |
| スクレイパーの実行（`python scraper/scrape.py`、`--limit`） | 行わない（動かない） | クラウドの通信設定で www.kaikatsu.jp に繋がらない（HTTP 403）。取得は GitHub Actions の手動実行（Actions タブ → Scrape kaikatsu store data → Run workflow、`limit` 指定可）か PC で行う |
| AI補完（`--vision-backfill`）・ジオコーディング（`--geocode-backfill`） | 行わない | 料金画像は kaikatsu.jp にあり、`GEMINI_API_KEY` もクラウドに無い。Actions の各ワークフローか PC で行う |
| OCR（Tesseract） | 行わない | スクレイプ中にしか使わない。setup.sh では入れていない |
| UI をブラウザで開いて見る | 行わない | ブラウザが無い。PC で `python -m http.server 8080 -d docs`、または公開中の Pages で見る |
| 公式サイトの店舗一覧・料金を見て照合する | 行う（Web の取得ツールやクラウドのブラウザで数ページずつ） | 大量に開かない |
| Actions のログを読む | 行う（`gh api repos/bbciod/kaikatu_scrp_app/actions/runs/<id>/logs`） | |

- 2026-12-25 時点のデータは 2026-10-03 の全件スクレイプ（496 店、公式JSON 447 店・AI画像読取 49 店）。それ以降 Actions のスクレイプは動いていない。
- README の店舗数（498 店・437 店・61 店）は 2026-07 時点の数字で、今のデータとは合わない。

## データの状態（2026-12-25 に公式サイトと照らした事実）

- 公式の店舗検索（条件なし）は 497 件。データは 496 店。足りないのは 上野中央通り店（20708、東京都台東区、NEW 表示）。店舗コードの先頭3桁ごとの件数は 207 以外すべて一致。
- 料金：旭川大町（20176）・名古屋錦（20774）は公式 `/public/{code}.json` と全席一致。Renewal 表示の店は古い：足立保木間（20316）は各料金が10円上がり鍵付完全個室が増えた、岩槻（20244）は飲み放題カフェと鍵付完全個室が増えブースが10円上がった。千里本店（20543、AI画像読取）は料金画像が差し替わり（20543_1204price.png）、データと合わない。六本木（20706）も料金画像のファイル名が変わっている。
- 公式の Renewal 表示は7店（20244, 20278, 20316, 20521, 20543, 20583, 20852）。古くなったのはスクレイプが手動実行のみで 2026-10-03 から動いていなかったため。2026-12-25 に本人の指示で全件スクレイプを実行した（結果は git log の chore: update store data を参照）。

## スクレイパーの決まり（2026-12-25 に入れた）

- 429・5xx は Retry-After（無ければ30秒から倍々）だけ待って最大3回。料金JSONの404だけを「画像の店」とみなす。取れなかった店は前回の料金を残す（`fetch_failed` は保存前に消す）。
- 全件実行で店舗数か料金のある店舗数（画像の店を含む）が前回の9割を下回ったら、データを書き換えずに exit 1。
- 料金JSONに複数エントリがあれば、期間指定の無いものを使う（`pick_base_price_entry`）。
- AI画像読取は公式JSONと同じ分け方にする：「ブース」で始まる列は booth（ダーツ等が続いても）、ブースを含まないアミューズ列だけ amuse。基本料金（最初の30分）も読む。読み取りルールを直したら Actions の vision backfill を `redo_vision` 付きで実行して読み直す。
- 2026-12 時点で、公式の数値料金JSONが空（`[]`）になり料金画像だけの店が増えた（2026-12-25 の取得で 498 店中 163 店）。
