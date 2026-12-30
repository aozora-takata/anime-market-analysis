"""v2 の図（PNG）。結果の表を読んで描くだけで、数字は計算し直さない。字はヒラギノ角ゴシック（ゴシック体）、単位は [%] の形、軸は黒、強調は赤1色、図の文字に句読点は使わない。"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.figure import Figure as MplFigure  # noqa: E402
from scipy.cluster.hierarchy import dendrogram  # noqa: E402

from .. import paths  # noqa: E402
from .base import Config  # noqa: E402

RED, DARK, MID, LIGHT, INK, SUB = "#C8102E", "#404040", "#8C8C8C", "#D0D0D0", "#1A1A1A", "#595959"
AXIS = "#000000"  # 軸・目盛り・軸の文字は黒（灰色にしない）
NO_PUNCT = "、。"  # 図の文字に使わない句読点
STYLE = {
    "font.family": ["Hiragino Sans"],
    "font.size": 11, "axes.edgecolor": AXIS, "axes.labelcolor": AXIS, "xtick.color": AXIS, "ytick.color": AXIS,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 13, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left", "figure.dpi": 150, "savefig.bbox": "tight",
}


class Figure(ABC):
    """
    v2 の図の型。load（表を読む）→ draw（描く）→ save（PNG に書く）の順に動く。

    入力：config — v2 の設定、table_dir — 結果の表のフォルダ、output_dir — 図を書くフォルダ
    出力：run() で、書き出した PNG の場所を返す
    """

    name: ClassVar[str]  # 図のファイル名（拡張子なし。例 "v2_q1_share"）
    tables: ClassVar[dict[str, str]]  # 表の呼び名 → 読む表のファイル名（拡張子なし）

    def __init__(self, config: Config | None = None, table_dir: Path = paths.TABLES,
                 output_dir: Path = paths.FIGURES) -> None:
        """
        設定と、表・図の置き場所を決める。

        入力：config — v2 の設定（省略時は config/v2.yaml）、table_dir — 表のフォルダ、output_dir — 図のフォルダ
        出力：なし
        """
        cfg = config or Config()
        self.names: dict[str, str] = cfg.section("country_names")
        self.cfg = cfg.data.get("figures", {})
        self.all_cfg = cfg.data  # 分析の設定（例 q2_entry の型の数）を図の文字に使うとき
        self.table_dir = Path(table_dir)
        self.output_dir = Path(output_dir)

    def load(self) -> dict[str, pd.DataFrame]:
        """
        図に使う結果の表を読む。

        入力：なし（table_dir の <表の名前>.csv を読む）
        出力：表の呼び名（例 "share"）→ 表 の辞書
        """
        # 国の記号 "NA"（ナミビア）を欠損と読まないよう、空欄だけを欠損にする
        return {key: pd.read_csv(self.table_dir / f"{file}.csv", keep_default_na=False, na_values=[""])
                for key, file in self.tables.items()}

    def draw(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        決まった体裁（字体・色・大きさ）を当てて plot() で図を描き、図の文字に句読点が無いか確かめる。
        ファイルは読み書きしない。

        入力：tables — load() の辞書
        出力：matplotlib の図（句読点が入っていれば ValueError）
        """
        with plt.rc_context(STYLE):
            fig = self.plot(tables)
        texts = [t.get_text() for t in fig.findobj(matplotlib.text.Text)]
        used = sorted({c for t in texts for c in t if c in NO_PUNCT})
        if used:
            raise ValueError(f"図の文字に句読点 {used} が入っています。句読点を使わない書き方にする")
        return fig

    @abstractmethod
    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        表から図を描く（図ごとの中身）。ファイルは読み書きしない。

        入力：tables — load() の辞書
        出力：matplotlib の図
        """

    def save(self, fig: MplFigure) -> Path:
        """
        図を PNG に書き出して閉じる。

        入力：fig — draw() の図
        出力：書き出したファイルの場所
        """
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / f"{self.name}.png"
        with plt.rc_context(STYLE):  # 文字の形は書き出すときに決まるので、ここでも体裁を当てる
            fig.savefig(path, facecolor="white")
        plt.close(fig)
        return path

    def run(self) -> Path:
        """
        読む → 描く → 書く をまとめて行う。

        入力：なし
        出力：書き出した PNG の場所
        """
        return self.save(self.draw(self.load()))


class Q1ShareFigure(Figure):
    """
    Q1：Netflix の TV の Top10 の枠のうち、日本のアニメが占める割合（国別、95%区間つき）。

    入力：表 q1_anime_share_share（列 country, region, share, lo, hi）
    出力：reports/figures/v2_q1_share.png（割合の高い国から設定の数だけ並べる）
    """

    name = "v2_q1_share"
    tables = {"share": "q1_anime_share_share"}

    def rows(self, share: pd.DataFrame) -> pd.DataFrame:
        """
        図に並べる国を、割合の高い順に選び、パーセントに直して国名を付ける。

        入力：share — 列 country, region, share, lo, hi の表
        出力：列 label, region, share, lo, hi の表（単位は %、上から割合の高い順）。国名が設定に無ければ KeyError
        """
        top = share.sort_values("share", ascending=False).head(self.cfg["q1_share_top_n"])
        missing = set(top["country"]) - set(self.names)
        if missing:
            raise KeyError(f"country_names に国名がありません：{sorted(missing)}")
        return pd.DataFrame({"label": top["country"].map(self.names).to_numpy(), "region": top["region"].to_numpy(),
                             **{c: (top[c] * 100).to_numpy() for c in ["share", "lo", "hi"]}})

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        国ごとの割合を点、95%区間を横線で描く。日本は赤、ほかは濃い灰。

        入力：tables — {"share": 国別の割合の表}
        出力：matplotlib の図
        """
        r = self.rows(tables["share"])
        y = range(len(r))[::-1]
        fig, ax = plt.subplots(figsize=(7, 0.28 * len(r) + 1.2))
        colors = [RED if lab == self.names.get("JP") else DARK for lab in r["label"]]
        ax.hlines(list(y), r["lo"], r["hi"], color=LIGHT, lw=3)
        ax.scatter(r["share"], list(y), color=colors, s=22, zorder=3)
        for yi, (s, hi) in zip(y, r[["share", "hi"]].to_numpy(), strict=True):
            ax.text(hi + 0.6, yi, f"{s:.1f}%", va="center", fontsize=9, color=INK)
        ax.set_yticks(list(y), r["label"], fontsize=10)
        ax.set_xlim(0, r["hi"].max() * 1.15)
        ax.set_xlabel("日本アニメの割合 [%]")
        ax.set_title("TV（Top10）における日本アニメの割合")
        ax.tick_params(axis="y", length=0)
        return fig


