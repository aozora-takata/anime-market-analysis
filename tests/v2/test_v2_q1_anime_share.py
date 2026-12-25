"""Q1 の分析が、答えの分かっている小さな例で正しく数えるか。"""
import pandas as pd
import pytest

from anime_market.v2.base import Config
from anime_market.v2.q1_anime_share import Q1AnimeShare


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text(
        "q1_anime_share:\n  category: TV\n  block_weeks: 2\n  n_boot: 200\n  ci: 0.95\n"
        "  regression_exclude: [JP]\n  regions: {東アジア: [JP], 東南アジア: [VN]}\n", encoding="utf-8")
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
