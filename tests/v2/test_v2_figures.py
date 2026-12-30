"""v2 の図が、結果の表から正しく描けるか（数字を計算し直さないか）。"""
import matplotlib.text
import numpy as np
import pandas as pd
import pytest

from anime_market.v2.base import Config
from anime_market.v2.figures import (
    Q1RegionYearFigure,
    Q1ShareFigure,
    Q2AxesFigure,
    Q2DendrogramFigure,
    Q2MapFigure,
    Q3CoxFigure,
    Q3PermutationFigure,
    Q3SurvivalFigure,
    Q3TheatricalFigure,
)
from anime_market.v2.stats import WardClustering


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text("country_names: {JP: 日本, VN: ベトナム, US: 米国}\n"
                 "figures: {q1_share_top_n: 2, q1_highlight_regions: [東アジア], full_year_weeks: 52}\n", encoding="utf-8")
    return Config(p)


def _share():
    return pd.DataFrame({"country": ["JP", "VN", "US"], "region": ["東アジア", "東南アジア", "北米"],
                         "share": [0.3, 0.1, 0.01], "lo": [0.25, 0.08, 0.0], "hi": [0.35, 0.12, 0.02]})


def _region_year():
    return pd.DataFrame({"region": ["東アジア", "東アジア", "北米", "北米"], "year": [2024, 2025, 2024, 2025],
                         "weeks": [52, 30, 52, 30],
                         "share": [0.2, 0.25, 0.01, 0.02]})


def test_share_figure_keeps_top_n_in_order(tmp_path):
    f = Q1ShareFigure(config=_config(tmp_path), output_dir=tmp_path)
    rows = f.rows(_share())
    assert rows["label"].tolist() == ["日本", "ベトナム"]  # 割合の高い順に2か国
    assert rows["share"].tolist() == [30.0, 10.0]  # パーセントに直すだけ


def test_share_figure_saves_png(tmp_path):
    f = Q1ShareFigure(config=_config(tmp_path), output_dir=tmp_path)
    path = f.save(f.draw({"share": _share()}))
    assert path.exists() and path.name == "v2_q1_share.png"


def test_region_year_figure_saves_png(tmp_path):
    f = Q1RegionYearFigure(config=_config(tmp_path), output_dir=tmp_path)
    path = f.save(f.draw({"region_year": _region_year()}))
    assert path.exists() and path.name == "v2_q1_region_year.png"


def test_unknown_country_code_stops(tmp_path):
    f = Q1ShareFigure(config=_config(tmp_path), output_dir=tmp_path)
    with pytest.raises(KeyError):
        f.rows(_share().replace({"country": {"VN": "XX"}}))


def test_figure_text_has_no_punctuation(tmp_path):
    f = Q1ShareFigure(config=_config(tmp_path), output_dir=tmp_path)
    fig = f.draw({"share": _share()})
    texts = "".join(t.get_text() for t in fig.findobj(matplotlib.text.Text))
    assert "、" not in texts and "。" not in texts



def test_punctuation_in_figure_stops(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text("country_names: {JP: 日本, VN: ベトナム、南部, US: 米国}\n"
                 "figures: {q1_share_top_n: 2, q1_highlight_regions: [東アジア], full_year_weeks: 52}\n", encoding="utf-8")
    f = Q1ShareFigure(config=Config(p), output_dir=tmp_path)
    with pytest.raises(ValueError):
        f.draw({"share": _share()})



def _q2_config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text("country_names: {JP: 日本, VN: ベトナム, US: 米国, NA: ナミビア}\n"
                 "figures: {q2_label_countries: [JP, NA]}\n"
                 "q2_entry: {main_set: forms_a, n_clusters: 2, set_labels: {forms_a: 作品A}}\n", encoding="utf-8")
    return Config(p)


def _q2_tables():
    rows = pd.DataFrame({"country": ["JP", "US", "VN", "NA"], "dim1": [0.6, 0.5, -0.4, -0.5],
                         "dim2": [0.1, -0.1, -0.1, 0.1], "type": ["グッズ型", "グッズ型", "アニメ型", "アニメ型"]})
    cols = pd.DataFrame({"entry": ["anime", "goods"], "label": ["アニメ", "グッズ"], "dim1": [-0.3, 0.6],
                         "dim2": [0.0, 0.0]})
    inertia = pd.DataFrame({"dim": ["dim1", "dim2"], "share": [0.8, 0.2]})
    link = WardClustering().fit(rows.set_index("country")[["dim1", "dim2"]]).linkage
    linkage = pd.DataFrame(link, columns=["left", "right", "height", "size"])
    contrib = pd.DataFrame({"dim": ["dim1", "dim1", "dim2", "dim2"], "label": ["アニメ", "グッズ"] * 2,
                            "contrib": [0.2, 0.8, 0.6, 0.4], "coord": [-0.3, 0.6, 0.1, -0.1]})
    return {"rows": rows, "cols": cols, "inertia": inertia, "linkage": linkage, "contrib": contrib}


def test_q2_figures_save_png(tmp_path):
    for cls, name in [(Q2MapFigure, "v2_q2_map.png"), (Q2AxesFigure, "v2_q2_axes.png"),
                      (Q2DendrogramFigure, "v2_q2_dendrogram.png")]:
        f = cls(config=_q2_config(tmp_path), output_dir=tmp_path)
        assert f.save(f.draw(_q2_tables())).name == name


def test_load_keeps_namibia(tmp_path):
    _q2_tables()["rows"].to_csv(tmp_path / "q2_entry_rows.csv", index=False)
    f = Q2DendrogramFigure(config=_q2_config(tmp_path), table_dir=tmp_path, output_dir=tmp_path)
    f.tables = {"rows": "q2_entry_rows"}
    assert "NA" in f.load()["rows"]["country"].tolist()  # ナミビアを欠損と読まない



def _q3_tables():
    e = list(range(-4, 5))
    weekly = pd.DataFrame({"film": "f1", "e": e, "pct": [0, 0, 0, 10, 100, 60, 20, 5, 0], "pct_lo": [-5] * 9,
                           "pct_hi": [110] * 9})
    bins = pd.DataFrame({"film": ["all", "f1"], "window": ["w0_3"] * 2, "coef": [0.5] * 2, "pct": [64.9] * 2,
                         "n_events": [10] * 2})
    perm = pd.DataFrame({"draw": range(50), "window": "w0_3", "coef": np.linspace(-0.2, 0.2, 50)})
    km = pd.concat([pd.DataFrame({"region": r, "is_anime": a, "t": range(4), "surv": [1, 0.6, 0.3, 0.1],
                                  "lo": [1, 0.5, 0.2, 0.05], "hi": [1, 0.7, 0.4, 0.2]})
                    for r in ["全体", "欧州"] for a in [True, False]])
    cox = pd.DataFrame({"region": ["全体", "欧州"], "hr": [1.3, 2.9], "hr_lo": [1.1, 2.2], "hr_hi": [1.6, 3.8]})
    return {"weekly": weekly, "bins": bins, "perm": perm, "km": km, "cox": cox}


def test_q3_figures_save_png(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text("country_names: {JP: 日本}\nfigures: {q3_perm_window: w0_3, q3_km_regions: [全体, 欧州]}\n"
                 "q3_theatrical: {films: {f1: 作品1}}\n", encoding="utf-8")
    for cls in [Q3TheatricalFigure, Q3PermutationFigure, Q3SurvivalFigure, Q3CoxFigure]:
        f = cls(config=Config(p), output_dir=tmp_path)
        assert f.save(f.draw(_q3_tables())).name == f"{cls.name}.png"