class Q1RegionYearFigure(Figure):
    """
    Q1：地域ごとの、日本のアニメの割合の年ごとの動き。

    入力：表 q1_anime_share_region_year（列 region, year, weeks, share）
    出力：reports/figures/v2_q1_region_year.png（設定の地域を赤・濃い灰、ほかは薄い灰でまとめて描く）
    """

    name = "v2_q1_region_year"
    tables = {"region_year": "q1_anime_share_region_year"}

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        地域ごとに、年ごとの割合を折れ線で描く。データが1年分に満たない年は、週の数を軸に書く。

        入力：tables — {"region_year": 地域×年の割合の表}
        出力：matplotlib の図
        """
        d = tables["region_year"].pivot(index="year", columns="region", values="share") * 100
        highlight = self.cfg["q1_highlight_regions"]
        fig, ax = plt.subplots(figsize=(7, 4))
        for region in d.columns:
            if region in highlight:
                color, lw, z = (RED if region == highlight[0] else DARK), 2.2, 3
            else:
                color, lw, z = LIGHT, 1.2, 2
            ax.plot(d.index, d[region], color=color, lw=lw, zorder=z, marker="o", ms=3)
            if region in highlight:
                ax.text(d.index[-1] + 0.1, d[region].iloc[-1], region, va="center", fontsize=9, color=INK)
        others = [r for r in d.columns if r not in highlight]
        if others:  # 薄い灰の線は重なるので、名前はまとめて1つだけ書く
            ax.text(d.index[-1] + 0.1, d[others].iloc[-1].max(), f"その他の{len(others)}地域", va="bottom",
                    fontsize=9, color=SUB)
        weeks = tables["region_year"].groupby("year")["weeks"].max()
        ax.set_xticks(d.index, [f"{y}\n（{weeks[y]}週）" if weeks[y] < self.cfg["full_year_weeks"] else str(y)
                                for y in d.index])
        ax.set_xlim(d.index[0] - 0.2, d.index[-1] + 1.2)
        ax.set_xlabel("期間 [年]")
        ax.set_ylabel("日本アニメの割合 [%]")
        ax.set_title("地域ごとの日本アニメの割合")
        return fig


class Q2MapFigure(Figure):
    """
    Q2：国と入口を同じ平面に置いた地図（コレスポンデンス分析の1・2軸）。入口は赤、国は型ごとに形を変えた灰色。

    入力：表 q2_entry_rows（列 country, dim1, dim2, type）、q2_entry_cols（列 label, dim1, dim2）、
          q2_entry_inertia（列 dim, share）
    出力：reports/figures/v2_q2_map.png（設定の国だけ名前を書く）
    """

    name = "v2_q2_map"
    tables = {"rows": "q2_entry_rows", "cols": "q2_entry_cols", "inertia": "q2_entry_inertia"}

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        国を点（型ごとに形と濃さを変える）、入口を赤い点と名前で描く。軸に説明割合を書く。

        入力：tables — {"rows": 国の点, "cols": 入口の点, "inertia": 軸ごとの説明割合}
        出力：matplotlib の図
        """
        rows, cols = tables["rows"], tables["cols"]
        share = tables["inertia"].set_index("dim")["share"] * 100
        q2 = self.all_cfg["q2_entry"]
        fig, ax = plt.subplots(figsize=(7.5, 6.5))
        ax.axhline(0, color=LIGHT, lw=0.8, zorder=1)
        ax.axvline(0, color=LIGHT, lw=0.8, zorder=1)
        styles = [("o", DARK), ("^", MID), ("s", LIGHT), ("D", SUB)]
        for (t, g), (marker, color) in zip(rows.groupby("type", sort=False), styles, strict=False):
            ax.scatter(g["dim1"], g["dim2"], marker=marker, color=color, s=24, zorder=2,
                       label=f"{t}（{len(g)}か国）")
        for r in rows[rows["country"].isin(self.cfg["q2_label_countries"])].itertuples():
            ax.annotate(self.names[r.country], (r.dim1, r.dim2), xytext=(4, 3), textcoords="offset points",
                        fontsize=8, color=INK)
        ax.scatter(cols["dim1"], cols["dim2"], marker="D", color=RED, s=40, zorder=3)
        for c in cols.itertuples():
            ax.annotate(c.label, (c.dim1, c.dim2), xytext=(6, -4), textcoords="offset points", fontsize=12,
                        color=RED, fontweight="bold")
        ax.set_xlabel(f"第1軸（説明割合 {share['dim1']:.1f}%）")
        ax.set_ylabel(f"第2軸（説明割合 {share['dim2']:.1f}%）")
        ax.set_aspect("equal", adjustable="datalim")
        ax.set_title(f"{q2['set_labels'][q2['main_set']]}の検索における国×入口 マップ")
        ax.legend(frameon=False, fontsize=9, loc="best")
        return fig


