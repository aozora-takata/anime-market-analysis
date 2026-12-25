"""v2 の統計の部品。分析のクラスから使う。"""
from __future__ import annotations

import numpy as np


class BlockBootstrap:
    """
    週ごとの系列の比（例：アニメの枠 ÷ 全部の枠）の区間を、ブロック・ブートストラップで求める。
    続けて並ぶ週を1まとまり（ブロック）として引き直すので、同じ作品が何週も残ることによる
    週どうしのつながりを、区間に含められる（移動ブロック法）。

    入力：block_len — 1まとまりの週の数、n_boot — 引き直す回数、ci — 区間の幅（例 0.95）、
          rng — 乱数の生成器
    出力：ratio_interval() で、比の推定値と区間の下限・上限を返す
    """

    def __init__(self, block_len: int, n_boot: int, ci: float, rng: np.random.Generator) -> None:
        """
        引き直しの条件を決める。

        入力：block_len, n_boot, ci, rng（クラスの説明を参照）
        出力：なし
        """
        if block_len < 1 or n_boot < 1 or not 0 < ci < 1:
            raise ValueError("block_len・n_boot は1以上、ci は0〜1")
        self.block_len = block_len
        self.n_boot = n_boot
        self.ci = ci
        self.rng = rng

    def resample_index(self, n: int) -> np.ndarray:
        """
        長さ n の系列から、ブロックをつないで引き直した位置を n_boot 組つくる。

        入力：n — 系列の長さ（週の数）
        出力：形 (n_boot, n) の整数の配列。各行が1回分の引き直しの位置
        """
        length = min(self.block_len, n)
        n_blocks = -(-n // length)  # 切り上げ
        starts = self.rng.integers(0, n - length + 1, size=(self.n_boot, n_blocks))
        idx = (starts[:, :, None] + np.arange(length)).reshape(self.n_boot, -1)
        return idx[:, :n]

    def ratio_interval(self, numer: np.ndarray, denom: np.ndarray) -> tuple[float, float, float]:
        """
        比 sum(numer) / sum(denom) と、その区間（パーセンタイル法）を求める。

        入力：numer — 週ごとの分子（例 アニメの枠の数）、denom — 週ごとの分母（例 全部の枠の数）。
              どちらも時間の順に並んだ同じ長さの配列
        出力：（推定値, 下限, 上限）
        """
        numer, denom = np.asarray(numer, float), np.asarray(denom, float)
        if numer.shape != denom.shape or numer.ndim != 1 or len(numer) == 0:
            raise ValueError("numer と denom は同じ長さの1次元の配列")
        est = numer.sum() / denom.sum()
        idx = self.resample_index(len(numer))
        boot = numer[idx].sum(axis=1) / denom[idx].sum(axis=1)
        a = (1 - self.ci) / 2
        lo, hi = np.quantile(boot, [a, 1 - a])
        return float(est), float(lo), float(hi)
