"""v2 の統計の部品。分析のクラスから使う。"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.special import comb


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


class CorrespondenceAnalysis:
    """
    分割表（行 × 列）のコレスポンデンス分析（数量化Ⅲ類）。行と列を同じ平面に置き、
    割合の似た行どうし・その行で多い列が近くに並ぶ地図を作る。

    入力：なし（fit() に表を渡す）
    出力：fit() のあと、row_coords・col_coords（主座標）、eigenvalues（各軸の固有値＝慣性）、inertia_share（各軸の説明割合）、
          col_contrib（各軸を作っている列の割合＝寄与率。軸ごとに合計1）
    """

    def fit(self, table: pd.DataFrame) -> CorrespondenceAnalysis:
        """
        標準化した残差の特異値分解で、行と列の主座標を求める。

        入力：table — 行 × 列の、0以上の数の表（行の名前と列の名前を軸の点の名前に使う）
        出力：自分自身（row_coords, col_coords, eigenvalues, inertia_share, col_contrib を持つ）。行か列の合計が0なら ValueError
        """
        n = table.to_numpy(dtype=float)
        if (n < 0).any() or (n.sum(axis=1) == 0).any() or (n.sum(axis=0) == 0).any():
            raise ValueError("表は0以上で、どの行・列も合計が0より大きいこと")
        p = n / n.sum()
        r, c = p.sum(axis=1), p.sum(axis=0)
        s = (p - np.outer(r, c)) / np.sqrt(np.outer(r, c))
        u, sv, vt = np.linalg.svd(s, full_matrices=False)
        k = min(n.shape) - 1
        u, sv, v = u[:, :k], sv[:k], vt[:k].T
        # 符号をそろえる：各軸で、列の座標の絶対値が最も大きい点を正にする（同じ入力なら同じ向き）
        sign = np.sign(v[np.abs(v).argmax(axis=0), range(k)])
        u, v = u * sign, v * sign
        dims = [f"dim{i + 1}" for i in range(k)]
        self.row_coords = pd.DataFrame(u * sv / np.sqrt(r)[:, None], index=table.index, columns=dims)
        self.col_coords = pd.DataFrame(v * sv / np.sqrt(c)[:, None], index=table.columns, columns=dims)
        self.eigenvalues = sv**2
        self.inertia_share = self.eigenvalues / self.eigenvalues.sum()
        # 寄与率：列の重み × 座標の2乗 ÷ 固有値（その軸の広がりのうち、その列が作る割合）
        self.col_contrib = self.col_coords.pow(2).mul(c, axis=0) / self.eigenvalues
        return self


class WardClustering:
    """
    点（例：コレスポンデンス分析の行の座標）を、ウォード法の階層クラスター分析でまとめる。

    入力：なし（fit() に座標の表を渡す）
    出力：fit() のあと、linkage（scipy の結合の表）と、cut() で型の番号
    """

    def fit(self, coords: pd.DataFrame) -> WardClustering:
        """
        ユークリッド距離のウォード法で、点を順にまとめていく。

        入力：coords — 行が点、列が座標の表
        出力：自分自身（linkage と index を持つ）
        """
        self.index = coords.index
        self.linkage = linkage(coords.to_numpy(dtype=float), method="ward")
        return self

    def cut(self, k: int) -> pd.Series:
        """
        樹形図を、型が k 個になる高さで切る。

        入力：k — 型の数
        出力：index が点の名前、値が型の番号（1〜k）の Series
        """
        return pd.Series(fcluster(self.linkage, t=k, criterion="maxclust"), index=self.index, name="cluster")


def adjusted_rand(a: np.ndarray, b: np.ndarray) -> float:
    """
    2つの分け方がどれだけ一致するか（調整済みランド指数）。番号の付け方は問わない。

    入力：a, b — 同じ点の並びに付けた型の番号
    出力：1＝完全に一致、0 前後＝偶然と同じ程度
    """
    table = pd.crosstab(np.asarray(a), np.asarray(b)).to_numpy()
    sum_ij = comb(table, 2).sum()
    sum_a, sum_b = comb(table.sum(axis=1), 2).sum(), comb(table.sum(axis=0), 2).sum()
    expected = sum_a * sum_b / comb(table.sum(), 2)
    top = (sum_a + sum_b) / 2
    return 1.0 if top == expected else float((sum_ij - expected) / (top - expected))


def cluster_jaccard(original: np.ndarray, other: np.ndarray) -> np.ndarray:
    """
    元の型それぞれが、もう1つの分け方の中でどれだけ同じまとまりのまま残るか（型ごとのジャカード係数の最大値）。

    入力：original — 元の型の番号、other — 同じ点に付けた別の分け方の番号
    出力：元の型の番号の小さい順に並べた、0〜1 の値の配列（1＝そのまま残る）
    """
    original, other = np.asarray(original), np.asarray(other)
    out = []
    for g in np.unique(original):
        a = original == g
        out.append(max((a & (other == h)).sum() / (a | (other == h)).sum() for h in np.unique(other)))
    return np.array(out)
