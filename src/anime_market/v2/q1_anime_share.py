"""
#2 Q1 どの国で、日本のアニメはよく見られているか（Netflix 国別 Top10）。

一言で：「TV の Top10 の10枠のうち、アニメが何枠あったか」
使い方：.venv/bin/python -m anime_market.v2.q1_anime_share
出力：reports/tables/q1_anime_share_<結果の名前>.csv
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .. import paths
from .base import Analysis, Config
from .loaders import AnimeLabelsLoader, NetflixTop10Loader, WdiLoader
from .stats import BlockBootstrap, QuasiBinomialLogit


class Q1AnimeShare(Analysis):
    """
    国ごとに、Netflix の TV の Top10 の枠のうちアニメが占める割合を、区間つきで求める。

    入力：config — 設定（節 q1_anime_share）、output_dir — 結果の表を書くフォルダ
    出力：run() で、国別の割合（share）・地域と年ごとの割合（region_year）・国の特徴との回帰（regression）を書き出す
    """

    name = "q1_anime_share"

    def __init__(self, config: Config | None = None, output_dir: Path = paths.TABLES) -> None:
        """
        設定を読む。

        入力：config — v2 の設定（省略時は config/v2.yaml）、output_dir — 出力先
        出力：なし
        """
        super().__init__(output_dir=output_dir)
        self.cfg = (config or Config()).section("q1_anime_share")
        self.region_of = {c: r for r, cs in self.cfg["regions"].items() for c in cs}

    def load(self) -> dict[str, pd.DataFrame]:
        """
        Netflix Top10・アニメのラベル表・WDI を読む。

        入力：なし
        出力：{"top10": Top10 の表, "labels": ラベル表, "wdi": WDI の表}
        """
        return {"top10": NetflixTop10Loader().load(), "labels": AnimeLabelsLoader().load(), "wdi": WdiLoader().load()}

    def weekly(self, top10: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
        """
        設定した区分（TV）の枠だけを使い、国と週ごとに、全部の枠の数とアニメの枠の数を数える。
        ラベル表に無い作品はアニメでないとみなす。

        入力：top10 — Top10 の表、labels — 列 show_title, is_anime の表
        出力：列 country, week, slots, anime_slots の表（国・週の順）
        """
        tv = top10[top10["category"] == self.cfg["category"]]
        tv = tv.merge(labels[["show_title", "is_anime"]], on="show_title", how="left")
        tv["is_anime"] = tv["is_anime"].fillna(False).astype(bool)
        w = tv.groupby(["country", "week"]).agg(slots=("show_title", "size"), anime_slots=("is_anime", "sum"))
        return w.reset_index().sort_values(["country", "week"]).reset_index(drop=True)

    def country_share(self, top10: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
        """
        国ごとのアニメの枠の割合と、ブロック・ブートストラップの区間、Top10 に入ったアニメの作品の数を求める。

        入力：top10 — Top10 の表、labels — ラベル表
        出力：列 country, region, weeks, slots, anime_slots, share, lo, hi, n_anime_titles の表（割合の大きい順）
        """
        w = self.weekly(top10, labels)
        boot = BlockBootstrap(self.cfg["block_weeks"], self.cfg["n_boot"], self.cfg["ci"], self.rng())
        tv = top10[top10["category"] == self.cfg["category"]]
        anime_titles = set(labels.loc[labels["is_anime"], "show_title"])
        n_titles = tv[tv["show_title"].isin(anime_titles)].groupby("country")["show_title"].nunique()
        rows = []
        for c, g in w.groupby("country", sort=True):
            share, lo, hi = boot.ratio_interval(g["anime_slots"].to_numpy(), g["slots"].to_numpy())
            rows.append({"country": c, "region": self.region_of.get(c, ""), "weeks": len(g),
                         "slots": int(g["slots"].sum()), "anime_slots": int(g["anime_slots"].sum()),
                         "share": share, "lo": lo, "hi": hi, "n_anime_titles": int(n_titles.get(c, 0))})
        return pd.DataFrame(rows).sort_values("share", ascending=False).reset_index(drop=True)

    def region_year(self, top10: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
        """
        地域と年ごとに、アニメの枠の割合を求める（地域の中の国の枠を合わせて数える）。

        入力：top10 — Top10 の表、labels — ラベル表
        出力：列 region, year, weeks, slots, anime_slots, share の表
        """
        w = self.weekly(top10, labels)
        w["region"] = w["country"].map(self.region_of)
        w["year"] = w["week"].dt.year
        out = w.groupby(["region", "year"]).agg(weeks=("week", "nunique"), slots=("slots", "sum"),
                                                anime_slots=("anime_slots", "sum")).reset_index()
        out["share"] = out["anime_slots"] / out["slots"]
        return out

    def predictors(self, wdi: pd.DataFrame) -> pd.DataFrame:
        """
        WDI から、設定した説明変数を作る（例 GDP は log2、ネット利用率は 10 で割る）。

        入力：wdi — WDI の表（列 country と、設定の column に書いた列）
        出力：index が country、列が説明変数の名前の表（欠けのある国は除く）
        """
        x = pd.DataFrame(index=wdi["country"])
        for name, spec in self.cfg["regression_predictors"].items():
            v = wdi.set_index("country")[spec["column"]].astype(float)
            if spec["transform"] == "log2":
                v = np.log2(v)
            elif spec["transform"] != "none":
                raise ValueError(f"変換 {spec['transform']} は使えません（log2 か none）")
            x[name] = v / spec["scale"]
        return x.dropna()

    def regression(self, share: pd.DataFrame, wdi: pd.DataFrame) -> pd.DataFrame:
        """
        国ごとのアニメの枠の割合を、国の特徴（WDI）に準二項のロジスティック回帰する。
        設定で外す国（日本・ロシア）と、WDI の無い国は使わない。

        入力：share — country_share() の表、wdi — WDI の表
        出力：列 term, label, coef, se, odds_ratio, or_lo, or_hi, p, vif, n_countries, dispersion の表
        """
        x = self.predictors(wdi)
        d = share[~share["country"].isin(self.cfg["regression_exclude"])].set_index("country").join(x, how="inner")
        model = QuasiBinomialLogit(self.cfg["ci"])
        out = model.fit(d["anime_slots"], d["slots"], d[list(x.columns)])
        labels = {k: v["label"] for k, v in self.cfg["regression_predictors"].items()}
        return out.assign(label=out["term"].map(labels), n_countries=model.n_obs, dispersion=model.dispersion)[
            ["term", "label", "coef", "se", "odds_ratio", "or_lo", "or_hi", "p", "vif", "n_countries", "dispersion"]]

    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        国別の割合、地域・年ごとの割合、国の特徴との回帰を求める。

        入力：data — {"top10": Top10 の表, "labels": ラベル表, "wdi": WDI の表}
        出力：{"share": country_share() の表, "region_year": region_year() の表, "regression": regression() の表}
        """
        share = self.country_share(data["top10"], data["labels"])
        return {"share": share, "region_year": self.region_year(data["top10"], data["labels"]),
                "regression": self.regression(share, data["wdi"])}


if __name__ == "__main__":
    for path in Q1AnimeShare().run().values():
        print(f"written: {path}")  # コマンドとして実行したときの表示だけ
