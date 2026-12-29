"""v2 の結果のまとめが、表の数字をそのまま文章に入れるか。"""
import pandas as pd

from anime_market.v2.base import Config
from anime_market.v2.findings import FindingsV2


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text("country_names: {JP: 日本, VN: ベトナム, US: 米国}\n"
                 "q1_anime_share: {block_weeks: 13, n_boot: 2000}\n"
                 "q2_entry: {main_set: forms_a, check_set: forms_b, n_clusters: 2, n_boot: 1000,\n"
                 "  set_labels: {forms_a: 作品A, forms_b: 作品B},\n"
                 "  entry_labels: {anime: アニメ, manga: マンガ, game: ゲーム, goods: グッズ}}\n", encoding="utf-8")
    return Config(p)


def _tables():
    share = pd.DataFrame({"country": ["JP", "VN", "US"], "region": ["東アジア", "東南アジア", "北米"],
                          "weeks": [10, 10, 10], "share": [0.315, 0.126, 0.0032], "lo": [0.27, 0.093, 0.0007],
                          "hi": [0.377, 0.167, 0.0043], "n_anime_titles": [159, 57, 8]})
    region_year = pd.DataFrame({"region": ["東アジア", "東アジア"], "year": [2025, 2026], "share": [0.266, 0.202]})
    regression = pd.DataFrame({"term": ["log2_gdp_pc"], "label": ["1人当たりGDP が2倍"], "odds_ratio": [0.621],
                               "or_lo": [0.435], "or_hi": [0.888], "p": [0.009], "vif": [3.4],
                               "n_countries": [88], "dispersion": [139.6]})
    q2 = {"q2_clusters": pd.DataFrame({"cluster": [1, 2], "type": ["マンガ・アニメ型", "グッズ型"], "n_countries": [2, 1],
                                       "anime": [45.0, 30.0], "manga": [45.0, 30.0], "game": [5.0, 5.0],
                                       "goods": [5.0, 35.0], "countries": ["VN, US", "JP"], "jaccard": [0.96, 0.9]}),
          "q2_cols": pd.DataFrame({"entry": ["anime", "manga", "game", "goods"], "dim1": [-0.2, -0.3, 0.1, 0.6]}),
          "q2_inertia": pd.DataFrame({"dim": ["dim1", "dim2", "dim3"], "share": [0.771, 0.181, 0.048]}),
          "q2_k": pd.DataFrame({"k": [2, 3], "ari_median": [1.0, 0.88], "ari_lo": [0.47, 0.47], "ari_hi": [1.0, 1.0]}),
          "q2_check": pd.DataFrame({"set": ["forms_b"], "n_countries": [54], "ari": [0.785]}),
          "q2_table": pd.DataFrame({"anime": [45, 45, 30], "manga": [45, 45, 30], "game": [5, 5, 5],
                                    "goods": [5, 5, 35]})}
    return {"share": share, "region_year": region_year, "regression": regression, **q2}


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



def test_q2_section_has_numbers_from_tables(tmp_path):
    text = FindingsV2(config=_config(tmp_path)).q2(_tables())
    assert "第1軸（説明割合 77.1%）：右にグッズ、左にマンガ・アニメ" in text
    assert "| マンガ・アニメ型 | 2 | 45.0% | 45.0% | 5.0% | 5.0% | 0.96 | ベトナム、米国 |" in text
    assert "作品Bで同じ手順を回すと" in text and "型の一致は 0.79" in text
    assert "中央値 1.00（0.47〜1.00）" in text
