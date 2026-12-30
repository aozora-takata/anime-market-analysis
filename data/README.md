# データの置き方

`data/` の中身は GitHub に上げていません（容量・ライセンス・安全のため）。分析を再現するときは、次のファイルを置いてください。

```
data/
└── raw/
    ├── trends/cc_trends_2026-12-21.json        Google トレンドの取得結果
    ├── boxoffice/boxoffice_mojo_2026-12-21.csv  Box Office Mojo の国別の公開日と興収
    ├── wdi/WDICSV.csv                           世界銀行 WDI（一括ダウンロード）
    ├── netflix/all-weeks-countries.tsv          Netflix 国別 Top10（週ごと）［v2］
    └── mal_meta/anime_entries.csv               MyAnimeList の作品一覧［v2。作品名の照合だけに使う］
```

| ファイル | 入手方法 | 中身 |
|---|---|---|
| `trends/*.json` | Google トレンド（trends.google.com）で、`config/trends_queries.yaml` の語と条件で取得 | キー `shift|<セット>|<期間>`、`pre|<作品>|<期間>`、`ts|<作品>|<国>`。形式は `config/trends_queries.yaml` の冒頭に説明 |
| `boxoffice/*.csv` | Box Office Mojo の各作品の国別ページ（THE FIRST SLAM DUNK、ONE PIECE FILM RED、ドラゴンボール超 スーパーヒーロー）を書き写す | 列 `film, market, release, opening, gross` |
| `wdi/WDICSV.csv` | [世界銀行の一括ダウンロード](https://databank.worldbank.org/data/download/WDI_CSV.zip) を解凍 | 初回の実行時に、使う4指標だけを `wdi_small_2015_2025.csv` に抜き出す |
| `netflix/all-weeks-countries.tsv` | [Netflix Top 10](https://www.netflix.com/tudum/top10) のページで配っている国別の一覧（TSV） | 列 `country_name, country_iso2, week, category, weekly_rank, show_title, season_title, cumulative_weeks_in_top_10` |
| `mal_meta/anime_entries.csv` | Kaggle の [MyAnimeList Scraped Data](https://www.kaggle.com/datasets/hamzaashfaque1999/myanimelist-scraped-data)（作品一覧のファイル。利用者の視聴記録は使わない） | MyAnimeList の作品一覧。使う列は `id, title_name, english_name, japanese_name, synonymns, item_type, members, airing_date, studios` |

### v2：Netflix の作品に「アニメか」のラベルを付ける（Issue #1）

確定したラベルは `config/netflix_anime_labels.csv`（列 `show_title, is_anime, mal_id, strength`）にあり、GitHub に上げています。作り直すときは次の順に実行します。

1. `.venv/bin/python -m anime_market.v2.netflix_labels` で、作品名を照合した候補（`data/interim/netflix_anime_candidates.csv`）と、一致の強さごとの確認用の表（`netflix_anime_review.csv`＝強い一致、`netflix_anime_review_weak.csv`＝弱い一致）を作る。判定が入った確認用の表は上書きしない
2. 両方の確認用の表の `decision` に、作品ごとに `TRUE`（アニメ）／`FALSE` を入れる。基準は「日本のスタジオが作ったアニメ（原作の国は問わない）」
3. `.venv/bin/python -m anime_market.v2.anime_labels` で、`config/netflix_anime_labels.csv` を作る

アニメのシーズンごとの配信の出し方（#13）のラベルは `config/netflix_release_labels.csv`（列 `show_title, season_title, release`）にあり、GitHub に上げています。作り直すときは次の順に実行します。

1. `.venv/bin/python -m anime_market.v2.release_labels` で、Top10（TV）に5回以上入ったアニメのシーズンの確認用の表（`data/interim/netflix_release_review.csv`）と、題名の控え（`netflix_release_candidates.csv`）を作る。判定が入った確認用の表は上書きしない
2. 確認用の表の `decision` に、シーズンごとに `weekly`（毎週1話ずつ配信）／`batch`（一度に全話、または数話ずつまとめて配信）／`unknown`（分からない）を入れる。日本だけ出し方が違うシーズン（例：日本は毎週、日本以外は放送が終わってから全話）は、`decision` に日本以外、`decision_jp` に日本の出し方を入れる（空欄なら日本も同じ）。気づいたことは `note` に書く
3. `.venv/bin/python -m anime_market.v2.release_labels --build` で、`config/netflix_release_labels.csv`（列 `show_title, season_title, release, release_jp`）を作る（題名は `id` で控えの表に戻すので、Excel で文字化けしても大丈夫）

`make all`（または `python scripts/run_all.py`）で、`data/processed/` と `reports/` が作られます。
