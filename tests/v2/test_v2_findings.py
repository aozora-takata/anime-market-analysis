"""v2 の結果のまとめが、表の数字をそのまま文章に入れるか。"""
import pandas as pd

from anime_market.v2.base import Config
from anime_market.v2.findings import FindingsV2, p_text, signed


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text("country_names: {JP: 日本, VN: ベトナム, US: 米国}\n"
                 "q1_anime_share: {block_weeks: 13, n_boot: 2000}\n"
                 "q2_entry: {main_set: forms_a, check_set: forms_b, n_clusters: 2, n_boot: 1000,\n"
                 "  set_labels: {forms_a: 作品A, forms_b: 作品B},\n"
                 "  entry_labels: {anime: アニメ, manga: マンガ, game: ゲーム, goods: グッズ}}\n"
                 "q3_theatrical: {films: {f1: 作品1}, pre: 12, windows: {w0_3: [0, 3], w4_12: [4, 12]}}\n",
                 encoding="utf-8")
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
    q3 = {"q3_bins": pd.DataFrame({"film": ["all", "all", "f1", "f1"], "window": ["w0_3", "w4_12"] * 2,
                                   "coef": [0.54, 0.05, 0.54, 0.05], "pct": [71.4, 4.7, 71.4, 4.7],
                                   "pct_lo": [44.5, -7.4, 44.5, -7.4], "pct_hi": [103.4, 18.5, 103.4, 18.5],
                                   "p_perm": [0.001, 0.231, None, None], "n_events": [53, 53, 53, 53]}),
          "q3_weekly": pd.DataFrame({"film": ["f1"] * 3, "e": [-1, 0, 1], "pct": [37.1, 141.1, 112.5],
                                     "pct_lo": [16.3, 92.3, 69.2], "pct_hi": [61.6, 202.4, 166.8]}),
          "q3_perm": pd.DataFrame({"draw": [0, 1, 0, 1], "window": ["w0_3", "w0_3", "w4_12", "w4_12"],
                                   "coef": [0.1, 0.6, 0.0, 0.1]}),
          "q3_summary": pd.DataFrame({"region": ["全体", "全体", "北米", "北米"], "is_anime": [True, False, True, False],
                                      "n_spells": [2740, 77452, 13, 2020], "surv_4": [0.145, 0.162, 0.0, 0.102]}),
          "q3_cox": pd.DataFrame({"region": ["全体"], "hr": [1.321], "hr_lo": [1.107], "hr_hi": [1.575], "p": [0.002],
                                  "n_spells": [80192], "n_anime": [2740]}),
          "q3r_summary": pd.DataFrame({"region": ["全体"] * 3 + ["北米"] * 3, "group": ["other", "weekly", "batch"] * 2,
                                       "n_spells": [77497, 1245, 1105, 2020, 5, 8],
                                       "surv_4": [0.162, 0.302, 0.012, 0.102, 0.0, 0.0]}),
          "q3r_cox": pd.DataFrame({"region": ["全体"] * 3, "term": ["weekly", "batch", "batch_vs_weekly"],
                                   "hr": [0.839, 2.283, 2.720], "hr_lo": [0.718, 1.909, 2.143],
                                   "hr_hi": [0.980, 2.730, 3.453], "p": [0.027, 1e-19, 2e-16]}),
          "q3r_groups": pd.DataFrame({"group": ["batch", "other", "unknown", "weekly"],
                                      "n_spells": [1105, 77497, 345, 1245], "n_titles": [54, 3412, 138, 51]})}
    return {"share": share, "region_year": region_year, "regression": regression, **q2, **q3}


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



def test_q3_section_has_numbers_from_tables(tmp_path):
    text = FindingsV2(config=_config(tmp_path)).q3(_tables())
    assert "| 0〜3週 | +71%（+44〜+103%） | +71%（+44〜+103%） |" in text  # 作品ごと → まとめた値（参考）
    assert "（参考）3作品まとめて" in text and "作品1に引っぱられる" in text
    assert "参考（主張には使わない）" in text and "2回のうち公開〜3週の効果が実際以上になったのは1回" in text
    assert "作品1：いちばん高いのは公開から0週目（+141%）。公開の前の週は +37%（+16〜+62%）" in text
    assert "ハザード比 1.32（1.11〜1.57、p = 0.002）" in text
    assert "| 北米 | 13 | 0.0% | 10.2% | —（滞在が少ない） | — |" in text



def test_q3_release_section_has_numbers_from_tables(tmp_path):
    text = FindingsV2(config=_config(tmp_path)).q3_release(_tables())
    assert "毎週配信のアニメ 51作品・一挙配信のアニメ 54作品" in text and "345（138作品）は使わない" in text
    assert "毎週配信のアニメの 2.72倍 抜けやすい（2.14〜3.45、p < 0.001）" in text
    assert "| 全体 | 1,245／1,105 | 30.2%／1.2%／16.2% | 0.84（0.72〜0.98） | 2.28（1.91〜2.73） | 2.72（2.14〜3.45） |" in text
    assert "| 北米 | 5／8 | 0.0%／0.0%／10.2% | — | — | — |" in text
    assert "違いがある」にとどめる" in text  # 因果とまでは言わない


def test_signed_and_p_text():
    assert signed(-0.3) == "±0" and signed(71.4) == "+71" and signed(-4.2) == "-4"
    assert p_text(0.0004) == "< 0.001" and p_text(0.012) == "0.012" and p_text(0.012, eq=True) == "= 0.012"
