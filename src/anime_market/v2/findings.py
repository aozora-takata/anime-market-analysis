"""v2 の結果のまとめ（reports/findings_v2.md）を、結果の表から自動で作る。v1 の findings.md には触らない。"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .. import paths
from .base import Config

TABLES = {"share": "q1_anime_share_share", "region_year": "q1_anime_share_region_year",
          "regression": "q1_anime_share_regression",
          "q2_clusters": "q2_entry_clusters", "q2_cols": "q2_entry_cols", "q2_inertia": "q2_entry_inertia",
          "q2_k": "q2_entry_k_stability", "q2_check": "q2_entry_check", "q2_table": "q2_entry_table",
          "q3_bins": "q3_theatrical_bins", "q3_weekly": "q3_theatrical_weekly", "q3_perm": "q3_theatrical_perm",
          "q3_summary": "q3_streaming_spells_summary", "q3_cox": "q3_streaming_cox",
          "q3r_summary": "q3_release_summary", "q3r_cox": "q3_release_cox", "q3r_groups": "q3_release_groups"}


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


def signed(v: float) -> str:
    """
    符号つきの整数の文字にする。丸めて 0 になるときは「±0」にする（「-0」を出さない）。

    入力：v — 数
    出力：例 "+71"、"-4"、"±0"
    """
    return "±0" if round(v) == 0 else f"{v:+.0f}"


def p_text(p: float, eq: bool = False) -> str:
    """
    p 値を文字にする。0.001 未満は「< 0.001」。

    入力：p — p 値、eq — True なら「= 0.012」のように等号を付ける
    出力：例 "0.012"、"< 0.001"
    """
    if p < 0.001:
        return "< 0.001"
    return f"= {p:.3f}" if eq else f"{p:.3f}"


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
        self.q3_cfg = cfg.section("q3_theatrical")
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

    def q3(self, t: dict[str, pd.DataFrame]) -> str:
        """
        Q3（劇場公開・配信の効果）の節を作る。

        入力：t — {"q3_bins": 区切りごとの効果, "q3_weekly": 週ごとの効果, "q3_perm": 並べ替えた効果,
                  "q3_summary": 滞在のまとめ, "q3_cox": ハザード比}
        出力：Markdown の文字列
        """
        cfg = self.q3_cfg
        bins, weekly, perm = t["q3_bins"], t["q3_weekly"], t["q3_perm"]
        films = [f for f in cfg["films"] if f in set(bins["film"])]
        allb = bins[bins["film"] == "all"].set_index("window")
        n_events = int(allb["n_events"].iloc[0])
        first = list(cfg["windows"])[0]
        hits = int((perm.loc[perm["window"] == first, "coef"] >= allb.loc[first, "coef"]).sum())
        n_perm = int(perm["draw"].nunique())
        first_rows = bins[(bins["window"] == list(cfg["windows"])[0]) & bins["film"].isin(films)]
        films_max = first_rows.set_index("film")["pct"].idxmax()

        def ci(r) -> str:
            return f"{signed(r.pct)}%（{signed(r.pct_lo)}〜{signed(r.pct_hi)}%）"

        L = ["## Q3 劇場公開と配信は、関心をどれだけ・いつまで動かすか（#5）", "", "### 劇場公開", "",
             f"劇場版{len(films)}作品の、国ごとにずれた公開（{n_events}か国の公開。日本・韓国・中国は除く）。"
             f"公開した国の検索を、同じ週にまだ公開していない国と比べた（差の差を、国と週の効果を入れた重回帰で求めた）。"
             f"基準は公開前{cfg['pre']}週の平均。区間は国ごとのクラスター頑健標準誤差。作品ごとの値を主に見る。", "",
             "| 公開からの週 | " + " | ".join(cfg["films"][f] for f in films) + " | （参考）3作品まとめて |",
             "|---|" + "---|" * len(films) + "---|"]
        for w, (a, b) in cfg["windows"].items():
            per = [ci(next(bins[(bins["film"] == f) & (bins["window"] == w)].itertuples())) for f in films]
            r = next(allb.loc[[w]].itertuples())
            L.append(f"| {a}〜{b}週 | " + " | ".join(per) + f" | {ci(r)} |")
        L += [""]
        for f in films:
            wf = weekly[weekly["film"] == f].set_index("e")
            peak = wf["pct"].idxmax()
            L.append(f"- {cfg['films'][f]}：いちばん高いのは公開から{peak}週目（{signed(wf.loc[peak, 'pct'])}%）。"
                     f"公開の前の週は {ci(next(wf.loc[[-1]].itertuples()))}")
        L += [f"- 3作品まとめた値は、上がり方の大きい{cfg['films'][films_max]}に引っぱられるので、参考にとどめる",
              f"- 参考（主張には使わない）：公開日を国のあいだで入れ替える並べ替え検定では、{n_perm}回のうち"
              f"公開〜{cfg['windows'][first][1]}週の効果が実際以上になったのは{hits}回"
              f"（片側 p {p_text(allb.loc[first, 'p_perm'], eq=True)}）", ""]

        summ = t["q3_summary"].set_index(["region", "is_anime"])
        cox = t["q3_cox"].set_index("region")
        allc = cox.loc["全体"]
        L += ["### 配信（Netflix の Top10 に何週残るか）", "",
              "国ごとの TV の Top10 に、作品が続けて入っていた週（滞在）を数えた。入り直すたびに別の滞在とし、"
              "データの最後の週まで続いた滞在は打ち切りとして扱った。"
              "比べ方は Cox 比例ハザードモデル（国ごとの層、作品ごとのクラスター頑健標準誤差）。"
              "ハザード比が1より大きいと、アニメの方が早く抜ける。", "",
              f"- 全体：アニメの滞在 {int(allc['n_anime']):,}、アニメでない作品の滞在 "
              f"{int(allc['n_spells'] - allc['n_anime']):,}。ハザード比 {allc['hr']:.2f}"
              f"（{allc['hr_lo']:.2f}〜{allc['hr_hi']:.2f}、p {p_text(allc['p'], eq=True)}）", "",
              "| 地域 | アニメの滞在の数 | 4週を超えて残る確率（アニメ） | 同（アニメでない作品） | ハザード比（95%区間） | p 値 |",
              "|---|---|---|---|---|---|"]
        for region in summ.index.get_level_values("region").unique():
            if (region, True) not in summ.index:
                continue
            a, n = summ.loc[(region, True)], summ.loc[(region, False)]
            hr = (f"{cox.loc[region, 'hr']:.2f}（{cox.loc[region, 'hr_lo']:.2f}〜{cox.loc[region, 'hr_hi']:.2f}） | "
                  f"{p_text(cox.loc[region, 'p'])}") if region in cox.index else "—（滞在が少ない） | —"
            L.append(f"| {region} | {int(a['n_spells']):,} | {a['surv_4'] * 100:.1f}% | {n['surv_4'] * 100:.1f}% | {hr} |")
        L += ["", "- 注意：残る確率の曲線が交わる地域では、ハザード比は期間全体をならした値として読む"
              "（比例ハザードの仮定が成り立たない）"]
        return "\n".join(L)

    def q3_release(self, t: dict[str, pd.DataFrame]) -> str:
        """
        Q3 の配信の出し方（毎週配信・一挙配信）の節を作る。

        入力：t — {"q3r_summary": 地域 × 群 の残る確率, "q3r_cox": ハザード比, "q3r_groups": 群ごとの滞在の数}
        出力：Markdown の文字列
        """
        summ = t["q3r_summary"].set_index(["region", "group"])
        cox = t["q3r_cox"].set_index(["region", "term"])
        n = t["q3r_groups"].set_index("group")

        def hr(region: str, term: str) -> str:
            if (region, term) not in cox.index:
                return "—"
            r = cox.loc[(region, term)]
            return f"{r['hr']:.2f}（{r['hr_lo']:.2f}〜{r['hr_hi']:.2f}）"

        def surv(region: str, group: str) -> str:
            return f"{summ.loc[(region, group), 'surv_4'] * 100:.1f}%" if (region, group) in summ.index else "—"

        def count(region: str, group: str) -> int:
            return int(summ.loc[(region, group), "n_spells"]) if (region, group) in summ.index else 0

        a = cox.loc[("全体", "batch_vs_weekly")]
        L = ["### 配信の出し方（毎週配信・一挙配信）で、Top10 に残る長さは変わるか（#13）", "",
             "上の滞在のうちアニメの滞在を、滞在の最初の週のシーズンの出し方で分けた"
             "（`config/netflix_release_labels.csv`。日本だけ出し方が違うシーズンは日本の値を使う）。"
             f"毎週配信のアニメ {int(n.loc['weekly', 'n_titles'])}作品・一挙配信のアニメ "
             f"{int(n.loc['batch', 'n_titles'])}作品。出し方が分からないアニメの滞在 "
             f"{int(n.loc['unknown', 'n_spells']):,}（{int(n.loc['unknown', 'n_titles'])}作品）は使わない。"
             "比べ方は上と同じ Cox モデルで、アニメでない作品を1とする。", "",
             f"- 全体：一挙配信のアニメは、毎週配信のアニメの {a['hr']:.2f}倍 抜けやすい"
             f"（{a['hr_lo']:.2f}〜{a['hr_hi']:.2f}、p {p_text(a['p'], eq=True)}）", "",
             "| 地域 | 滞在の数（毎週／一挙） | 4週を超えて残る確率（毎週／一挙／アニメでない） "
             "| ハザード比 毎週 | ハザード比 一挙 | 一挙 ÷ 毎週 |",
             "|---|---|---|---|---|---|"]
        for region in summ.index.get_level_values("region").unique():
            L.append(f"| {region} | {count(region, 'weekly'):,}／{count(region, 'batch'):,} | "
                     f"{surv(region, 'weekly')}／{surv(region, 'batch')}／{surv(region, 'other')} | "
                     f"{hr(region, 'weekly')} | {hr(region, 'batch')} | {hr(region, 'batch_vs_weekly')} |")
        L += ["", "- 注意：出し方は作品ごとに配信する側が決めていて、無作為ではない。"
              "このため「出し方を変えれば残る長さが変わる」とまでは言えず、「出し方によって残る長さに違いがある」にとどめる",
              "- 3つの群のどれかの滞在が少ない地域は、ハザード比を求めない（—）"]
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
        return "\n".join(head) + "\n" + "\n\n".join([self.q1(t), self.q2(t), self.q3(t), self.q3_release(t)]) + "\n"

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
