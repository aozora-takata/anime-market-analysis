"""配信の出し方：滞在に正しく出し方を付け、毎週配信と一挙配信の残り方を比べるか。"""
import numpy as np
import pandas as pd
import pytest

from anime_market.v2.base import Config
from anime_market.v2.q3_release import Q3Release

W = pd.date_range("2024-01-07", periods=8, freq="7D")


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text(
        "q1_anime_share:\n  regions: {東アジア: [JP, TW], 欧州: [FR, DE]}\n"
        "q3_streaming:\n  category: TV\n  km_max_weeks: 6\n  cox_min_spells: 20\n  ci: 0.95\n"
        "q3_release:\n  groups: {other: アニメでない作品, weekly: 毎週配信のアニメ, batch: 一挙配信のアニメ}\n",
        encoding="utf-8")
    return Config(p)


def test_spells_get_release_of_first_season_and_japan_column(tmp_path):
    rows = [(c, W[i], "Filler", "Filler") for c in ["JP", "FR"] for i in range(8)]
    rows += [(c, W[i], "Anime A", "Anime A: S1") for c in ["JP", "FR"] for i in [1, 2]]
    rows += [(c, W[i], "Anime A", "Anime A: S2") for c in ["JP", "FR"] for i in [3]]  # 続けて入る → 同じ滞在、最初は S1
    rows += [("FR", W[i], "Drama", "Drama: S1") for i in [5]]
    rows += [("FR", W[i], "Anime Z", "Anime Z: S1") for i in [5]]  # ラベルの無いシーズン
    top10 = pd.DataFrame(rows, columns=["country", "week", "show_title", "season_title"]).assign(
        category="TV", rank=1, weeks_in_top10=1)
    labels = pd.DataFrame({"show_title": ["Anime A", "Anime Z"], "is_anime": [True, True]})
    release = pd.DataFrame({"show_title": ["Anime A"], "season_title": ["Anime A: S1"], "release": ["batch"],
                            "release_jp": ["weekly"]})
    s = Q3Release(config=_config(tmp_path), output_dir=tmp_path).spells(top10, labels, release)
    s = s.set_index(["country", "show_title"])["group"]
    assert s[("JP", "Anime A")] == "weekly" and s[("FR", "Anime A")] == "batch"  # 日本だけ日本の出し方
    assert s[("FR", "Drama")] == "other" and s[("FR", "Anime Z")] == "unknown"


def _synthetic(seed=0):
    # 抜けやすさ：アニメでない作品 0.5、毎週配信のアニメ 0.25（半分）、一挙配信のアニメ 0.75
    rng = np.random.default_rng(seed)
    rows = []
    for country, region in [("JP", "東アジア"), ("TW", "東アジア"), ("FR", "欧州"), ("DE", "欧州")]:
        for i in range(300):
            group = ["other", "weekly", "batch"][i % 3]
            p = {"other": 0.5, "weekly": 0.25, "batch": 0.75}[group]
            rows.append((country, region, f"{group}{i % 40}", group, rng.geometric(p), 1))
    return pd.DataFrame(rows, columns=["country", "region", "show_title", "group", "weeks", "event"])


def test_cox_orders_groups(tmp_path):
    cox = Q3Release(config=_config(tmp_path), output_dir=tmp_path).cox(_synthetic())
    allr = cox[cox["region"] == "全体"].set_index("term")
    assert allr.loc["weekly", "hr"] < 0.8 and allr.loc["weekly", "hr_hi"] < 1  # 毎週配信は抜けにくい
    assert allr.loc["batch", "hr"] > 1.2 and allr.loc["batch", "hr_lo"] > 1  # 一挙配信は抜けやすい
    assert allr.loc["batch_vs_weekly", "hr"] > 2  # 一挙配信は毎週配信より抜けやすい
    assert set(cox["region"]) == {"全体", "東アジア", "欧州"}


def test_summary_has_groups(tmp_path):
    q = Q3Release(config=_config(tmp_path), output_dir=tmp_path)
    summ, km = q.summary(_synthetic())
    allr = summ[summ["region"] == "全体"].set_index("group")
    assert set(allr.index) == {"other", "weekly", "batch"}
    assert allr.loc["weekly", "surv_4"] > allr.loc["other", "surv_4"] > allr.loc["batch", "surv_4"]
    assert set(km.columns) >= {"region", "group", "label", "t", "surv", "lo", "hi"}
    assert allr.loc["weekly", "label"] == "毎週配信のアニメ"
    assert allr.loc["weekly", "n_spells"] == pytest.approx(400)
