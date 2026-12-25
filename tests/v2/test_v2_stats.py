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
