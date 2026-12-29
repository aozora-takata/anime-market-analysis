"""Q3 劇場公開は、検索をどれだけ・いつまで動かすか（#5）。

劇場版の公開日が国ごとにずれることを使う。公開した国を、同じ週にまだ公開していない国と比べる（差の差）。
差の差は、国と週の効果を入れた重回帰の形で書く（公開ごとに「公開した国＋対照の国」の組を作って積み重ねる）。
公開日を国のあいだで入れ替える並べ替え検定で、偶然でないことを確かめる。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from .. import paths
from .base import Analysis, Config
from .loaders import ReleaseDateLoader, TrendsWeeklyLoader


class Q3Theatrical(Analysis):
    """
    劇場公開の前後で、公開した国の検索が対照の国よりどれだけ上がったかを、重回帰と並べ替え検定で求める。

    入力：config — v2 の設定（節 q3_theatrical）、output_dir — 結果の表を書くフォルダ
    出力：run() で q3_theatrical_<表の名前>.csv を書く（表は compute() を参照）
    """

    name = "q3_theatrical"

    def __init__(self, config: Config | None = None, output_dir: Path = paths.TABLES) -> None:
        """
        設定を読む。

        入力：config — v2 の設定（省略時は config/v2.yaml）、output_dir — 結果の表のフォルダ
        出力：なし
        """
        super().__init__(output_dir=output_dir)
        self.cfg = (config or Config()).section("q3_theatrical")
        self.pre, self.post = self.cfg["pre"], self.cfg["post"]

    def load(self) -> dict[str, pd.DataFrame]:
        """
        週ごとの検索と、国ごとの公開日を読む（興収の値は読まない）。

        入力：なし
        出力：{"trends": 列 film, country, week, value の表, "releases": 列 film, country, release の表}
        """
        return {"trends": TrendsWeeklyLoader().load(), "releases": ReleaseDateLoader().load()}

    def panels(self, trends: pd.DataFrame) -> dict[str, pd.DataFrame]:
        """
        作品ごとに、国 × 週 の log(1+検索) の表を作る。除く国（本国など）は入れない。

        入力：trends — 列 film, country, week, value の表
        出力：作品 → 表（index が country、列が週） の辞書。欠けのある国は除く
        """
        d = trends[trends["film"].isin(self.cfg["films"]) & ~trends["country"].isin(self.cfg["exclude"])]
        out = {}
        for film, g in d.groupby("film"):
            out[film] = np.log1p(g.pivot(index="country", columns="week", values="value")).dropna()
        return out

    def events(self, panels: dict[str, pd.DataFrame], releases: pd.DataFrame) -> pd.DataFrame:
        """
        公開ごとに、公開の週と対照の国を決める。対照は、その作品を公開しない国と、公開が見る期間（公開後 post 週）
        より後の国。公開前 pre 週から公開後 post 週までのデータがそろわない公開は使わない。

        入力：panels — panels() の辞書、releases — 列 film, country, release の表
        出力：列 film, country, start（公開の週の列の位置）, controls（対照の国のリスト）の表
        """
        rows = []
        for film, panel in panels.items():
            weeks = pd.DatetimeIndex(panel.columns)
            rel = releases[(releases["film"] == film) & releases["country"].isin(panel.index)]
            # 公開日を、その日を含む週（日曜日はじまり）の位置にする
            sunday = rel["release"] - pd.to_timedelta((rel["release"].dt.day_of_week + 1) % 7, unit="D")
            start = pd.Series(weeks.get_indexer(sunday), index=rel["country"].to_numpy())
            rows += self._events_for(film, panel.index, start, panel.shape[1])
        return pd.DataFrame(rows, columns=["film", "country", "start", "controls"])

    def _events_for(self, film: str, countries: pd.Index, start: pd.Series, n_weeks: int) -> list[tuple]:
        """
        1つの作品について、公開の週の位置から、公開ごとの行（作品・国・週の位置・対照）を作る。

        入力：film — 作品、countries — 使える国、start — 国 → 公開の週の位置（-1 はデータの外）、n_weeks — 週の数
        出力：(film, country, start, controls) のリスト（公開前後の週がデータに収まらない公開は入れない）
        """
        rows = []
        for c, s in start.items():
            if s < self.pre or s + self.post >= n_weeks:
                continue
            ctrl = [k for k in countries if k != c and (k not in start.index or start[k] > s + self.post)]
            rows.append((film, c, int(s), ctrl))
        return rows

    def design(self, panels: dict[str, pd.DataFrame], events: pd.DataFrame,
               bins: dict[str, tuple[int, int]]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        公開ごとの組（公開した国＋対照の国 × 公開前 pre 週〜公開後 post 週）を積み重ね、組の中で国と週の効果を
        取り除いた（二方向の中心化）y と X を作る。X は「公開した国 × 公開からの週が区切りに入る」の印。

        入力：panels — panels() の辞書、events — events() の表、bins — 列の名前 → (公開からの週の始め, 終わり)
        出力：(y, X, 国の名前〈クラスター頑健標準誤差のまとまり〉) の配列
        """
        rel = np.arange(-self.pre, self.post + 1)
        ys, xs, gs = [], [], []
        for ev in events.itertuples():
            panel = panels[ev.film]
            if not ev.controls:
                continue
            units = [ev.country, *ev.controls]
            y = panel.loc[units].to_numpy()[:, ev.start - self.pre: ev.start + self.post + 1]
            x = np.zeros((len(bins), *y.shape))
            for k, (a, b) in enumerate(bins.values()):
                x[k, 0] = (rel >= a) & (rel <= b)
            ys.append(self._demean(y).ravel())
            xs.append(np.stack([self._demean(xk).ravel() for xk in x], axis=1))
            gs.append(np.repeat(units, y.shape[1]))
        return np.concatenate(ys), np.concatenate(xs), np.concatenate(gs)

    @staticmethod
    def _demean(a: np.ndarray) -> np.ndarray:
        """
        国 × 週 の表から、国の平均と週の平均を引く（国と週の効果を入れた回帰と同じ）。

        入力：a — 国 × 週 の配列
        出力：同じ形の配列
        """
        return a - a.mean(axis=1, keepdims=True) - a.mean(axis=0, keepdims=True) + a.mean()

    def fit(self, y: np.ndarray, x: np.ndarray, groups: np.ndarray, names: list[str]) -> pd.DataFrame:
        """
        中心化した y を X に回帰する（定数項なし）。標準誤差は国ごとのクラスター頑健。

        入力：y, x, groups — design() の結果、names — X の列の名前
        出力：列 term, coef, se, lo, hi, pct, pct_lo, pct_hi（pct は (e^coef - 1) × 100）の表
        """
        codes = pd.factorize(groups)[0]
        res = sm.OLS(y, x).fit(cov_type="cluster", cov_kwds={"groups": codes})
        z = stats.norm.ppf(0.5 + self.cfg["ci"] / 2)
        out = pd.DataFrame({"term": names, "coef": res.params, "se": res.bse})
        out["lo"], out["hi"] = out["coef"] - z * out["se"], out["coef"] + z * out["se"]
        for c in ["", "_lo", "_hi"]:
            out[f"pct{c}"] = np.expm1(out[{"": "coef", "_lo": "lo", "_hi": "hi"}[c]]) * 100
        return out

    def point(self, panels: dict[str, pd.DataFrame], events: pd.DataFrame) -> np.ndarray:
        """
        区切りごとの効果の点の推定だけを求める（並べ替え検定の中で使う）。

        入力：panels — panels() の辞書、events — events() の表
        出力：区切りの順の係数の配列
        """
        y, x, _ = self.design(panels, events, self.cfg["windows"])
        return np.linalg.lstsq(x, y, rcond=None)[0]

    def permute(self, panels: dict[str, pd.DataFrame], releases: pd.DataFrame) -> pd.DataFrame:
        """
        作品ごとに、公開日を国のあいだででたらめに入れ替えて効果を求め直す（n_perm 回）。

        入力：panels — panels() の辞書、releases — 列 film, country, release の表
        出力：列 draw, window, coef の表
        """
        rng = self.rng()
        rel = releases[releases["film"].isin(panels)]
        rows = []
        for i in range(self.cfg["n_perm"]):
            parts = []
            for film, panel in panels.items():
                r = rel[(rel["film"] == film) & rel["country"].isin(panel.index)]
                fake = rng.choice(panel.index.to_numpy(), size=len(r), replace=False)
                parts.append(r.assign(country=fake))
            coef = self.point(panels, self.events(panels, pd.concat(parts)))
            rows += [(i, w, c) for w, c in zip(self.cfg["windows"], coef, strict=True)]
        return pd.DataFrame(rows, columns=["draw", "window", "coef"])

    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        区切りごとの効果（3作品まとめてと作品ごと）、週ごとの効果、並べ替え検定を求める。

        入力：data — {"trends": 週ごとの検索, "releases": 公開日}
        出力：{"bins": 列 film, window, coef, se, lo, hi, pct, pct_lo, pct_hi, p_perm, n_events の表
                       （film が "all" の行に、並べ替え検定の片側 p 値）,
               "weekly": 列 film, e, coef, se, lo, hi, pct, pct_lo, pct_hi の表（作品ごとと、film が "all" の
                         3作品まとめて。基準は weekly_ref の週）,
               "perm": 列 draw, window, coef の表（並べ替えた効果の分布）}
        """
        panels = self.panels(data["trends"])
        events = self.events(panels, data["releases"])
        windows = self.cfg["windows"]
        bins = []
        for film in ["all", *panels]:
            ev = events if film == "all" else events[events["film"] == film]
            if ev.empty:
                continue
            y, x, g = self.design(panels, ev, windows)
            t = self.fit(y, x, g, list(windows)).rename(columns={"term": "window"})
            bins.append(t.assign(film=film, n_events=len(ev)))
        bins = pd.concat(bins, ignore_index=True)
        perm = self.permute(panels, data["releases"])
        obs = bins[bins["film"] == "all"].set_index("window")["coef"]
        p = {w: (1 + (g["coef"] >= obs[w]).sum()) / (1 + len(g)) for w, g in perm.groupby("window")}
        bins["p_perm"] = np.where(bins["film"] == "all", bins["window"].map(p), np.nan)
        lo_ref, hi_ref = self.cfg["weekly_ref"]
        weeks = {str(e): (e, e) for e in range(-self.pre, self.post + 1) if not lo_ref <= e <= hi_ref}
        weekly = []
        for film in ["all", *panels]:
            ev = events if film == "all" else events[events["film"] == film]
            if ev.empty:
                continue
            y, x, g = self.design(panels, ev, weeks)
            weekly.append(self.fit(y, x, g, list(weeks)).rename(columns={"term": "e"}).assign(film=film))
        weekly = pd.concat(weekly, ignore_index=True)
        weekly["e"] = weekly["e"].astype(int)
        weekly = weekly[["film", "e", "coef", "se", "lo", "hi", "pct", "pct_lo", "pct_hi"]]
        cols = ["film", "window", "coef", "se", "lo", "hi", "pct", "pct_lo", "pct_hi", "p_perm", "n_events"]
        return {"bins": bins[cols], "weekly": weekly, "perm": perm}


if __name__ == "__main__":
    for path in Q3Theatrical().run().values():
        print(f"written: {path}")  # コマンドとして実行したときの表示だけ
