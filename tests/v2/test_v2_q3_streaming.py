"""Q3 配信：Top10 の「滞在」を正しく数え、残る確率と比べ方を正しく求めるか。"""
import numpy as np
import pandas as pd
import pytest

from anime_market.v2.base import Config
from anime_market.v2.q3_streaming import Q3Streaming

W = pd.date_range("2024-01-07", periods=10, freq="7D")


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text(
        "q1_anime_share:\n  regions: {東アジア: [JP, TW], 欧州: [FR]}\n"
        "q3_streaming:\n  category: TV\n  km_max_weeks: 5\n  cox_min_spells: 20\n  ci: 0.95\n", encoding="utf-8")
    return Config(p)


def _top10(rows):
    df = pd.DataFrame(rows, columns=["country", "week", "show_title"])
    return df.assign(category="TV", rank=1, season_title=None, weeks_in_top10=1)


def test_spells_split_runs_and_censor(tmp_path):
    rows = [("JP", W[i], "Filler") for i in range(10)]  # データの最初から最後まで → 左も右も切れている
    rows += [("JP", W[i], "Anime A") for i in [1, 2, 3, 6, 7, 9]]  # 3週・2週・1週（最後の週まで → 打ち切り）
    rows += [("JP", W[i], "Drama B") for i in [0, 1]]  # 最初の週から → 始まりが分からないので使わない
    q = Q3Streaming(config=_config(tmp_path), output_dir=tmp_path)
    labels = pd.DataFrame({"show_title": ["Anime A"], "is_anime": [True]})
    s = q.spells(_top10(rows), labels)
    a = s[s["show_title"] == "Anime A"].sort_values("start")
    assert a["weeks"].tolist() == [3, 2, 1]
    assert a["event"].tolist() == [1, 1, 0]  # 最後の滞在はデータの最後の週まで続く → 抜けたか分からない
    assert a["is_anime"].all() and (a["region"] == "東アジア").all()
    assert "Drama B" not in s["show_title"].tolist() and "Filler" not in s["show_title"].tolist()


def test_km_simple(tmp_path):
    q = Q3Streaming(config=_config(tmp_path), output_dir=tmp_path)
    km = q.km_curve(pd.Series([1, 2, 3, 4]), pd.Series([1, 1, 1, 1]))
    surv = km.set_index("t")["surv"]
    assert surv[0] == 1.0 and surv[1] == pytest.approx(0.75) and surv[2] == pytest.approx(0.5)
    assert surv[5] == pytest.approx(0.0)


def _synthetic_spells(seed=0):
    # アニメは抜けやすさが半分（ハザード比 0.5）の幾何分布。国ごとに抜けやすさが違う（層で吸収する）
    rng = np.random.default_rng(seed)
    rows = []
    for country, region, base in [("JP", "東アジア", 0.4), ("TW", "東アジア", 0.6), ("FR", "欧州", 0.5)]:
        for i in range(400):
            anime = i % 2 == 0
            p = base * (0.5 if anime else 1.0)
            rows.append((country, region, f"t{i % 50}", anime, rng.geometric(p), 1))
    return pd.DataFrame(rows, columns=["country", "region", "show_title", "is_anime", "weeks", "event"])


def test_cox_finds_anime_stays_longer(tmp_path):
    q = Q3Streaming(config=_config(tmp_path), output_dir=tmp_path)
    cox = q.cox(_synthetic_spells()).set_index("region")
    assert cox.loc["全体", "hr"] < 0.75 and cox.loc["全体", "hr_hi"] < 1  # アニメは抜けにくい
    assert cox.loc["全体", "n_spells"] == 1200 and cox.loc["全体", "n_anime"] == 600


def test_compute_outputs(tmp_path):
    rows = []
    for c in ["JP", "FR"]:
        rows += [(c, W[i], "Filler") for i in range(10)]
        rows += [(c, W[i], "Anime A") for i in [2, 3, 4]] + [(c, W[i], "Drama B") for i in [3]]
        rows += [(c, W[i], "Anime C") for i in [5]] + [(c, W[i], "Drama D") for i in [6, 7]]
    labels = pd.DataFrame({"show_title": ["Anime A", "Anime C"], "is_anime": [True, True]})
    q = Q3Streaming(config=_config(tmp_path), output_dir=tmp_path)
    out = q.compute({"top10": _top10(rows), "labels": labels})
    assert set(out) == {"spells_summary", "km", "cox"}
    summ = out["spells_summary"].set_index(["region", "is_anime"])
    assert summ.loc[("全体", True), "n_spells"] == 4
    assert summ.loc[("全体", False), "median_weeks"] == 1  # 残る確率が 0.5 以下になる最初の週（1週・1週・2週・2週）
