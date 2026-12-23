"""付録A 検索と興収: 公開前の検索の強さで、国ごとの1人当たり興収をどこまで説明・予測できるか。

log(1人当たり興収) ~ 作品 + log(1人当たりGDP) + log(公開前52週の検索)。標準誤差は HC3。
予測力は、国を1つずつ抜いて当てる交差検証の R² で測る（同じ国の作品はまとめて抜く）。
これは予測（相関）であり、因果ではない。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.stats import spearmanr

from .. import paths

MODELS = {"作品だけ": "y ~ C(film)", "作品＋GDP": "y ~ C(film) + g", "作品＋GDP＋検索": "y ~ C(film) + g + x"}


def build() -> pd.DataFrame:
    bo = pd.read_csv(paths.PROCESSED / "boxoffice.csv")
    pre = pd.read_csv(paths.PROCESSED / "trends_prerelease.csv")
    wdi = pd.read_csv(paths.PROCESSED / "wdi.csv").set_index("country")
    df = bo.merge(pre[["film", "country", "pre_interest"]], on=["film", "country"], how="left")
    pop = wdi["population_2022"].copy()
    pop["US"] = pop["US"] + pop["CA"]  # Domestic = 米国＋カナダ
    df["pop"] = df["country"].map(pop)
    df["gdp_pc"] = df["country"].map(wdi["gdp_pc_2022"])
    df["internet"] = df["country"].map(wdi["internet_pct_2022"])
    df["gross_pc"] = df["gross"] / df["pop"]
    d = df[~df["country"].isin(["JP", "CN"])].dropna(subset=["gross_pc", "pre_interest", "gdp_pc"])
    d = d[d["pre_interest"] > 0].copy()
    d["y"], d["x"], d["g"] = np.log(d["gross_pc"]), np.log(d["pre_interest"]), np.log(d["gdp_pc"])
    return d.reset_index(drop=True)


def loco_r2(d: pd.DataFrame, formula: str) -> float:
    pred = pd.Series(index=d.index, dtype=float)
    for c in d["country"].unique():
        tr, te = d[d["country"] != c], d[d["country"] == c]
        if te["film"].isin(tr["film"]).all():
            pred[te.index] = smf.ols(formula, data=tr).fit().predict(te)
    ok = pred.notna()
    return float(1 - ((d.loc[ok, "y"] - pred[ok]) ** 2).sum() / ((d.loc[ok, "y"] - d.loc[ok, "y"].mean()) ** 2).sum())


def robustness(d: pd.DataFrame) -> pd.DataFrame:
    f = MODELS["作品＋GDP＋検索"]
    fits = {
        "本推定": smf.ols(f, d).fit(cov_type="HC3"),
        "初週しか記録の無い国を除く": smf.ols(f, d[d["gross"] != d["opening"]]).fit(cov_type="HC3"),
        "＋ネット利用率": smf.ols(f + " + internet", d).fit(cov_type="HC3"),
        "ロバスト回帰（RLM）": smf.rlm(f, d, M=sm.robust.norms.HuberT()).fit(),
    }
    return pd.DataFrame([{"model": k, "coef": m.params["x"], "lo": m.conf_int().loc["x", 0], "hi": m.conf_int().loc["x", 1],
                          "n": int(m.nobs)} for k, m in fits.items()])


def main() -> None:
    paths.ensure_dirs()
    d = build()
    d.to_csv(paths.TABLES / "A_boxoffice_data.csv", index=False)
    rows = []
    for name, f in MODELS.items():
        m = smf.ols(f, d).fit(cov_type="HC3")
        rows.append({"model": name, "R2": m.rsquared, "R2_cv": loco_r2(d, f), "n": int(m.nobs)})
    pd.DataFrame(rows).to_csv(paths.TABLES / "A_boxoffice_models.csv", index=False)
    robustness(d).to_csv(paths.TABLES / "A_boxoffice_robustness.csv", index=False)
    sp = [{"film": f, "n": len(g), "rho": spearmanr(g["pre_interest"], g["gross_pc"])[0],
           "p": spearmanr(g["pre_interest"], g["gross_pc"])[1]} for f, g in d.groupby("film")]
    pd.DataFrame(sp).to_csv(paths.TABLES / "A_boxoffice_spearman.csv", index=False)
    # 偏回帰（作品と GDP の影響を除いた、検索と興収の関係）
    av = pd.DataFrame({"film": d["film"], "country": d["country"],
                       "rx": smf.ols("x ~ C(film) + g", d).fit().resid, "ry": smf.ols("y ~ C(film) + g", d).fit().resid})
    av.to_csv(paths.TABLES / "A_boxoffice_partial.csv", index=False)
    print("A boxoffice: done")


if __name__ == "__main__":
    main()
