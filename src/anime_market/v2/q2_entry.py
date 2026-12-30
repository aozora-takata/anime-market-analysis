"""Q2 国によって、作品の入口（アニメ・マンガ・ゲーム・グッズ）は違うか（#3）。

Google トレンドの検索の内訳を、国 × 入口の表にし、コレスポンデンス分析で地図にする。
国はウォード法で型に分け、15回の取得を引き直すブートストラップで、地図と型の安定性を確かめる。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .. import paths
from .base import Analysis, Config
from .loaders import TrendsShiftLoader
from .stats import CorrespondenceAnalysis, WardClustering, adjusted_rand, cluster_jaccard


class Q2Entry(Analysis):
    """
    国 × 入口の検索の割合から、国と入口を同じ平面に置いた地図と、国の型を作る。

    入力：config — v2 の設定（節 q2_entry）、output_dir — 結果の表を書くフォルダ
    出力：run() で q2_entry_<表の名前>.csv を書く（表は compute() を参照）
    """

    name = "q2_entry"

    def __init__(self, config: Config | None = None, output_dir: Path = paths.TABLES) -> None:
        """
        設定を読む。

        入力：config — v2 の設定（省略時は config/v2.yaml）、output_dir — 結果の表のフォルダ
        出力：なし
        """
        super().__init__(output_dir=output_dir)
        self.cfg = (config or Config()).section("q2_entry")
        self.entries: list[str] = list(self.cfg["entries"])

    def load(self) -> dict[str, pd.DataFrame]:
        """
        Google トレンドの15回の取得を読む。

        入力：なし
        出力：{"trends": 列 set, window, country, term, value の表}
        """
        return {"trends": TrendsShiftLoader().load()}

    def window_tables(self, trends: pd.DataFrame, set_name: str) -> dict[str, pd.DataFrame]:
        """
        1つの作品について、取得の回ごとに国 × 入口の表を作る。
        どの回でも5つの語がすべてそろった国だけを使う（空欄＝データ不足は埋めない）。

        入力：trends — TrendsShiftLoader の表、set_name — 作品のセットの名前（例 "forms_one_piece"）
        出力：取得の回（window）→ 表（index が country、列が入口。値は語の値の合計）の辞書
        """
        d = trends[trends["set"] == set_name]
        if d.empty:
            raise ValueError(f"セット {set_name} がデータにありません")
        terms = [t for ts in self.cfg["entries"].values() for t in ts]
        wide = d[d["term"].isin(terms)].pivot_table(index=["window", "country"], columns="term", values="value",
                                                   dropna=False)
        complete = wide.reindex(columns=terms).notna().all(axis=1).groupby("country").all()
        keep = sorted(complete[complete].index)
        out = {}
        for w, g in wide.groupby(level="window"):
            g = g.droplevel("window").reindex(keep)
            out[w] = pd.DataFrame({e: g[ts].sum(axis=1) for e, ts in self.cfg["entries"].items()})
        return out

    def entry_table(self, trends: pd.DataFrame, set_name: str) -> pd.DataFrame:
        """
        国 × 入口の表（取得の回の平均）を作る。

        入力：trends — TrendsShiftLoader の表、set_name — 作品のセットの名前
        出力：index が country、列 anime, manga, game, goods（回の平均。国の中の合計がほぼ100）と n_windows の表
        """
        tables = self.window_tables(trends, set_name)
        mean = sum(tables.values()) / len(tables)
        return mean.assign(n_windows=len(tables))

    def name_types(self, table: pd.DataFrame, clusters: pd.Series) -> pd.DataFrame:
        """
        型ごとの入口の平均の割合を求め、型に名前を付ける。全体の平均より設定の倍率（1.1＝1割）以上多い入口を、
        多い順に並べる（例「アニメ・マンガ型」）。どれも届かなければ最も多い入口だけを使う。
        同じ名前の型が2つあれば、先頭の入口の割合が低い方に（中）、高い方に（強）を付ける。

        入力：table — entry_table() の表、clusters — index が country の型の番号
        出力：列 cluster, type, n_countries, anime, manga, game, goods（型の平均の割合 %）, countries の表
        """
        share = table[self.entries].div(table[self.entries].sum(axis=1), axis=0) * 100
        prof = share.groupby(clusters).mean()
        lift = prof / share.mean()
        labels = self.cfg["entry_labels"]
        heads, names = {}, {}
        for g, row in lift.iterrows():
            row = row.sort_values(ascending=False)
            picked = list(row[row >= self.cfg["name_lift"]].index) or [row.index[0]]
            heads[g] = picked[0]
            names[g] = "・".join(labels[e] for e in picked) + "型"
        names = pd.Series(names)
        for _, same in names.groupby(names):
            if len(same) == 2:
                lo, hi = sorted(same.index, key=lambda g: prof.loc[g, heads[g]])
                names[lo], names[hi] = names[lo] + "（中）", names[hi] + "（強）"
            elif len(same) > 2:
                names[same.index] = [f"{n}{i + 1}" for i, n in enumerate(same)]
        members = clusters.groupby(clusters).apply(lambda s: ", ".join(sorted(s.index)))
        out = prof.assign(type=names, n_countries=clusters.value_counts(), countries=members)
        return out.rename_axis("cluster").reset_index()[["cluster", "type", "n_countries", *self.entries, "countries"]]

    def bootstrap(self, tables: dict[str, pd.DataFrame], ca: CorrespondenceAnalysis,
                  ward: WardClustering) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
        """
        取得の回を引き直して平均の表を作り直し、地図の点の区間と、型の安定性を求める。

        入力：tables — window_tables() の辞書、ca — 元の表のコレスポンデンス分析、ward — 元の表のウォード法
        出力：(点の区間の表〈index が country、列 dim1_lo, dim1_hi, dim2_lo, dim2_hi〉,
               型の数ごとの安定性の表〈列 k, ari_median, ari_lo, ari_hi〉,
               型ごとのジャカード係数の平均〈設定の型の数の型の番号順〉)
        """
        rng = self.rng()
        stack = np.stack([t[self.entries].to_numpy() for t in tables.values()])
        index = next(iter(tables.values())).index
        alpha = (1 - self.cfg["ci"]) / 2
        ks, k_main = self.cfg["k_candidates"], self.cfg["n_clusters"]
        base = {k: ward.cut(k).to_numpy() for k in set(ks) | {k_main}}
        dims, aris, jac = [], {k: [] for k in ks}, []
        for _ in range(self.cfg["n_boot"]):
            pick = rng.integers(0, len(stack), len(stack))
            t = pd.DataFrame(stack[pick].mean(axis=0), index=index, columns=self.entries)
            b = CorrespondenceAnalysis().fit(t)
            # 軸の向きを元にそろえる（列の点の向きが元と逆なら裏返す）
            flip = np.sign((b.col_coords * ca.col_coords).sum()).replace(0, 1)
            coords = b.row_coords * flip
            dims.append(coords[["dim1", "dim2"]].to_numpy())
            bw = WardClustering().fit(coords)
            for k in ks:
                aris[k].append(adjusted_rand(base[k], bw.cut(k).to_numpy()))
            jac.append(cluster_jaccard(base[k_main], bw.cut(k_main).to_numpy()))
        d = np.stack(dims)
        q = np.quantile(d, [alpha, 1 - alpha], axis=0)
        ci = pd.DataFrame({"dim1_lo": q[0, :, 0], "dim1_hi": q[1, :, 0], "dim2_lo": q[0, :, 1],
                           "dim2_hi": q[1, :, 1]}, index=index)
        stab = pd.DataFrame([(k, np.median(a), *np.quantile(a, [alpha, 1 - alpha])) for k, a in aris.items()],
                            columns=["k", "ari_median", "ari_lo", "ari_hi"])
        return ci, stab, np.mean(jac, axis=0)

    def check(self, trends: pd.DataFrame, main_clusters: pd.Series) -> pd.DataFrame:
        """
        確認用の作品でも同じ手順で型に分け、両方にそろった国で、型がどれだけ一致するかを求める。

        入力：trends — TrendsShiftLoader の表、main_clusters — 本分析の型（index が country）
        出力：列 set, n_countries, ari の1行の表
        """
        t = self.entry_table(trends, self.cfg["check_set"])
        common = sorted(set(t.index) & set(main_clusters.index))
        t = t.loc[common, self.entries]
        coords = CorrespondenceAnalysis().fit(t).row_coords
        labels = WardClustering().fit(coords).cut(self.cfg["n_clusters"])
        ari = adjusted_rand(main_clusters[common].to_numpy(), labels.to_numpy())
        return pd.DataFrame({"set": [self.cfg["check_set"]], "n_countries": [len(common)], "ari": [ari]})

    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        国 × 入口の表を地図にし、国を型に分け、ブートストラップと確認用の作品で安定性を確かめる。

        入力：data — {"trends": TrendsShiftLoader の表}
        出力：{"table": 国 × 入口の平均（列 country, anime, manga, game, goods, n_windows）,
               "rows": 国の点（列 country, dim1, dim1_lo, dim1_hi, dim2, dim2_lo, dim2_hi, cluster, type）,
               "cols": 入口の点（列 entry, label, dim1, dim2）,
               "contrib": 軸を作っている入口の割合（列 dim, entry, label, contrib, coord。contrib は軸ごとに合計1）,
               "inertia": 軸ごとの説明割合（列 dim, eigenvalue, share）,
               "clusters": 型（name_types() の表に列 jaccard を足したもの）,
               "k_stability": 型の数ごとの安定性（列 k, ari_median, ari_lo, ari_hi）,
               "check": 確認用の作品との一致（列 set, n_countries, ari）,
               "linkage": 樹形図の結合（列 left, right, height, size。点の番号は rows の行の順）}
        """
        trends = data["trends"]
        tables = self.window_tables(trends, self.cfg["main_set"])
        table = self.entry_table(trends, self.cfg["main_set"])
        ca = CorrespondenceAnalysis().fit(table[self.entries])
        ward = WardClustering().fit(ca.row_coords)
        clusters = ward.cut(self.cfg["n_clusters"])
        ci, stab, jac = self.bootstrap(tables, ca, ward)
        types = self.name_types(table, clusters)
        types["jaccard"] = jac
        rows = ca.row_coords[["dim1", "dim2"]].join(ci).assign(cluster=clusters)
        rows["type"] = rows["cluster"].map(types.set_index("cluster")["type"])
        rows = rows.rename_axis("country").reset_index()[
            ["country", "dim1", "dim1_lo", "dim1_hi", "dim2", "dim2_lo", "dim2_hi", "cluster", "type"]]
        cols = ca.col_coords[["dim1", "dim2"]].rename_axis("entry").reset_index()
        cols.insert(1, "label", cols["entry"].map(self.cfg["entry_labels"]))
        contrib = (ca.col_contrib[["dim1", "dim2"]].rename_axis("entry").reset_index()
                   .melt(id_vars="entry", var_name="dim", value_name="contrib"))
        coord = ca.col_coords[["dim1", "dim2"]].rename_axis("entry").reset_index().melt(
            id_vars="entry", var_name="dim", value_name="coord")
        contrib = contrib.merge(coord, on=["entry", "dim"])
        contrib.insert(2, "label", contrib["entry"].map(self.cfg["entry_labels"]))
        contrib = contrib[["dim", "entry", "label", "contrib", "coord"]]
        inertia = pd.DataFrame({"dim": ca.row_coords.columns, "eigenvalue": ca.eigenvalues,
                                "share": ca.inertia_share})
        link = pd.DataFrame(ward.linkage, columns=["left", "right", "height", "size"])
        return {"table": table.rename_axis("country").reset_index(), "rows": rows, "cols": cols,
                "contrib": contrib, "inertia": inertia, "clusters": types, "k_stability": stab,
                "check": self.check(trends, clusters), "linkage": link}


if __name__ == "__main__":
    for path in Q2Entry().run().values():
        print(f"written: {path}")  # コマンドとして実行したときの表示だけ
