# データの置き方

`data/` の中身は GitHub に上げていません（容量・ライセンス・安全のため）。分析を再現するときは、次のファイルを置いてください。

```
data/
└── raw/
    ├── trends/cc_trends_2026-12-21.json        Google トレンドの取得結果
    ├── boxoffice/boxoffice_mojo_2026-12-21.csv  Box Office Mojo の国別の公開日と興収
    └── wdi/WDICSV.csv                           世界銀行 WDI（一括ダウンロード）
```

| ファイル | 入手方法 | 中身 |
|---|---|---|
| `trends/*.json` | Google トレンド（trends.google.com）で、`config/trends_queries.yaml` の語と条件で取得 | キー `shift|<セット>|<期間>`、`pre|<作品>|<期間>`、`ts|<作品>|<国>`。形式は `config/trends_queries.yaml` の冒頭に説明 |
| `boxoffice/*.csv` | Box Office Mojo の各作品の国別ページ（THE FIRST SLAM DUNK、ONE PIECE FILM RED、ドラゴンボール超 スーパーヒーロー）を書き写す | 列 `film, market, release, opening, gross` |
| `wdi/WDICSV.csv` | [世界銀行の一括ダウンロード](https://databank.worldbank.org/data/download/WDI_CSV.zip) を解凍 | 初回の実行時に、使う4指標だけを `wdi_small_2015_2025.csv` に抜き出す |

`make all`（または `python scripts/run_all.py`）で、`data/processed/` と `reports/` が作られます。
