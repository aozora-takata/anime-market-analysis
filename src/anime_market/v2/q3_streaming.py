"""Q3 アニメは、ほかの番組より Netflix の Top10 に長く残るか（#5）。

作品がある国の TV の Top10 に入ってから抜けるまでの週の数（滞在）を、生存時間として扱う。
残る確率の曲線はカプラン・マイヤー法、アニメとアニメでない作品の比べ方は Cox 比例ハザードモデル
（国ごとの層。国によって Top10 の入れ替わりの速さが違うのを吸収する）で求める。
"""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.duration.hazard_regression import PHReg

from .. import paths
from .base import Analysis, Config
from .loaders import AnimeLabelsLoader, NetflixTop10Loader

ALL = "全体"  # すべての国をまとめた行の名前


class Q3Streaming(Analysis):
    """
    Top10 の滞在の長さを、アニメとアニメでない作品で、地域ごとに比べる。

    入力：config — v2 の設定（節 q3_streaming と、地域の分け方に q1_anime_share.regions）、output_dir — 表のフォルダ
    出力：run() で q3_streaming_<表の名前>.csv を書く（表は compute() を参照）
    """

    name = "q3_streaming"

    def __init__(self, config: Config | None = None, output_dir: Path = paths.TABLES) -> None:
        """
        設定を読む。

        入力：config — v2 の設定（省略時は config/v2.yaml）、output_dir — 結果の表のフォルダ
        出力：なし
        """
        super().__init__(output_dir=output_dir)
        cfg = config or Config()
        self.cfg = cfg.section("q3_streaming")
        self.regions: dict[str, list[str]] = cfg.section("q1_anime_share")["regions"]
        self.region_of = {c: r for r, cs in self.regions.items() for c in cs}

    def load(self) -> dict[str, pd.DataFrame]:
        """
        Netflix Top10 と、アニメのラベル表を読む。

        入力：なし
        出力：{"top10": Top10 の表, "labels": ラベル表}
        """
        return {"top10": NetflixTop10Loader().load(), "labels": AnimeLabelsLoader().load()}

    def spells(self, top10: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
        """
        国 × 作品ごとに、Top10 に続けて入っていた週をひとまとまり（滞在）にする。入り直すたびに別の滞在とする。
        その国のデータの最初の週から入っていた滞在は、いつ入ったか分からないので使わない。
        その国のデータの最後の週まで続いた滞在は、抜けたかどうか分からない（打ち切り、event = 0）。

        入力：top10 — Top10 の表（列 country, week, category, show_title）、labels — 列 show_title, is_anime の表
        出力：列 country, region, show_title, is_anime, start, weeks, event の表（ラベルの無い作品はアニメでない）
        """
        d = top10[top10["category"] == self.cfg["category"]][["country", "week", "show_title"]].drop_duplicates()
        d = d.assign(pos=d.groupby("country")["week"].rank(method="dense").astype(int))
        last = d.groupby("country")["pos"].transform("max")
        d = d.assign(last=last).sort_values(["country", "show_title", "pos"])
        new_run = d.groupby(["country", "show_title"])["pos"].diff().ne(1)
        d["run"] = new_run.cumsum()
        s = d.groupby("run").agg(country=("country", "first"), show_title=("show_title", "first"),
                                 start=("week", "min"), first_pos=("pos", "min"), end_pos=("pos", "max"),
                                 weeks=("pos", "size"), last=("last", "first"))
        s = s[s["first_pos"] > 1]
        s["event"] = (s["end_pos"] < s["last"]).astype(int)
        s["region"] = s["country"].map(self.region_of)
        if s["region"].isna().any():
            raise ValueError(f"地域の分け方に無い国があります：{sorted(s.loc[s['region'].isna(), 'country'].unique())}")
        anime = labels.drop_duplicates("show_title").set_index("show_title")["is_anime"]
        s["is_anime"] = s["show_title"].map(anime).fillna(False).astype(bool)
        cols = ["country", "region", "show_title", "is_anime", "start", "weeks", "event"]
        return s[cols].sort_values(["country", "start", "show_title"]).reset_index(drop=True)

    def km_curve(self, weeks: pd.Series, event: pd.Series) -> pd.DataFrame:
        """
        カプラン・マイヤー法で、t 週を超えて Top10 に残る確率を求める。区間はグリーンウッドの式（log(-log) 変換）。

        入力：weeks — 滞在の週の数、event — 1＝抜けた、0＝打ち切り
        出力：列 t, n_risk, surv, lo, hi の表（t は 0〜km_max_weeks）
        """
        w, e = np.asarray(weeks), np.asarray(event)
        z = stats.norm.ppf(0.5 + self.cfg["ci"] / 2)
        surv, var_sum, rows = 1.0, 0.0, [(0, len(w), 1.0, 1.0, 1.0)]
        for t in range(1, self.cfg["km_max_weeks"] + 1):
            n = (w >= t).sum()
            dth = ((w == t) & (e == 1)).sum()
            if n > 0:
                surv *= 1 - dth / n
                var_sum += dth / (n * (n - dth)) if n > dth else 0.0
            if 0 < surv < 1 and var_sum > 0:
                se = np.sqrt(var_sum) / abs(np.log(surv))
                lo, hi = surv ** np.exp(z * se), surv ** np.exp(-z * se)
            else:
                lo = hi = surv
            rows.append((t, n, surv, lo, hi))
        return pd.DataFrame(rows, columns=["t", "n_risk", "surv", "lo", "hi"])

    def groups(self, spells: pd.DataFrame) -> Iterator[tuple[str, pd.DataFrame]]:
        """
        「全体」と地域ごとに、滞在の表を順に返す。

        入力：spells — spells() の表
        出力：(地域の名前, その地域の滞在の表) を順に返すジェネレーター
        """
        yield ALL, spells
        for r in self.regions:
            g = spells[spells["region"] == r]
            if not g.empty:
                yield r, g

    def summary(self, spells: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        """
        地域 × アニメか ごとに、残る確率の曲線と、滞在の数・中央値（残る確率が 0.5 以下になる最初の週）をまとめる。

        入力：spells — spells() の表
        出力：(列 region, is_anime, n_spells, n_titles, median_weeks, surv_4 の表〈surv_4 は4週を超えて残る確率〉,
               列 region, is_anime, t, n_risk, surv, lo, hi の表)
        """
        summ, curves = [], []
        for r, g in self.groups(spells):
            for anime, h in g.groupby("is_anime"):
                km = self.km_curve(h["weeks"], h["event"])
                below = km.loc[km["surv"] <= 0.5, "t"]
                surv4 = km.set_index("t")["surv"].get(4, np.nan)
                summ.append((r, anime, len(h), h["show_title"].nunique(),
                             below.min() if not below.empty else np.nan, surv4))
                curves.append(km.assign(region=r, is_anime=anime))
        summ = pd.DataFrame(summ, columns=["region", "is_anime", "n_spells", "n_titles", "median_weeks", "surv_4"])
        km = pd.concat(curves, ignore_index=True)[["region", "is_anime", "t", "n_risk", "surv", "lo", "hi"]]
        return summ, km

    def cox(self, spells: pd.DataFrame) -> pd.DataFrame:
        """
        Cox 比例ハザードモデルで、アニメの「抜けやすさ」がアニメでない作品の何倍かを求める（ハザード比）。
        国ごとの層を入れ、同じ作品の滞在どうしのつながりは作品ごとのクラスター頑健標準誤差で扱う。
        アニメ・アニメでない作品の滞在が cox_min_spells 未満の地域は求めない。

        入力：spells — spells() の表（列 country, show_title, is_anime, weeks, event）
        出力：列 region, hr, hr_lo, hr_hi, p, n_spells, n_anime, n_titles の表（hr < 1 ＝ アニメの方が長く残る）
        """
        z = stats.norm.ppf(0.5 + self.cfg["ci"] / 2)
        rows = []
        for r, g in self.groups(spells):
            n_anime = int(g["is_anime"].sum())
            if min(n_anime, len(g) - n_anime) < self.cfg["cox_min_spells"]:
                continue
            model = PHReg(g["weeks"].to_numpy(float), g[["is_anime"]].to_numpy(float), status=g["event"].to_numpy(),
                          strata=g["country"].to_numpy(), ties="efron")
            res = model.fit(groups=pd.factorize(g["show_title"])[0])
            b, se = float(res.params[0]), float(res.bse[0])
            rows.append((r, np.exp(b), np.exp(b - z * se), np.exp(b + z * se), 2 * stats.norm.sf(abs(b / se)),
                         len(g), n_anime, g["show_title"].nunique()))
        return pd.DataFrame(rows, columns=["region", "hr", "hr_lo", "hr_hi", "p", "n_spells", "n_anime", "n_titles"])

    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        滞在を作り、地域 × アニメか ごとの残る確率と、Cox モデルのハザード比を求める。

        入力：data — {"top10": Top10 の表, "labels": ラベル表}
        出力：{"spells_summary": summary() の1つ目の表, "km": summary() の2つ目の表, "cox": cox() の表}
        """
        spells = self.spells(data["top10"], data["labels"])
        summ, km = self.summary(spells)
        return {"spells_summary": summ, "km": km, "cox": self.cox(spells)}


if __name__ == "__main__":
    for path in Q3Streaming().run().values():
        print(f"written: {path}")  # コマンドとして実行したときの表示だけ
