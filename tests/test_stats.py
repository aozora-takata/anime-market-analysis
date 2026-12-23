"""統計の部品が、答えの分かっているデータで正しく動くか。"""
import numpy as np
import pandas as pd

from anime_market.stats import aitchison, clr, quantile_interval, rounding_draws, t_interval_pct


def test_rounding_draws_are_shares_near_the_input():
    wide = pd.DataFrame({"anime": [60, 0], "manga": [30, 50], "goods": [10, 50]}, index=["X", "Y"])
    d = rounding_draws(wide, 300, np.random.default_rng(0))
    assert np.allclose(d[["anime", "manga", "goods"]].sum(axis=1), 1)
    # 0 は正の側にしか揺れない
    assert (d.loc["Y", "anime"] >= 0).all() and (d.loc["Y", "anime"] < 0.01).all()
    # 平均は元の割合に近い
    assert abs(d.loc["X", "anime"].mean() - 0.6) < 0.005


def test_quantile_interval_contains_median():
    df = pd.DataFrame({"g": ["A"] * 1000, "v": np.random.default_rng(1).normal(5, 1, 1000)})
    q = quantile_interval(df, "g", "v").loc["A"]
    assert q["lo"] < q["mid"] < q["hi"]
    assert abs(q["hi"] - q["lo"] - 2 * 1.96) < 0.4


def test_clr_is_centered_and_scale_free():
    x = np.array([0.5, 0.3, 0.2])
    z = clr(x)
    assert abs(z.sum()) < 1e-12
    assert np.allclose(clr(x * 7), z)  # 合計の大きさに依存しない
    assert aitchison(z, z) == 0
    assert aitchison(clr([0.4, 0.4, 0.2]), clr([0.2, 0.4, 0.4])) > 0


def test_t_interval_recovers_known_effect():
    rng = np.random.default_rng(2)
    x = rng.normal(np.log(1.5), 0.2, 400)  # +50%
    m, lo, hi, n = t_interval_pct(x)
    assert n == 400 and lo < 0.5 < hi and abs(m - 0.5) < 0.05
