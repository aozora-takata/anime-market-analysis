"""v2 の図（PNG）。結果の表を読んで描くだけで、数字は計算し直さない。字はヒラギノ角ゴシック（ゴシック体）、単位は [%] の形、軸は黒、強調は赤1色、図の文字に句読点は使わない。"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.figure import Figure as MplFigure  # noqa: E402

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
        self.table_dir = Path(table_dir)
        self.output_dir = Path(output_dir)

    def load(self) -> dict[str, pd.DataFrame]:
        """
        図に使う結果の表を読む。

        入力：なし（table_dir の <表の名前>.csv を読む）
        出力：表の呼び名（例 "share"）→ 表 の辞書
        """
        return {key: pd.read_csv(self.table_dir / f"{file}.csv") for key, file in self.tables.items()}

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
        ax.set_xlabel("TV の Top10 の枠のうち日本のアニメの割合[%]　線は95%区間")
        ax.set_title(f"日本のアニメはどの国でよく見られているか（上位{len(r)}か国）")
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
        ax.set_ylabel("日本のアニメの割合[%]")
        ax.set_title("地域ごとの日本のアニメの割合（TV の Top10）")
        return fig


if __name__ == "__main__":
    for figure in (Q1ShareFigure(), Q1RegionYearFigure()):
        print(f"written: {figure.run()}")  # コマンドとして実行したときの表示だけ
