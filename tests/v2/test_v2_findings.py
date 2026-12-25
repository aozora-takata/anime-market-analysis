"""v2 の結果のまとめが、表の数字をそのまま文章に入れるか。"""
import pandas as pd

from anime_market.v2.base import Config
from anime_market.v2.findings import FindingsV2


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text("country_names: {JP: 日本, VN: ベトナム, US: 米国}\n"
                 "q1_anime_share: {block_weeks: 13, n_boot: 2000}\n", encoding="utf-8")
    return Config(p)


def _tables():
    share = pd.DataFrame({"country": ["JP", "VN", "US"], "region": ["東アジア", "東南アジア", "北米"],
                          "weeks": [10, 10, 10], "share": [0.315, 0.126, 0.0032], "lo": [0.27, 0.093, 0.0007],
                          "hi": [0.377, 0.167, 0.0043], "n_anime_titles": [159, 57, 8]})
    region_year = pd.DataFrame({"region": ["東アジア", "東アジア"], "year": [2025, 2026], "share": [0.266, 0.202]})
    regression = pd.DataFrame({"term": ["log2_gdp_pc"], "label": ["1人当たりGDP が2倍"], "odds_ratio": [0.621],
                               "or_lo": [0.435], "or_hi": [0.888], "p": [0.009], "vif": [3.4],
                               "n_countries": [88], "dispersion": [139.6]})
    return {"share": share, "region_year": region_year, "regression": regression}


def test_q1_section_has_numbers_from_tables(tmp_path):
    text = FindingsV2(config=_config(tmp_path)).q1(_tables())
    assert "| 日本 | 31.5%（27.0〜37.7%） | 159 |" in text
    assert "| 米国 | 0.32%（0.07〜0.43%） | 8 |" in text  # 1% 未満は小数2桁まで
    assert "0.62（0.43〜0.89）" in text and "p = 0.009" in text
    assert "| 東アジア | 26.6% | 20.2% |" in text
    assert "13週ずつ" in text and "2000回" in text  # 設定から入る
    assert "傾向がある」にとどめる" in text  # 回帰の読み方の限界を書く


def test_build_has_header_and_note(tmp_path):
    text = FindingsV2(config=_config(tmp_path)).build(_tables())
    assert text.startswith("# v2 分析結果")
    assert "手で書き換えない" in text
