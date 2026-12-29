"""v2 の結果のまとめ（reports/findings_v2.md）を、結果の表から自動で作る。v1 の findings.md には触らない。"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .. import paths
from .base import Config

TABLES = {"share": "q1_anime_share_share", "region_year": "q1_anime_share_region_year",
          "regression": "q1_anime_share_regression",
          "q2_clusters": "q2_entry_clusters", "q2_cols": "q2_entry_cols", "q2_inertia": "q2_entry_inertia",
          "q2_k": "q2_entry_k_stability", "q2_check": "q2_entry_check", "q2_table": "q2_entry_table"}


def pct(v: float) -> str:
    """
    割合をパーセントの文字にする。1% 未満は小数2桁、それ以上は小数1桁。

    入力：v — 0〜1 の割合
    出力：例 "31.5%"、"0.32%"
    """
    return f"{v * 100:.2f}%" if v < 0.01 else f"{v * 100:.1f}%"


def pct_ci(m: float, lo: float, hi: float) -> str:
    """
    割合と区間を「31.5%（27.0〜37.7%）」の形にする。桁数は点の推定に合わせる。

    入力：m — 点の推定、lo・hi — 区間の端（どれも 0〜1）
    出力：割合と区間の文字
    """
    digits = 2 if m < 0.01 else 1
    return f"{m * 100:.{digits}f}%（{lo * 100:.{digits}f}〜{hi * 100:.{digits}f}%）"


class FindingsV2:
    """
    v2 の確定した数字を、結果の表から Markdown にまとめる。

    入力：config — v2 の設定（国名に使う）、table_dir — 結果の表のフォルダ
    出力：run() で reports/findings_v2.md を書き、その場所を返す
    """

    def __init__(self, config: Config | None = None, table_dir: Path = paths.TABLES,
                 output: Path = paths.ROOT / "reports" / "findings_v2.md") -> None:
        """
        設定と、表・出力の場所を決める。

        入力：config — v2 の設定（省略時は config/v2.yaml）、table_dir — 表のフォルダ、output — 書き出すファイル
        出力：なし
        """
        cfg = config or Config()
        self.names: dict[str, str] = cfg.section("country_names")
        self.q1_cfg = cfg.section("q1_anime_share")
        self.q2_cfg = cfg.section("q2_entry")
        self.table_dir = Path(table_dir)
        self.output = Path(output)

    def load(self) -> dict[str, pd.DataFrame]:
        """
        まとめに使う結果の表を読む。

        入力：なし（table_dir の表を読む）
        出力：{"share", "region_year", "regression"} → 表 の辞書
        """
        # 国の記号 "NA"（ナミビア）を欠損と読まないよう、空欄だけを欠損にする
        return {key: pd.read_csv(self.table_dir / f"{file}.csv", keep_default_na=False, na_values=[""])
                for key, file in TABLES.items()}

    def q1(self, t: dict[str, pd.DataFrame]) -> str:
        """
        Q1（どの国で日本のアニメがよく見られているか）の節を作る。

        入力：t — {"share": 国別の割合, "region_year": 地域×年の割合, "regression": 回帰の結果}
        出力：Markdown の文字列
        """
        share = t["share"].sort_values("share", ascending=False)
        reg = t["regression"]
        ry = t["region_year"].pivot(index="region", columns="year", values="share")
        ry = ry.loc[ry.iloc[:, -2].sort_values(ascending=False).index]  # 最後の丸1年の大きい順
        n, disp = int(reg["n_countries"].iloc[0]), float(reg["dispersion"].iloc[0])

        L = ["## Q1 どの国で、日本のアニメはよく見られているか（#2）", "",
             f"Netflix の国別の週間 Top10（TV の10枠）で、日本のアニメが占めた枠の割合。{len(share)}か国。",
             f"区間は{self.q1_cfg['block_weeks']}週ずつのブロック・ブートストラップ（{self.q1_cfg['n_boot']}回）。", "",
             "| 国 | 割合（95%区間） | アニメの作品数 |", "|---|---|---|"]
        L += [f"| {self.names[r.country]} | {pct_ci(r.share, r.lo, r.hi)} | {int(r.n_anime_titles)} |"
              for r in share.itertuples()]
        L += ["", "地域ごとの年別の割合", "",
              "| 地域 | " + " | ".join(str(y) for y in ry.columns) + " |", "|---" * (len(ry.columns) + 1) + "|"]
        L += [f"| {region} | " + " | ".join(pct(v) for v in row) + " |" for region, row in ry.iterrows()]
        L += ["", f"国の特徴との関係（準二項のロジスティック回帰、{n}か国、日本・ロシアは除く。過分散 φ = {disp:.1f}）", "",
              "| 国の特徴 | オッズ比（95%区間） | p 値 | VIF |", "|---|---|---|---|"]
        L += [f"| {r.label} | {r.odds_ratio:.2f}（{r.or_lo:.2f}〜{r.or_hi:.2f}） | p = {r.p:.3f} | {r.vif:.1f} |"
              for r in reg.itertuples()]
        L += ["", "- 読み方：過分散が大きく、国の特徴3つでは国ごとの差の多くを説明できない。"
              "結論は「1人当たりGDP が高い国ほど、日本のアニメの割合が低い傾向がある」にとどめる"]
        return "\n".join(L)

    def q2(self, t: dict[str, pd.DataFrame]) -> str:
        """
        Q2（国によって作品の入口は違うか）の節を作る。

        入力：t — {"q2_clusters": 型, "q2_cols": 入口の点, "q2_inertia": 軸の説明割合, "q2_k": 型の数ごとの安定性,
                  "q2_check": 確認用の作品との一致, "q2_table": 国 × 入口の表}
        出力：Markdown の文字列
        """
        cfg, labels = self.q2_cfg, self.q2_cfg["entry_labels"]
        entries = list(labels)
        cl, cols, k_tab = t["q2_clusters"], t["q2_cols"].set_index("entry"), t["q2_k"]
        inertia = t["q2_inertia"].set_index("dim")["share"]
        tab = t["q2_table"][entries]
        overall = (tab.div(tab.sum(axis=1), axis=0) * 100).mean()
        chk = t["q2_check"].iloc[0]
        main = cfg["set_labels"][cfg["main_set"]]
        right = cols["dim1"].idxmax()
        left = cols[cols["dim1"] < 0].sort_values("dim1").index
        k = cfg["n_clusters"]
        k_row = k_tab.set_index("k").loc[k]

        L = ["## Q2 国によって、作品の入口は違うか（#3）", "",
             f"{main} の Google トレンドの検索の内訳（{'・'.join(labels.values())}）。15回の取得がすべてそろった"
             f"{len(tab)}か国。グッズ＝カード＋フィギュア。",
             "国 × 入口の表をコレスポンデンス分析で地図にし、国をウォード法で型に分けた。", "",
             f"- 第1軸（説明割合 {inertia['dim1'] * 100:.1f}%）：右に{labels[right]}、左に"
             f"{'・'.join(labels[e] for e in left)}。第2軸は {inertia['dim2'] * 100:.1f}%",
             f"- 型の数は{k}つ（樹形図でいちばん大きく分かれる位置）", "",
             "| 型 | 国の数 | " + " | ".join(labels.values()) + " | 安定性（ジャカード） | 国 |",
             "|---|---|" + "---|" * len(entries) + "---|---|"]
        for r in cl.itertuples():
            names = "、".join(self.names.get(c, c) for c in r.countries.split(", "))
            L.append(f"| {r.type} | {r.n_countries} | " + " | ".join(f"{getattr(r, e):.1f}%" for e in entries)
                     + f" | {r.jaccard:.2f} | {names} |")
        L.append(f"| （全体の平均） | {len(tab)} | " + " | ".join(f"{overall[e]:.1f}%" for e in entries) + " | | |")
        L += ["", "型の分け方の確かさ", "",
              f"- 15回の取得を引き直すブートストラップ（{cfg['n_boot']}回）：型が{k}つのとき、元の分け方との一致"
              f"（調整済みランド指数）の中央値 {k_row['ari_median']:.2f}（{k_row['ari_lo']:.2f}〜{k_row['ari_hi']:.2f}）",
              f"- {cfg['set_labels'][chk['set']]}で同じ手順を回すと、両方にそろった{int(chk['n_countries'])}か国で"
              f"型の一致は {chk['ari']:.2f}（1＝完全に一致）",
              "- 注意：ブートストラップが表すのは15回の取得の揺れ（整数の丸めなど）だけで、国の選び方の揺れは含まない", "",
              "| 型の数 | 一致の中央値（95%区間） |", "|---|---|"]
        L += [f"| {int(r.k)} | {r.ari_median:.2f}（{r.ari_lo:.2f}〜{r.ari_hi:.2f}） |" for r in k_tab.itertuples()]
        return "\n".join(L)

    def build(self, t: dict[str, pd.DataFrame]) -> str:
        """
        まとめ全体（見出し・注意書き・各節）を作る。

        入力：t — load() の辞書
        出力：Markdown の文字列
        """
        head = ["# v2 分析結果（確定した数字）", "",
                "> このファイルは `python -m anime_market.v2.findings` で結果の表から自動で作っています。手で書き換えないでください。",
                "> データ：Netflix Top10（国別・週間）、世界銀行 WDI、Google トレンド（地域別の比較・15回の取得）。"
                "アニメかどうかは `config/netflix_anime_labels.csv`。", ""]
        return "\n".join(head) + "\n" + self.q1(t) + "\n\n" + self.q2(t) + "\n"

    def run(self) -> Path:
        """
        表を読み、まとめを書き出す。

        入力：なし
        出力：書き出したファイルの場所
        """
        self.output.write_text(self.build(self.load()), encoding="utf-8")
        return self.output


if __name__ == "__main__":
    print(f"written: {FindingsV2().run()}")  # コマンドとして実行したときの表示だけ
