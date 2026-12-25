"""ブロック・ブートストラップが、答えの分かっている系列で正しく動くか。"""
import numpy as np
import pytest

from anime_market.v2.stats import BlockBootstrap


def _bb(block_len, seed=0, n_boot=2000):
    return BlockBootstrap(block_len=block_len, n_boot=n_boot, ci=0.95, rng=np.random.default_rng(seed))


def test_constant_series_has_zero_width():
    est, lo, hi = _bb(13).ratio_interval(np.full(100, 2), np.full(100, 10))
    assert est == lo == hi == pytest.approx(0.2)


def test_iid_weeks_match_binomial_interval():
    rng = np.random.default_rng(1)
    n, p = 2000, 0.1
    x = rng.binomial(1, p, n)
    est, lo, hi = _bb(1).ratio_interval(x, np.ones(n))
    se = np.sqrt(est * (1 - est) / n)
    assert hi - lo == pytest.approx(2 * 1.96 * se, rel=0.15)
    assert lo < est < hi


def test_persistent_series_gets_wider_interval():
    # 同じ値が20週ずつ続く系列：週を独立に扱うと区間が狭すぎる
    runs = np.random.default_rng(2).binomial(1, 0.3, 15)
    x = np.repeat(runs, 20)
    _, lo1, hi1 = _bb(1).ratio_interval(x, np.ones_like(x))
    _, lo13, hi13 = _bb(13).ratio_interval(x, np.ones_like(x))
    assert (hi13 - lo13) > 1.5 * (hi1 - lo1)


def test_resample_index_shape_and_range():
    idx = _bb(13, n_boot=50).resample_index(30)
    assert idx.shape == (50, 30) and idx.min() >= 0 and idx.max() <= 29
    assert _bb(13, n_boot=5).resample_index(5).shape == (5, 5)  # 系列がブロックより短いとき


def test_same_seed_same_result():
    x, d = np.arange(50) % 3, np.full(50, 10)
    assert _bb(13, seed=7).ratio_interval(x, d) == _bb(13, seed=7).ratio_interval(x, d)


def test_rejects_bad_input():
    with pytest.raises(ValueError):
        BlockBootstrap(0, 10, 0.95, np.random.default_rng(0))
    with pytest.raises(ValueError):
        _bb(13).ratio_interval(np.ones(3), np.ones(4))


def _overdispersed(seed=0, n_countries=300, trials=2000, b=0.8):
    import pandas as pd

    rng = np.random.default_rng(seed)
    x = rng.normal(0, 1, n_countries)
    p = 1 / (1 + np.exp(-(-3 + b * x)))
    p = rng.beta(p * 50, (1 - p) * 50)  # 二項分布より大きいばらつき
    k = rng.binomial(trials, p)
    return pd.Series(k), pd.Series(np.full(n_countries, trials)), pd.DataFrame({"x": x})


def test_quasi_binomial_recovers_slope_and_detects_overdispersion():
    from anime_market.v2.stats import QuasiBinomialLogit

    k, n, x = _overdispersed()
    m = QuasiBinomialLogit(ci=0.95)
    r = m.fit(k, n, x).set_index("term")
    assert r.loc["x", "coef"] == pytest.approx(0.8, abs=0.15)
    assert r.loc["x", "or_lo"] < np.exp(0.8) < r.loc["x", "or_hi"]
    assert m.dispersion > 5 and m.n_obs == 300  # 過分散を見つける


def test_vif_flags_collinear_predictors():
    import pandas as pd

    from anime_market.v2.stats import QuasiBinomialLogit

    rng = np.random.default_rng(3)
    a = rng.normal(size=500)
    x = pd.DataFrame({"a": a, "b": a + rng.normal(scale=0.1, size=500), "c": rng.normal(size=500)})
    v = QuasiBinomialLogit.vif(x)
    assert v["a"] > 10 and v["b"] > 10 and v["c"] < 2


def test_quasi_binomial_interval_has_nominal_coverage():
    # 分散の倍率を正しく推定できていれば、95%区間はおよそ95%の割合で真の値を含む
    from anime_market.v2.stats import QuasiBinomialLogit

    hits = 0
    for seed in range(100):
        k, n, x = _overdispersed(seed=seed)
        r = QuasiBinomialLogit(ci=0.95).fit(k, n, x).set_index("term").loc["x"]
        hits += r["or_lo"] < np.exp(0.8) < r["or_hi"]
    assert hits >= 88