class Q2AxesFigure(Figure):
    """
    Q2：地図の第1軸・第2軸を、どの入口が作っているか（寄与率）。地図の正の側（右・上）にある入口は赤、負の側は灰色。

    入力：表 q2_entry_contrib（列 dim, label, contrib, coord）、q2_entry_inertia（列 dim, share）
    出力：reports/figures/v2_q2_axes.png
    """

    name = "v2_q2_axes"
    tables = {"contrib": "q2_entry_contrib", "inertia": "q2_entry_inertia"}
    sides = {"dim1": ("右", "左"), "dim2": ("上", "下")}  # 軸ごとの、地図の正の側・負の側

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        軸ごとに1枚ずつ、入口の寄与率を横棒で描き、棒の先に地図のどちらの側にあるかを書く。

        入力：tables — {"contrib": 寄与率の表, "inertia": 軸ごとの説明割合}
        出力：matplotlib の図
        """
        c, share = tables["contrib"], tables["inertia"].set_index("dim")["share"] * 100
        fig, axes = plt.subplots(1, 2, figsize=(8, 3), sharex=True)
        for k, (ax, dim) in enumerate(zip(axes, ["dim1", "dim2"], strict=True)):
            g = c[c["dim"] == dim].sort_values("contrib")
            pct = g["contrib"] * 100
            ax.barh(g["label"], pct, color=[RED if v > 0 else MID for v in g["coord"]])
            pos, neg = self.sides[dim]
            for y, (v, coord) in enumerate(zip(pct, g["coord"], strict=True)):
                ax.text(v + 1.5, y, f"{v:.0f}%（{pos if coord > 0 else neg}）", va="center", fontsize=9, color=INK)
            ax.set_xlim(0, 115)
            ax.set_title(f"第{k + 1}軸（説明割合 {share[dim]:.1f}%）", fontsize=11)
            ax.set_xlabel("寄与率 [%]")
            ax.tick_params(axis="y", length=0)
        fig.suptitle("第1,2軸における入口の割合", x=0.02, y=1.06, ha="left", fontweight="bold", color=INK)
        fig.text(0.98, -0.08, "（）はマップ内の向き", ha="right", va="top", fontsize=9, color=SUB)
        return fig


class Q2DendrogramFigure(Figure):
    """
    Q2：ウォード法の樹形図。型の数で切る高さに赤い線を引く。

    入力：表 q2_entry_linkage（列 left, right, height, size）、q2_entry_rows（列 country。行の順が点の番号）
    出力：reports/figures/v2_q2_dendrogram.png
    """

    name = "v2_q2_dendrogram"
    tables = {"linkage": "q2_entry_linkage", "rows": "q2_entry_rows"}

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        樹形図を横向きに描き、設定の型の数になる高さ（その前後の結合の高さの中間）に線を引く。

        入力：tables — {"linkage": 結合の表, "rows": 国の点の表}
        出力：matplotlib の図
        """
        link = tables["linkage"][["left", "right", "height", "size"]].to_numpy(dtype=float)
        labels = [self.names[c] for c in tables["rows"]["country"]]
        k = self.all_cfg["q2_entry"]["n_clusters"]
        heights = np.sort(link[:, 2])
        cut = (heights[-k] + heights[-k + 1]) / 2 if k > 1 else heights[-1] * 1.05
        fig, ax = plt.subplots(figsize=(7, 0.17 * len(labels) + 1.0))
        dendrogram(link, labels=labels, orientation="left", ax=ax, link_color_func=lambda _: DARK,
                   leaf_font_size=8)
        ax.axvline(cut, color=RED, lw=1.2, ls="--")
        ax.text(cut, 1.0, f" ここで切ると{k}つの型", color=RED, fontsize=9, va="bottom",
                transform=ax.get_xaxis_transform())
        ax.set_xlabel("ウォード法による距離")
        ax.set_title(f"{self.all_cfg['q2_entry']['set_labels'][self.all_cfg['q2_entry']['main_set']]}の入口における国ごとの樹形図", pad=20)  # 赤い文字と重ならないよう上にあける
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        return fig


