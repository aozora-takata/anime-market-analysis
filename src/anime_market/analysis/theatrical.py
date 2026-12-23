"""02 劇場公開: 国ごとに公開日がずれることを自然実験として使い、公開が検索をどれだけ・いつまで動かすかを測る。

方法: 国ごとの差の差（対照 = その週にまだ公開していない国）。国ごとの推定を1つの観測とみなし、t 分布で95%区間。
プラセボ: 公開日を40週前にずらした偽の日でも同じ計算をし、効果が出ないことを確かめる。
本国（日本）と、Google が主でない国（韓国・中国）は除く。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import paths
from ..events import controls_for, did_windows, relative_path, week_start
from ..stats import t_interval_pct

PLACEBO_SHIFT = pd.Timedelta(weeks=40)


def load():
    ts = pd.read_csv(paths.PROCESSED / "trends_weekly.csv", parse_dates=["week"])
    ts["y"] = np.log1p(ts["value"])
    bo = pd.read_csv(paths.PROCESSED / "boxoffice.csv", parse_dates=["release"]).dropna(subset=["country", "release"])
    return ts, bo


def paths_by_country(ts: pd.DataFrame, bo: pd.DataFrame) -> pd.DataFrame:
    """作品 × 国 × (実際の日 / 偽の日) × 公開からの週 の、対照との差（公開前を0）。"""
    countries = sorted(ts["country"].unique())
    rows = []
    for film, g in bo.groupby("film"):
        release = g.drop_duplicates("country").set_index("country")["release"]
        series = ts[ts["film"] == film]
        for c, d0 in release.items():
            if c not in countries or c in paths.EXCLUDE_EVENTS:
                continue
            w0 = week_start(d0)
            ctrl = controls_for(release, countries, w0)
            for kind, w in (("real", w0), ("placebo", w0 - PLACEBO_SHIFT)):
                p = relative_path(series, c, w, ctrl)
                if p is not None:
                    rows += [{"film": film, "country": c, "kind": kind, "e": int(e), "d": v} for e, v in p.items()]
    return pd.DataFrame(rows)


def per_country(cv: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (film, c, kind), g in cv.groupby(["film", "country", "kind"], sort=False):
        rows.append({"film": film, "country": c, "kind": kind, **did_windows(g.set_index("e")["d"])})
    return pd.DataFrame(rows)


def summary(pc: pd.DataFrame) -> pd.DataFrame:
    rows = []
    groups = [(f, k, g) for (f, k), g in pc.groupby(["film", "kind"])] + [("all", k, g) for k, g in pc.groupby("kind")]
    for film, kind, g in groups:
        for w in ["w0_3", "w4_12", "w13_26"]:
            m, lo, hi, n = t_interval_pct(g[w])
            rows.append({"film": film, "kind": kind, "window": w, "pct": m, "lo": lo, "hi": hi, "n": n})
    return pd.DataFrame(rows)


def weekly_curve(cv: pd.DataFrame) -> pd.DataFrame:
    """週ごとの効果（3作品まとめて）と95%区間。"""
    rows = []
    for (kind, e), g in cv.groupby(["kind", "e"]):
        m, lo, hi, n = t_interval_pct(g["d"])
        rows.append({"kind": kind, "e": e, "pct": m, "lo": lo, "hi": hi, "n": n})
    return pd.DataFrame(rows)


def main() -> None:
    paths.ensure_dirs()
    ts, bo = load()
    cv = paths_by_country(ts, bo)
    pc = per_country(cv)
    pc.to_csv(paths.TABLES / "02_theatrical_per_country.csv", index=False)
    summary(pc).to_csv(paths.TABLES / "02_theatrical_summary.csv", index=False)
    weekly_curve(cv).to_csv(paths.TABLES / "02_theatrical_weekly_curve.csv", index=False)
    print("02 theatrical: done")


if __name__ == "__main__":
    main()
