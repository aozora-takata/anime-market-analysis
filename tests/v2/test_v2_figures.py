"""v2 の図が、結果の表から正しく描けるか（数字を計算し直さないか）。"""
import matplotlib.text
import pandas as pd
import pytest

from anime_market.v2.base import Config
from anime_market.v2.figures import Q1RegionYearFigure, Q1ShareFigure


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