class Q3TheatricalFigure(Figure):
    """
    Q3：劇場公開の前後で、公開した国の検索が対照の国よりどれだけ上がったか（作品ごと・週ごと、95%区間つき）。

    入力：表 q3_theatrical_weekly（列 film, e, pct, pct_lo, pct_hi）、q3_theatrical_bins（列 film, n_events）
    出力：reports/figures/v2_q3_theatrical.png（作品ごとに1枚ずつ横に並べる。縦軸は作品ごとに違う）
    """

    name = "v2_q3_theatrical"
    tables = {"weekly": "q3_theatrical_weekly", "bins": "q3_theatrical_bins"}

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        作品ごとに、週ごとの効果を赤い線、区間を薄い帯で描き、公開の週に縦線を引く。

        入力：tables — {"weekly": 週ごとの効果, "bins": 区切りごとの効果（公開の数に使う）}
        出力：matplotlib の図
        """
        films = {f: name for f, name in self.all_cfg["q3_theatrical"]["films"].items()
                 if f in set(tables["weekly"]["film"])}
        n_events = tables["bins"].drop_duplicates("film").set_index("film")["n_events"]
        fig, axes = plt.subplots(1, len(films), figsize=(3.6 * len(films), 3.6))
        for ax, (film, label) in zip(np.atleast_1d(axes), films.items(), strict=True):
            w = tables["weekly"].query("film == @film").sort_values("e")
            ax.fill_between(w["e"], w["pct_lo"], w["pct_hi"], color=LIGHT, lw=0)
            ax.plot(w["e"], w["pct"], color=RED, lw=2, marker="o", ms=2.5)
            ax.axhline(0, color=AXIS, lw=0.8)
            ax.axvline(0, color=SUB, lw=0.8, ls="--")
            ax.set_title(f"{label}\n{int(n_events[film])}か国の公開", fontsize=10)
            ax.set_xlabel("公開からの週")
        np.atleast_1d(axes)[0].set_ylabel("対照国との差 [%]")
        fig.suptitle("劇場公開前後の検索の変化（点線は公開の週）", x=0.02, y=1.1, ha="left", fontweight="bold",
                     color=INK)
        return fig


class Q3PermutationFigure(Figure):
    """
    Q3：公開日を国のあいだで入れ替えたときの効果（公開〜3週）の分布と、実際の効果。

    入力：表 q3_theatrical_perm（列 window, coef）、q3_theatrical_bins（列 film, window, coef）
    出力：reports/figures/v2_q3_permutation.png
    """

    name = "v2_q3_permutation"
    tables = {"perm": "q3_theatrical_perm", "bins": "q3_theatrical_bins"}

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        入れ替えた効果を灰色のヒストグラム、実際の効果を赤い縦線で描く（どちらも % に直す）。

        入力：tables — {"perm": 並べ替えた効果, "bins": 区切りごとの効果}
        出力：matplotlib の図
        """
        window = self.cfg["q3_perm_window"]
        p, b = tables["perm"], tables["bins"]
        perm = np.expm1(p.loc[p["window"] == window, "coef"]) * 100
        obs = b[(b["film"] == "all") & (b["window"] == window)]
        obs_pct = float(obs["pct"].iloc[0])
        hits = int((perm >= obs_pct).sum())
        fig, ax = plt.subplots(figsize=(7, 3.6))
        ax.hist(perm, bins=40, color=MID)
        ax.axvline(obs_pct, color=RED, lw=2)
        ax.text(obs_pct, ax.get_ylim()[1] * 0.9, f" 実際 +{obs_pct:.0f}%", color=RED, fontsize=10)
        ax.set_xlabel("公開日を入れ替えたときの効果（公開から0〜3週）[%]")
        ax.set_ylabel("回数")
        ax.set_title(f"公開日をでたらめに入れ替えた{len(perm)}回のうち 実際を超えたのは{hits}回")
        return fig


