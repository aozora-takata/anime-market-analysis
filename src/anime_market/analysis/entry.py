"""01 入口: 国ごとに、作品の検索のうちアニメ・マンガ・ゲーム・グッズのどれが多いか（95%区間つき）。

不確実性は2つを足す: (1) 期間を1日ずつずらした15回の取得の違い、(2) 整数への丸め（各回 200 回）。
割合は足して100の組成データなので、国どうしの違いは CLR に直して Aitchison 距離で測る。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import paths
from ..stats import aitchison, clr, quantile_interval, rounding_draws

N_DRAWS = 200
FORMS = ["anime", "game", "manga", "goods"]


def draws(shift: pd.DataFrame, set_name: str, rng: np.random.Generator) -> pd.DataFrame:
    """国 × 語 の割合の分布（取得15回 × 丸め N_DRAWS 回）。列 draw が「何回目の取得の何回目の丸めか」。"""
    d = shift[shift["set"] == set_name]
    terms = list(dict.fromkeys(d["term"]))
    wide = d.pivot_table(index=["window", "country"], columns="term", values="value")
    wide = wide[terms].dropna(how="all").fillna(0)  # 空欄（データ不足）はほぼ0とみなす
    wide = wide[wide.sum(axis=1) > 0]
    res = rounding_draws(wide, N_DRAWS, rng).reset_index()
    res["draw"] = res["window"] + "#" + res["b"].astype(str)
    return res.drop(columns=["b"])


def intervals(shift: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """各国の割合と、仏・香港を1とした比重（*_index）の、中央値と95%区間。"""
    rows = []
    for ip in ["one_piece", "dragon_ball"]:
        d = draws(shift, f"forms_{ip}", rng)
        d["goods"] = d["figure"] + d["card"]
        bench = d[d["country"].isin(paths.BENCH)].groupby("draw")[FORMS].mean()
        for form in FORMS:
            d[f"{form}_index"] = d[form] / d["draw"].map(bench[form])
            for metric in (form, f"{form}_index"):
                for c, r in quantile_interval(d, "country", metric).iterrows():
                    rows.append({"set": f"forms_{ip}", "metric": metric, "country": c, **r})
    d = draws(shift, "titles", rng)
    d["toei_share"] = d["one_piece"] + d["dragon_ball"]
    d["op_per_naruto"] = d["one_piece"] / d["naruto"]
    for metric in ["toei_share", "op_per_naruto", "one_piece", "dragon_ball"]:
        for c, r in quantile_interval(d, "country", metric).iterrows():
            rows.append({"set": "titles", "metric": metric, "country": c, **r})
    return pd.DataFrame(rows)


def signal_to_noise(shift: pd.DataFrame) -> pd.DataFrame:
    """国どうしの違い（Aitchison 距離）÷ 取り直しの揺れ（各国の15回のばらつき）。1より十分大きければ、違いは揺れでない。"""
    out = []
    for ip in ["one_piece", "dragon_ball"]:
        d = shift[shift["set"] == f"forms_{ip}"].pivot_table(index=["window", "country"], columns="term", values="value")
        d = d[["anime", "game", "manga", "figure", "card"]].dropna(how="all").fillna(0)
        d = d[d.sum(axis=1) > 0]
        z = pd.DataFrame(clr(d.to_numpy(float)), index=d.index, columns=d.columns)
        means = z.groupby("country").mean()
        spread = z.groupby("country").apply(lambda g: np.sqrt(((g - g.mean()) ** 2).sum(axis=1)).mean())
        for c in paths.TARGETS:
            if c not in means.index:
                continue
            for b in paths.BENCH:
                dist = aitchison(means.loc[c], means.loc[b])
                noise = float((spread.get(c, np.nan) + spread.get(b, np.nan)) / 2)
                out.append({"ip": ip, "country": c, "vs": b, "aitchison_distance": dist,
                            "replicate_spread": noise, "ratio": dist / noise})
    return pd.DataFrame(out)


def shares(tab: pd.DataFrame, countries=("FR", "HK", "SA", "VN")) -> pd.DataFrame:
    """ONE PIECE の検索の内訳（中央値を足して1に直したもの）。README とスライドの最初の図に使う。"""
    t = tab[(tab["set"] == "forms_one_piece") & tab["metric"].isin(FORMS) & tab["country"].isin(countries)]
    w = t.pivot(index="country", columns="metric", values="mid")[["anime", "manga", "game", "goods"]]
    return w.div(w.sum(axis=1), axis=0).loc[list(countries)]


def main() -> None:
    paths.ensure_dirs()
    shift = pd.read_csv(paths.PROCESSED / "trends_shift.csv")
    rng = np.random.default_rng(paths.SEED)
    tab = intervals(shift, rng)
    tab.to_csv(paths.TABLES / "01_entry_intervals.csv", index=False)
    signal_to_noise(shift).to_csv(paths.TABLES / "01_entry_signal_to_noise.csv", index=False)
    shares(tab).to_csv(paths.TABLES / "01_entry_shares_one_piece.csv")
    print("01 entry: done")


if __name__ == "__main__":
    main()
