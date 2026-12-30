"""v2 のテストで共通に使う、小さな設定と結果の表。"""
import pandas as pd
import pytest

from anime_market.v2.base import Config


@pytest.fixture
def v2_config(tmp_path):
    """findings・仮スライドのテストで使う、小さな v2 の設定。"""
    p = tmp_path / "v2.yaml"
    p.write_text("country_names: {JP: 日本, VN: ベトナム, US: 米国}\n"
                 "q1_anime_share: {block_weeks: 13, n_boot: 2000}\n"
                 "q2_entry: {main_set: forms_a, check_set: forms_b, n_clusters: 2, n_boot: 1000,\n"
                 "  set_labels: {forms_a: 作品A, forms_b: 作品B},\n"
                 "  entry_labels: {anime: アニメ, manga: マンガ, game: ゲーム, goods: グッズ}}\n"
                 "q3_theatrical: {films: {f1: 作品1}, pre: 12, windows: {w0_3: [0, 3], w4_12: [4, 12]}}\n"
                 "figures: {q2_label_countries: [JP, VN, US], full_year_weeks: 52}\n"
                 "draft_slides: {chrome: none, top_countries: 2, focus_region: 東アジア, km_weeks: [1, 8],\n"
                 "  title: 題, subtitle: 副題, author: '[氏名]', references: [文献1, 文献2]}\n",
                 encoding="utf-8")
    return Config(p)


@pytest.fixture
def v2_tables():
    """findings・仮スライドのテストで使う、答えの分かっている結果の表。"""
    share = pd.DataFrame({"country": ["JP", "VN", "US"], "region": ["東アジア", "東南アジア", "北米"],
                          "weeks": [10, 10, 10], "share": [0.315, 0.126, 0.0032], "lo": [0.27, 0.093, 0.0007],
                          "hi": [0.377, 0.167, 0.0043], "n_anime_titles": [159, 57, 8]})
    region_year = pd.DataFrame({"region": ["東アジア"] * 3 + ["北米"] * 3, "year": [2021, 2025, 2026] * 2,
                                "weeks": [26, 52, 44] * 2, "share": [0.065, 0.266, 0.202, 0.013, 0.004, 0.002]})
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
          "q3_summary": pd.DataFrame({"region": ["全体", "全体", "東アジア", "東アジア", "北米", "北米"],
                                      "is_anime": [True, False] * 3, "n_spells": [2740, 77452, 569, 2319, 13, 2020],
                                      "surv_4": [0.145, 0.162, 0.236, 0.301, 0.0, 0.102]}),
          "q3_cox": pd.DataFrame({"region": ["全体", "東アジア", "欧州"], "hr": [1.321, 1.02, 2.92],
                                  "hr_lo": [1.107, 0.86, 2.25], "hr_hi": [1.575, 1.21, 3.79], "p": [0.002, 0.819, 1e-5],
                                  "n_spells": [80192, 2888, 29023], "n_anime": [2740, 569, 218]}),
          "q3_km": pd.DataFrame({"region": "東アジア", "is_anime": [True] * 3 + [False] * 3, "t": [0, 1, 8] * 2,
                                 "surv": [1.0, 0.58, 0.13, 1.0, 0.72, 0.09]}),
          "q3r_summary": pd.DataFrame({"region": ["全体"] * 3 + ["北米"] * 3, "group": ["other", "weekly", "batch"] * 2,
                                       "n_spells": [77497, 1245, 1105, 2020, 5, 8],
                                       "surv_4": [0.162, 0.302, 0.012, 0.102, 0.0, 0.0]}),
          "q3r_cox": pd.DataFrame({"region": ["全体"] * 3 + ["東アジア"] * 3 + ["欧州"] * 3,
                                   "term": ["weekly", "batch", "batch_vs_weekly"] * 3,
                                   "hr": [0.839, 2.283, 2.720, 0.658, 2.151, 3.271, 2.240, 3.288, 1.468],
                                   "hr_lo": [0.718, 1.909, 2.143, 0.548, 1.799, 2.557, 1.424, 2.403, 0.851],
                                   "hr_hi": [0.980, 2.730, 3.453, 0.790, 2.573, 4.184, 3.526, 4.501, 2.531],
                                   "p": [0.027, 1e-19, 2e-16, 7e-6, 5e-17, 4e-21, 5e-4, 1e-13, 0.168]}),
          "q3r_groups": pd.DataFrame({"group": ["batch", "other", "unknown", "weekly"],
                                      "n_spells": [1105, 77497, 345, 1245], "n_titles": [54, 3412, 138, 51]})}
    return {"share": share, "region_year": region_year, "regression": regression, **q2, **q3}
