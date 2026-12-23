"""統計の部品（データに依存しない純粋な関数。tests/ で確かめる）。"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def rounding_draws(wide: pd.DataFrame, n_draws: int, rng: np.random.Generator) -> pd.DataFrame:
    """整数に丸められた値に U(-0.5, 0.5) の揺れを足し、行ごとの割合に直したものを n_draws 回作る。

    0 は「0〜0.5 未満」とみなし、正の側だけに揺らす。返り値は index = 元の index、列 = 元の列 + "b"（何回目か）。
    """
    x = wide.to_numpy(float)
    lo = np.where(x > 0, -0.5, 0.0)
    out = []
    for b in range(n_draws):
        jit = x + rng.uniform(lo, 0.5)
        share = jit / jit.sum(axis=1, keepdims=True)
        out.append(pd.DataFrame(share, index=wide.index, columns=wide.columns).assign(b=b))
    return pd.concat(out)


def quantile_interval(df: pd.DataFrame, by: str, value: str, level: float = 0.95) -> pd.DataFrame:
    """by ごとの中央値と、経験分布の level 区間（列: lo, mid, hi）。"""
    a = (1 - level) / 2
    q = df.groupby(by)[value].quantile([a, 0.5, 1 - a]).unstack()
    q.columns = ["lo", "mid", "hi"]
    return q


def clr(x: np.ndarray, floor: float = 0.005) -> np.ndarray:
    """中心化対数比（組成データを、足して100の制約から外して比べられるようにする）。0 は floor で置き換える。"""
    x = np.clip(np.asarray(x, float), floor, None)
    x = x / x.sum(axis=-1, keepdims=True)
    lx = np.log(x)
    return lx - lx.mean(axis=-1, keepdims=True)


def aitchison(a: np.ndarray, b: np.ndarray) -> float:
    """2つの組成の Aitchison 距離（CLR 空間でのユークリッド距離）。CLR 済みの値を渡す。"""
    return float(np.sqrt(((np.asarray(a) - np.asarray(b)) ** 2).sum()))


def t_interval_pct(x, level: float = 0.95) -> tuple[float, float, float, int]:
    """対数の差の平均と t 区間を、%の変化（exp−1）に直して返す: (中央の推定, 下限, 上限, n)。"""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(n)
    t = stats.t.ppf(0.5 + level / 2, n - 1)
    return float(np.exp(m) - 1), float(np.exp(m - t * se) - 1), float(np.exp(m + t * se) - 1), n
