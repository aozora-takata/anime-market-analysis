"""Q1 の分析が、答えの分かっている小さな例で正しく数えるか。"""
import pandas as pd
import pytest

from anime_market.v2.base import Config
from anime_market.v2.q1_anime_share import Q1AnimeShare


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text(
        "q1_anime_share:\n  category: TV\n  block_weeks: 2\n  n_boot: 200\n  ci: 0.95\n"
        "  regression_exclude: [JP]\n  regions: {東アジア: [JP], 東南アジア: [VN]}\n"
        "  regression_predictors:\n"
        "    log2_gdp_pc: {column: gdp_pc, transform: log2, scale: 1, label: GDP2倍}\n"
        "    internet_10pt: {column: internet_pct, transform: none, scale: 10, label: ネット10pt}\n", encoding="utf-8")
    return Config(p)


def _top10():
    # VN：4週 × TV 2枠。アニメは 1週目に1枠、2週目に1枠 → 2/8 = 0.25。映画の枠は数えない
    # JP：4週 × TV 2枠。毎週アニメ1枠 → 0.5
    rows = []
    weeks = pd.date_range("2024-01-07", periods=4, freq="7D")
    for i, w in enumerate(weeks):
        rows += [("VN", w, "TV", "Anime A" if i < 2 else "Drama X"), ("VN", w, "TV", "Drama Y"),
                 ("VN", w, "Films", "Anime Movie"),
                 ("JP", w, "TV", "Anime A" if i % 2 else "Anime B"), ("JP", w, "TV", "Drama Y")]
    df = pd.DataFrame(rows, columns=["country", "week", "category", "show_title"])
    return df.assign(rank=1, season_title=None, weeks_in_top10=1)


def _labels():
    return pd.DataFrame({"show_title": ["Anime A", "Anime B", "Anime Movie", "Drama X"],
                         "is_anime": [True, True, True, False]})


def test_country_share_counts_tv_slots_only(tmp_path):
    q = Q1AnimeShare(config=_config(tmp_path), output_dir=tmp_path)
    s = q.country_share(_top10(), _labels()).set_index("country")
    assert s.loc["VN", "slots"] == 8 and s.loc["VN", "anime_slots"] == 2
    assert s.loc["VN", "share"] == pytest.approx(0.25)
    assert s.loc["JP", "share"] == pytest.approx(0.5) and s.loc["JP", "lo"] == s.loc["JP", "hi"] == pytest.approx(0.5)
    assert s.loc["VN", "lo"] <= 0.25 <= s.loc["VN", "hi"]
    assert s.loc["JP", "n_anime_titles"] == 2 and s.loc["VN", "n_anime_titles"] == 1
    assert s.loc["VN", "region"] == "東南アジア"
    assert s.index[0] == "JP"  # 割合の大きい順


def test_region_year(tmp_path):
    q = Q1AnimeShare(config=_config(tmp_path), output_dir=tmp_path)
    r = q.region_year(_top10(), _labels()).set_index("region")
    assert r.loc["東南アジア", "year"] == 2024 and r.loc["東南アジア", "share"] == pytest.approx(0.25)


def test_predictors_transform(tmp_path):
    q = Q1AnimeShare(config=_config(tmp_path), output_dir=tmp_path)
    wdi = pd.DataFrame({"country": ["A", "B"], "gdp_pc": [1024.0, None], "internet_pct": [80.0, 50.0]})
    x = q.predictors(wdi)
    assert list(x.index) == ["A"]  # 欠けのある国は除く
    assert x.loc["A", "log2_gdp_pc"] == pytest.approx(10) and x.loc["A", "internet_10pt"] == pytest.approx(8)


def test_regression_excludes_home_and_finds_positive_gdp_effect(tmp_path):
    import numpy as np

    q = Q1AnimeShare(config=_config(tmp_path), output_dir=tmp_path)
    rng = np.random.default_rng(0)
    n = 60
    gdp = 2 ** rng.uniform(9, 16, n)
    net = rng.uniform(30, 99, n)
    p = 1 / (1 + np.exp(-(-6 + 0.3 * np.log2(gdp))))
    slots = np.full(n, 2790)
    share = pd.DataFrame({"country": [f"C{i}" for i in range(n)], "slots": slots, "anime_slots": rng.binomial(slots, p)})
    share = pd.concat([share, pd.DataFrame({"country": ["JP"], "slots": [2790], "anime_slots": [2000]})])
    wdi = pd.DataFrame({"country": list(share["country"]), "gdp_pc": [*gdp, 40000.0], "internet_pct": [*net, 90.0]})
    r = q.regression(share, wdi).set_index("term")
    assert r.loc["log2_gdp_pc", "n_countries"] == n  # 日本は外れる
    assert r.loc["log2_gdp_pc", "or_lo"] < np.exp(0.3) < r.loc["log2_gdp_pc", "or_hi"]
    assert r.loc["log2_gdp_pc", "label"] == "GDP2倍"
