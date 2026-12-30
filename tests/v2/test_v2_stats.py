"""統計の部品（ブートストラップ・回帰・コレスポンデンス分析・ウォード法）が、答えの分かっている例で正しく動くか。"""
import numpy as np
import pandas as pd
import pytest
from scipy import stats

from anime_market.v2.stats import (
    BlockBootstrap,
    CorrespondenceAnalysis,
    WardClustering,
    adjusted_rand,
    cluster_jaccard,
)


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


# --- コレスポンデンス分析・ウォード法・型の一致 ---


def _ca_table():
    return pd.DataFrame({"a": [10, 20, 5, 1], "b": [5, 10, 5, 8], "c": [1, 2, 10, 3]}, index=["P", "Q", "R", "S"])


def test_ca_inertia_equals_chi2_over_n():
    t = _ca_table()
    ca = CorrespondenceAnalysis().fit(t)
    chi2 = stats.chi2_contingency(t.to_numpy(), correction=False)[0]
    assert ca.eigenvalues.sum() == pytest.approx(chi2 / t.to_numpy().sum())
    assert ca.inertia_share.sum() == pytest.approx(1.0)
    assert len(ca.eigenvalues) == 2  # min(行, 列) - 1


def test_ca_same_profile_same_point():
    ca = CorrespondenceAnalysis().fit(_ca_table())  # P と Q は割合が同じ（Q＝P×2）
    assert ca.row_coords.loc["P"].to_numpy() == pytest.approx(ca.row_coords.loc["Q"].to_numpy())


def test_ca_transition_formula():
    # 行の点＝行の割合 × 列の標準座標（行と列を同じ平面に置ける理由）
    t = _ca_table()
    ca = CorrespondenceAnalysis().fit(t)
    profiles = t.div(t.sum(axis=1), axis=0).to_numpy()
    std_cols = ca.col_coords.to_numpy() / np.sqrt(ca.eigenvalues)
    assert profiles @ std_cols == pytest.approx(ca.row_coords.to_numpy())


def test_ca_col_contrib_sums_to_one():
    ca = CorrespondenceAnalysis().fit(_ca_table())
    assert ca.col_contrib.sum().to_numpy() == pytest.approx([1.0, 1.0])  # 軸ごとに寄与率の合計は1
    assert (ca.col_contrib >= 0).all().all()


def test_ward_splits_separated_groups():
    x = pd.DataFrame({"d1": [0, 0.1, 5, 5.1, 10, 10.1], "d2": [0, 0.1, 0, 0.1, 0, 0.1]}, index=list("ABCDEF"))
    labels = WardClustering().fit(x).cut(3)
    assert adjusted_rand(labels.to_numpy(), np.array([0, 0, 1, 1, 2, 2])) == pytest.approx(1.0)


def test_adjusted_rand_known_value():
    assert adjusted_rand(np.array([0, 0, 1, 1]), np.array([1, 1, 0, 0])) == pytest.approx(1.0)
    assert adjusted_rand(np.array([0, 0, 0, 1, 1, 1]), np.array([0, 0, 1, 1, 2, 2])) == pytest.approx(0.8 / 3.3)


def test_cluster_jaccard():
    a = np.array([0, 0, 1, 1])
    assert cluster_jaccard(a, np.array([5, 5, 7, 7])).tolist() == [1.0, 1.0]
    # 型0 {0,1} は {0,1,2} と重なり 2/3、型1 {2,3} は {3} と 1/2・{0,1,2} と 1/4 → 1/2
    assert cluster_jaccard(a, np.array([0, 0, 0, 1])) == pytest.approx([2 / 3, 1 / 2])