class Q3SurvivalFigure(Figure):
    """
    Q3：Top10 に入ってから t 週を超えて残る確率（カプラン・マイヤー法）。アニメは赤、アニメでない作品は灰色。

    入力：表 q3_streaming_km（列 region, is_anime, t, surv, lo, hi）
    出力：reports/figures/v2_q3_survival.png（設定の地域を横に並べる）
    """

    name = "v2_q3_survival"
    tables = {"km": "q3_streaming_km"}

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        地域ごとに1枚ずつ、残る確率の階段の線と区間の帯を描く。

        入力：tables — {"km": 残る確率の表}
        出力：matplotlib の図
        """
        km = tables["km"]
        regions = self.cfg["q3_km_regions"]
        fig, axes = plt.subplots(1, len(regions), figsize=(3.2 * len(regions), 3.4), sharey=True)
        for ax, region in zip(np.atleast_1d(axes), regions, strict=True):
            for anime, color, label in [(False, MID, "アニメでない作品"), (True, RED, "アニメ")]:
                g = km[(km["region"] == region) & (km["is_anime"] == anime)].sort_values("t")
                ax.fill_between(g["t"], g["lo"] * 100, g["hi"] * 100, step="post", color=color, alpha=0.15, lw=0)
                ax.step(g["t"], g["surv"] * 100, where="post", color=color, lw=2, label=label)
            ax.set_title(region, fontsize=11)
            ax.set_xlabel("Top10 に入ってからの週")
        np.atleast_1d(axes)[0].set_ylabel("残る確率[%]")
        np.atleast_1d(axes)[0].legend(frameon=False, fontsize=9)
        fig.suptitle("アニメは Top10 に長く残るか", x=0.02, y=1.04, ha="left", fontweight="bold", color=INK)
        return fig


class Q3CoxFigure(Figure):
    """
    Q3：地域ごとの、アニメの「抜けやすさ」のハザード比（Cox モデル、95%区間つき）。

    入力：表 q3_streaming_cox（列 region, hr, hr_lo, hr_hi）
    出力：reports/figures/v2_q3_cox.png（1 より右はアニメの方が早く抜ける）
    """

    name = "v2_q3_cox"
    tables = {"cox": "q3_streaming_cox"}

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        地域ごとのハザード比を点と横線で、対数の目盛りで描く。全体は赤。

        入力：tables — {"cox": ハザード比の表}
        出力：matplotlib の図
        """
        c = tables["cox"].iloc[::-1].reset_index(drop=True)
        y = np.arange(len(c))
        fig, ax = plt.subplots(figsize=(7, 0.4 * len(c) + 1.4))
        ax.hlines(y, c["hr_lo"], c["hr_hi"], color=LIGHT, lw=3)
        colors = [RED if r == "全体" else DARK for r in c["region"]]
        ax.scatter(c["hr"], y, color=colors, s=26, zorder=3)
        ax.axvline(1, color=AXIS, lw=0.8)
        ax.set_xscale("log")
        ticks = [0.5, 1, 2, 4]
        ax.set_xticks(ticks, [str(t) for t in ticks])
        ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())  # 対数の目盛りの補助の数字を出さない
        ax.set_yticks(y, c["region"])
        ax.tick_params(axis="y", length=0)
        ax.set_xlabel("ハザード比（左 アニメの方が長く残る　右 アニメの方が早く抜ける）")
        ax.set_title("アニメの Top10 からの抜けやすさ（アニメでない作品＝1）")
        return fig


