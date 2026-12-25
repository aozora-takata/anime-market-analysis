"""v2 の統計の部品。分析のクラスから使う。"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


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


class QuasiBinomialLogit:
    """
    割合（成功の数 ÷ 試行の数）を、説明変数にロジスティック回帰する（二項 GLM）。
    ばらつきが二項分布より大きい分は、ピアソンのカイ2乗で推定した分散の倍率（dispersion）で
    標準誤差を広げる（準二項）。

    入力：ci — 区間の幅（例 0.95）
    出力：fit() で、説明変数ごとの係数・オッズ比・区間・p 値・VIF の表を返す
    """

    def __init__(self, ci: float) -> None:
        """
        区間の幅を決める。

        入力：ci — 区間の幅（0〜1）
        出力：なし
        """
        self.ci = ci
        self.dispersion: float | None = None
        self.n_obs: int | None = None

    @staticmethod
    def vif(x: pd.DataFrame) -> pd.Series:
        """
        説明変数ごとの VIF（ほかの説明変数でどれだけ説明できてしまうか。10を超えると多重共線性を疑う）。

        入力：x — 説明変数の表（定数項を含めない）
        出力：説明変数の名前 → VIF の Series（説明変数が1つなら 1）
        """
        if x.shape[1] < 2:
            return pd.Series(1.0, index=x.columns)
        corr_inv = np.linalg.inv(np.corrcoef(x.to_numpy(float), rowvar=False))
        return pd.Series(np.diag(corr_inv), index=x.columns)

    def fit(self, successes: pd.Series, trials: pd.Series, x: pd.DataFrame) -> pd.DataFrame:
        """
        準二項のロジスティック回帰を当てはめる。

        入力：successes — 成功の数（例 アニメの枠の数）、trials — 試行の数（例 全部の枠の数）、
              x — 説明変数の表（定数項は中で足す）。行はそろえておく
        出力：列 term, coef, se, odds_ratio, or_lo, or_hi, p, vif の表（定数項は除く）。
              self.dispersion（分散の倍率）と self.n_obs（国の数）も入る
        """
        # 割合と重み（試行の数）で渡す。成功・失敗の2列で渡すと、ピアソンのカイ2乗に試行の数の重みが入らず、
        # 分散の倍率が試行の数の分だけ小さく出る（statsmodels の仕様）
        trials_arr = trials.to_numpy(float)
        endog = successes.to_numpy(float) / trials_arr
        exog = sm.add_constant(x.astype(float), has_constant="add")
        res = sm.GLM(endog, exog, family=sm.families.Binomial(), var_weights=trials_arr).fit(scale="X2")
        self.dispersion = float(res.scale)
        self.n_obs = int(res.nobs)
        z = stats.norm.ppf(0.5 + self.ci / 2)
        out = pd.DataFrame({"term": res.params.index, "coef": res.params.to_numpy(), "se": res.bse.to_numpy(),
                            "p": res.pvalues.to_numpy()})
        out = out[out["term"] != "const"].reset_index(drop=True)
        out["odds_ratio"] = np.exp(out["coef"])
        out["or_lo"] = np.exp(out["coef"] - z * out["se"])
        out["or_hi"] = np.exp(out["coef"] + z * out["se"])
        out["vif"] = out["term"].map(self.vif(x))
        return out[["term", "coef", "se", "odds_ratio", "or_lo", "or_hi", "p", "vif"]]
