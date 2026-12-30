"""Q2 の分析が、答えの分かっている小さな例で正しく数え、国を型に分けるか。"""
import numpy as np
import pandas as pd
import pytest

from anime_market.v2.base import Config
from anime_market.v2.q2_entry import Q2Entry

# 国ごとの検索の内訳（anime, manga, game, card, figure）。2か国ずつ同じ型
PROFILES = {"GA": (20, 10, 60, 5, 5), "GB": (22, 8, 58, 6, 6),   # ゲーム型
            "MA": (20, 60, 10, 5, 5), "MB": (18, 62, 10, 6, 4),  # マンガ型
            "QA": (20, 10, 10, 40, 20), "QB": (22, 8, 10, 38, 22)}  # グッズ型
TERMS = ["anime", "manga", "game", "card", "figure"]


def _config(tmp_path, n_clusters=3):
    p = tmp_path / "v2.yaml"
    p.write_text(
        "q2_entry:\n  main_set: forms_a\n  check_set: forms_b\n"
        "  entries: {anime: [anime], manga: [manga], game: [game], goods: [card, figure]}\n"
        "  entry_labels: {anime: アニメ, manga: マンガ, game: ゲーム, goods: グッズ}\n"
        f"  n_boot: 50\n  ci: 0.95\n  k_candidates: [2, 3]\n  n_clusters: {n_clusters}\n  name_lift: 1.1\n", encoding="utf-8")
    return Config(p)


def _trends():
    # 3回の取得。回ごとに ±1 の揺れを入れる。XX は1回だけ空欄なので使わない
    rows = []
    for s in ["forms_a", "forms_b"]:
        for w, shift in zip(["w1", "w2", "w3"], [0, 1, -1], strict=True):
            for c, prof in {**PROFILES, "XX": (20, 20, 20, 20, 20)}.items():
                for t, v in zip(TERMS, prof, strict=True):
                    value = np.nan if (c == "XX" and w == "w2" and t == "card") else v + (shift if t == "anime" else 0)
                    rows.append((s, w, c, t, value))
    return pd.DataFrame(rows, columns=["set", "window", "country", "term", "value"])


def test_entry_table_merges_goods_and_drops_incomplete(tmp_path):
    q = Q2Entry(config=_config(tmp_path), output_dir=tmp_path)
    t = q.entry_table(_trends(), "forms_a")
    assert "XX" not in t.index  # 15回（ここでは3回）そろっていない国は使わない
    assert list(t.columns) == ["anime", "manga", "game", "goods", "n_windows"]
    assert t.loc["GA", "goods"] == 10  # カード＋フィギュア
    assert t.loc["GA", "anime"] == pytest.approx(20)  # 3回の平均（0, +1, -1）
    assert (t["n_windows"] == 3).all()


def test_clusters_recover_types(tmp_path):
    q = Q2Entry(config=_config(tmp_path), output_dir=tmp_path)
    out = q.compute({"trends": _trends()})
    rows = out["rows"].set_index("country")
    assert rows.loc["GA", "cluster"] == rows.loc["GB", "cluster"]
    assert rows.loc["MA", "cluster"] == rows.loc["MB", "cluster"]
    assert rows.loc["QA", "cluster"] == rows.loc["QB", "cluster"]
    assert rows["cluster"].nunique() == 3
    types = out["clusters"].set_index("cluster")["type"]
    assert types[rows.loc["GA", "cluster"]] == "ゲーム型"
    assert types[rows.loc["MA", "cluster"]] == "マンガ型"
    assert types[rows.loc["QA", "cluster"]] == "グッズ型"


def test_outputs_and_check(tmp_path):
    q = Q2Entry(config=_config(tmp_path), output_dir=tmp_path)
    out = q.compute({"trends": _trends()})
    assert set(out) == {"table", "rows", "cols", "contrib", "inertia", "clusters", "k_stability", "check", "linkage"}
    assert out["contrib"].groupby("dim")["contrib"].sum().to_numpy() == pytest.approx([1.0, 1.0])
    assert out["check"]["ari"].iloc[0] == pytest.approx(1.0)  # 確認用の作品も同じ型
    assert out["inertia"]["share"].sum() == pytest.approx(1.0)
    assert (out["rows"]["dim1_lo"] <= out["rows"]["dim1"]).all() and (out["rows"]["dim1"] <= out["rows"]["dim1_hi"]).all()
    assert out["k_stability"]["k"].tolist() == [2, 3]
    assert (out["clusters"]["jaccard"] > 0.75).all()  # 分かれ方がはっきりした例なので安定


def test_same_seed_same_result(tmp_path):
    a = Q2Entry(config=_config(tmp_path), output_dir=tmp_path).compute({"trends": _trends()})
    b = Q2Entry(config=_config(tmp_path), output_dir=tmp_path).compute({"trends": _trends()})
    pd.testing.assert_frame_equal(a["rows"], b["rows"])


def test_type_names_join_entries_and_mark_duplicates(tmp_path):
    q = Q2Entry(config=_config(tmp_path), output_dir=tmp_path)
    table = pd.DataFrame({"anime": [45, 45, 30, 30, 25], "manga": [45, 45, 30, 30, 25], "game": [5, 5, 10, 10, 10],
                          "goods": [5, 5, 30, 30, 40]}, index=list("ABCDE"))
    # A・B はアニメとマンガが平均より多い。C・D と E はどちらもグッズが先頭 → グッズの割合で（中）（強）
    types = q.name_types(table, pd.Series([1, 1, 2, 2, 3], index=list("ABCDE"))).set_index("cluster")["type"]
    assert types[1] in {"アニメ・マンガ型", "マンガ・アニメ型"}
    assert types[2].endswith("（中）") and types[3].endswith("（強）")
    assert types[2].startswith("グッズ") and types[3].startswith("グッズ")
