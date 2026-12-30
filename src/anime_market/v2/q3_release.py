"""Q3 配信の出し方（毎週配信・一挙配信）で、アニメが Top10 に残る長さは変わるか（#13）。

Q3 の配信（q3_streaming）と同じ滞在を使い、アニメの滞在を、そのシーズンの出し方で「毎週配信のアニメ」
「一挙配信のアニメ」に分ける。アニメでない作品を基準にして、残る確率の曲線（カプラン・マイヤー法）と
ハザード比（Cox 比例ハザードモデル、国ごとの層）を求める。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.duration.hazard_regression import PHReg

from .. import paths
from .base import Config
from .loaders import AnimeLabelsLoader, NetflixTop10Loader
from .q3_streaming import Q3Streaming

OTHER, WEEKLY, BATCH, UNKNOWN = "other", "weekly", "batch", "unknown"  # 群の名前（UNKNOWN は比べない）
CONTRAST = "batch_vs_weekly"  # 一挙配信のアニメ ÷ 毎週配信のアニメ の行の名前


class Q3Release(Q3Streaming):
    """
    Top10 の滞在の長さを、毎週配信のアニメ・一挙配信のアニメ・アニメでない作品で、地域ごとに比べる。

    入力：config — v2 の設定（節 q3_streaming・q3_release と、地域の分け方に q1_anime_share.regions）、
          output_dir — 表のフォルダ
    出力：run() で q3_release_<表の名前>.csv を書く（表は compute() を参照）
    """

    name = "q3_release"

    def __init__(self, config: Config | None = None, output_dir: Path = paths.TABLES) -> None:
        """
        設定を読む。

        入力：config — v2 の設定（省略時は config/v2.yaml）、output_dir — 結果の表のフォルダ
        出力：なし
        """
        cfg = config or Config()
        super().__init__(config=cfg, output_dir=output_dir)
        self.labels: dict[str, str] = cfg.section("q3_release")["groups"]

    def load(self) -> dict[str, pd.DataFrame]:
        """
        Netflix Top10、アニメのラベル表、配信の出し方のラベル表を読む。

        入力：なし
        出力：{"top10": Top10 の表, "labels": アニメのラベル表, "release": 配信の出し方のラベル表}
        """
        release = pd.read_csv(paths.RELEASE_LABELS_CSV, keep_default_na=False, na_values=[""])
        return {"top10": NetflixTop10Loader().load(), "labels": AnimeLabelsLoader().load(), "release": release}

    def spells(self, top10: pd.DataFrame, labels: pd.DataFrame,  # type: ignore[override]
               release: pd.DataFrame) -> pd.DataFrame:
        """
        Q3 の配信と同じ滞在を作り、それぞれに群（other・weekly・batch・unknown）を付ける。
        アニメの滞在は、滞在の最初の週のシーズンの出し方で分ける（日本は release_jp、日本以外は release）。
        出し方のラベルが無いシーズンと、unknown のシーズンは unknown とする。

        入力：top10 — Top10 の表（列 country, week, category, show_title, season_title）、
              labels — 列 show_title, is_anime の表、release — 列 show_title, season_title, release, release_jp の表
        出力：列 country, region, show_title, season_title, is_anime, group, start, weeks, event の表
        """
        s = super().spells(top10, labels)
        d = top10[top10["category"] == self.cfg["category"]]
        first = (d.sort_values("season_title").drop_duplicates(["country", "week", "show_title"])
                 [["country", "week", "show_title", "season_title"]].rename(columns={"week": "start"}))
        s = s.merge(first, on=["country", "start", "show_title"], how="left")
        r = release.drop_duplicates(["show_title", "season_title"])
        s = s.merge(r[["show_title", "season_title", "release", "release_jp"]],
                    on=["show_title", "season_title"], how="left")
        fmt = s["release"].where(s["country"] != "JP", s["release_jp"]).fillna(UNKNOWN)
        s["group"] = np.where(s["is_anime"], fmt, OTHER)
        cols = ["country", "region", "show_title", "season_title", "is_anime", "group", "start", "weeks", "event"]
        return s[cols]

    def summary(self, spells: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        """
        地域 × 群 ごとに、残る確率の曲線と、滞在の数・中央値（残る確率が 0.5 以下になる最初の週）をまとめる。
        unknown の滞在は使わない。

        入力：spells — spells() の表
        出力：(列 region, group, label, n_spells, n_titles, median_weeks, surv_4 の表〈surv_4 は4週を超えて残る確率〉,
               列 region, group, label, t, n_risk, surv, lo, hi の表)
        """
        summ, curves = [], []
        for r, g in self.groups(spells[spells["group"].isin(list(self.labels))]):
            for group in self.labels:
                h = g[g["group"] == group]
                if h.empty:
                    continue
                km = self.km_curve(h["weeks"], h["event"])
                below = km.loc[km["surv"] <= 0.5, "t"]
                summ.append((r, group, self.labels[group], len(h), h["show_title"].nunique(),
                             below.min() if not below.empty else np.nan, km.set_index("t")["surv"].get(4, np.nan)))
                curves.append(km.assign(region=r, group=group, label=self.labels[group]))
        summ = pd.DataFrame(summ, columns=["region", "group", "label", "n_spells", "n_titles", "median_weeks",
                                           "surv_4"])
        km = pd.concat(curves, ignore_index=True)[["region", "group", "label", "t", "n_risk", "surv", "lo", "hi"]]
        return summ, km

    def cox(self, spells: pd.DataFrame) -> pd.DataFrame:
        """
        Cox 比例ハザードモデルで、毎週配信・一挙配信のアニメの「抜けやすさ」がアニメでない作品の何倍か
        （ハザード比）と、一挙配信が毎週配信の何倍かを求める。国ごとの層、作品ごとのクラスター頑健標準誤差。
        3つの群のどれかの滞在が cox_min_spells 未満の地域は求めない。unknown の滞在は使わない。

        入力：spells — spells() の表（列 country, show_title, group, weeks, event）
        出力：列 region, term, hr, hr_lo, hr_hi, p, n_spells, n_weekly, n_batch, n_titles の表
              （term は weekly・batch〈基準はアニメでない作品〉と batch_vs_weekly。hr > 1 ＝ 抜けやすい）
        """
        z = stats.norm.ppf(0.5 + self.cfg["ci"] / 2)
        rows = []
        for r, g in self.groups(spells[spells["group"].isin([OTHER, WEEKLY, BATCH])]):
            n = g["group"].value_counts()
            if min(n.get(k, 0) for k in (OTHER, WEEKLY, BATCH)) < self.cfg["cox_min_spells"]:
                continue
            x = np.column_stack([(g["group"] == WEEKLY).to_numpy(float), (g["group"] == BATCH).to_numpy(float)])
            res = PHReg(g["weeks"].to_numpy(float), x, status=g["event"].to_numpy(),
                        strata=g["country"].to_numpy(), ties="efron").fit(groups=pd.factorize(g["show_title"])[0])
            b, v = np.asarray(res.params), np.asarray(res.cov_params())
            terms = [(WEEKLY, b[0], v[0, 0]), (BATCH, b[1], v[1, 1]),
                     (CONTRAST, b[1] - b[0], v[0, 0] + v[1, 1] - 2 * v[0, 1])]
            for term, est, var in terms:
                se = np.sqrt(var)
                rows.append((r, term, np.exp(est), np.exp(est - z * se), np.exp(est + z * se),
                             2 * stats.norm.sf(abs(est / se)), len(g), int(n.get(WEEKLY, 0)), int(n.get(BATCH, 0)),
                             g["show_title"].nunique()))
        return pd.DataFrame(rows, columns=["region", "term", "hr", "hr_lo", "hr_hi", "p", "n_spells", "n_weekly",
                                           "n_batch", "n_titles"])

    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        滞在に群を付け、地域 × 群 ごとの残る確率と、Cox モデルのハザード比を求める。

        入力：data — {"top10": Top10 の表, "labels": アニメのラベル表, "release": 配信の出し方のラベル表}
        出力：{"summary": summary() の1つ目の表, "km": summary() の2つ目の表, "cox": cox() の表,
               "groups": 群ごとの滞在の数（列 group, n_spells, n_titles）}
        """
        spells = self.spells(data["top10"], data["labels"], data["release"])
        summ, km = self.summary(spells)
        counts = spells.groupby("group").agg(n_spells=("weeks", "size"), n_titles=("show_title", "nunique"))
        return {"summary": summ, "km": km, "cox": self.cox(spells), "groups": counts.reset_index()}


if __name__ == "__main__":
    for path in Q3Release().run().values():
        print(f"written: {path}")  # コマンドとして実行したときの表示だけ