class Q3ReleaseSurvivalFigure(Figure):
    """
    Q3 配信の出し方：Top10 に入ってから t 週を超えて残る確率を、毎週配信のアニメ（赤）・一挙配信のアニメ（濃い灰色の破線）・
    アニメでない作品（灰色）で比べる。

    入力：表 q3_release_km（列 region, group, label, t, surv, lo, hi）
    出力：reports/figures/v2_q3_release_survival.png（設定の地域を横に並べる）
    """

    name = "v2_q3_release_survival"
    tables = {"km": "q3_release_km"}
    styles = {"other": (MID, "-"), "batch": (DARK, "--"), "weekly": (RED, "-")}  # 群ごとの色と線の種類

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        地域ごとに1枚ずつ、群ごとの残る確率の階段の線と区間の帯を描く。

        入力：tables — {"km": 残る確率の表}
        出力：matplotlib の図
        """
        km = tables["km"]
        regions = self.cfg["q3_km_regions"]
        fig, axes = plt.subplots(1, len(regions), figsize=(3.2 * len(regions), 3.4), sharey=True)
        for ax, region in zip(np.atleast_1d(axes), regions, strict=True):
            for group, (color, ls) in self.styles.items():
                g = km[(km["region"] == region) & (km["group"] == group)].sort_values("t")
                if g.empty:
                    continue
                ax.fill_between(g["t"], g["lo"] * 100, g["hi"] * 100, step="post", color=color, alpha=0.12, lw=0)
                ax.step(g["t"], g["surv"] * 100, where="post", color=color, lw=2, ls=ls, label=g["label"].iloc[0])
            ax.set_title(region, fontsize=11)
            ax.set_xlabel("Top10に入ってからの週")
        np.atleast_1d(axes)[0].set_ylabel("Top10に残る確率 [%]")
        np.atleast_1d(axes)[0].legend(frameon=False, fontsize=9)
        fig.suptitle("毎週/一挙配信におけるカプラン・マイヤー曲線", x=0.02, y=1.04, ha="left", fontweight="bold",
                     color=INK)
        return fig


class Q3ReleaseCoxFigure(Figure):
    """
    Q3 配信の出し方：地域ごとの、毎週配信・一挙配信のアニメの「抜けやすさ」のハザード比（アニメでない作品＝1、95%区間つき）。

    入力：表 q3_release_cox（列 region, term, hr, hr_lo, hr_hi）
    出力：reports/figures/v2_q3_release_cox.png（1 より右はアニメでない作品より早く抜ける）
    """

    name = "v2_q3_release_cox"
    tables = {"cox": "q3_release_cox"}
    styles = {"weekly": (RED, "o", "毎週配信のアニメ", -0.15), "batch": (DARK, "s", "一挙配信のアニメ", 0.15)}

    def plot(self, tables: dict[str, pd.DataFrame]) -> MplFigure:
        """
        地域ごとに、毎週配信と一挙配信のハザード比を上下に少しずらした点と横線で、対数の目盛りで描く。

        入力：tables — {"cox": ハザード比の表}
        出力：matplotlib の図
        """
        c = tables["cox"]
        regions = list(dict.fromkeys(c["region"]))[::-1]
        pos = {r: i for i, r in enumerate(regions)}
        fig, ax = plt.subplots(figsize=(7, 0.45 * len(regions) + 1.4))
        for term, (color, marker, label, dy) in self.styles.items():
            g = c[c["term"] == term]
            y = g["region"].map(pos) + dy
            ax.hlines(y, g["hr_lo"], g["hr_hi"], color=color, lw=1.5, alpha=0.5)
            ax.scatter(g["hr"], y, color=color, marker=marker, s=26, zorder=3, label=label)
        ax.axvline(1, color=AXIS, lw=0.8)
        ax.set_xscale("log")
        ticks = [0.5, 1, 2, 4]
        ax.set_xticks(ticks, [str(t) for t in ticks])
        ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())  # 対数の目盛りの補助の数字を出さない
        ax.set_yticks(range(len(regions)), regions)
        ax.tick_params(axis="y", length=0)
        ax.set_xlabel("ハザード比（左：長く残る　右：早く抜ける）")
        ax.set_title("配信の出し方によるTop10からの抜けやすさ（アニメでない作品＝1）")
        ax.legend(frameon=False, fontsize=9, loc="lower right")
        return fig


if __name__ == "__main__":
    for figure in (Q1ShareFigure(), Q1RegionYearFigure(), Q2MapFigure(), Q2AxesFigure(), Q2DendrogramFigure(),
                   Q3TheatricalFigure(), Q3PermutationFigure(), Q3SurvivalFigure(), Q3CoxFigure(),
                   Q3ReleaseSurvivalFigure(), Q3ReleaseCoxFigure()):
        print(f"written: {figure.run()}")  # コマンドとして実行したときの表示だけ
