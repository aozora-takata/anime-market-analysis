"""配信の出し方のラベル：候補の表を正しく作り、確認した表から安全にラベルを作るか。"""
import pandas as pd
import pytest

from anime_market.v2.base import Config
from anime_market.v2.release_labels import ReleaseCandidates, ReleaseLabelBuilder

W = pd.date_range("2024-01-07", periods=6, freq="7D")


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text("release_format: {min_rows: 3, decisions: [weekly, batch, unknown]}\n"
                 "netflix_labels: {review_encodings: [utf-8-sig, cp932, mac_roman]}\n", encoding="utf-8")
    return Config(p)


def _top10():
    rows = [(c, W[i], "Anime A", "Anime A: Season 1") for c in ["JP", "FR"] for i in range(3)]  # 6回
    rows += [("JP", W[i], "Anime A", "Anime A: Season 2") for i in [4, 5]]  # 2回 → 対象外
    rows += [("FR", W[i], "Pokémon", "Pokémon: Season 1") for i in range(4)]  # 4回
    rows += [("FR", W[i], "Drama X", "Drama X: Season 1") for i in range(6)]  # アニメでない
    df = pd.DataFrame(rows, columns=["country", "week", "show_title", "season_title"])
    return df.assign(category="TV", rank=1, weeks_in_top10=1)


def _labels():
    return pd.DataFrame({"show_title": ["Anime A", "Pokémon", "Drama X"], "is_anime": [True, True, False]})


def test_candidates_are_anime_seasons_over_threshold(tmp_path):
    q = ReleaseCandidates(config=_config(tmp_path), output_dir=tmp_path)
    c = q.compute({"top10": _top10(), "labels": _labels()})["candidates"]
    assert c["season_title"].tolist() == ["Anime A: Season 1", "Pokémon: Season 1"]  # 多い順、2回のシーズンは外す
    assert c["id"].tolist() == [1, 2]
    a = c.iloc[0]
    assert a["rows"] == 6 and a["countries"] == 2 and a["span_weeks"] == 3
    assert (c["decision"] == "").all()


def test_review_sheet_is_not_overwritten(tmp_path):
    q = ReleaseCandidates(config=_config(tmp_path), output_dir=tmp_path)
    res = q.compute({"top10": _top10(), "labels": _labels()})
    q.save(res)
    sheet = tmp_path / "netflix_release_review.csv"
    df = pd.read_csv(sheet, keep_default_na=False)
    df.loc[0, "decision"] = "weekly"
    df.to_csv(sheet, index=False)
    q.save(res)
    assert pd.read_csv(sheet, keep_default_na=False).loc[0, "decision"] == "weekly"
    assert q.kept == ["review"]


def _builder_inputs(decisions, garble=False):
    cand = pd.DataFrame({"id": [1, 2], "show_title": ["Anime A", "Pokémon"],
                         "season_title": ["Anime A: Season 1", "Pokémon: Season 1"]})
    review = cand.assign(decision=decisions)
    if garble:  # Excel で保存して文字化けした例
        review["show_title"] = ["Anime A", "PokÃ©mon"]
    return {"candidates": cand, "review": review}


def test_builder_restores_titles_by_id(tmp_path):
    b = ReleaseLabelBuilder(config=_config(tmp_path), output_dir=tmp_path)
    out = b.compute(_builder_inputs(["weekly", " Batch "], garble=True))["labels"]
    assert out["show_title"].tolist() == ["Anime A", "Pokémon"]  # 元の表の題名に戻す
    assert out["release"].tolist() == ["weekly", "batch"]


@pytest.mark.parametrize("bad", [["weekly", ""], ["weekly", "maybe"]])
def test_builder_stops_on_blank_or_unknown_value(tmp_path, bad):
    b = ReleaseLabelBuilder(config=_config(tmp_path), output_dir=tmp_path)
    with pytest.raises(ValueError):
        b.compute(_builder_inputs(bad))



def test_builder_japan_column(tmp_path):
    b = ReleaseLabelBuilder(config=_config(tmp_path), output_dir=tmp_path)
    data = _builder_inputs(["batch", "weekly"])
    data["review"]["decision_jp"] = ["weekly", ""]  # 1行目だけ日本は毎週、2行目は空欄＝同じ
    out = b.compute(data)["labels"]
    assert out["release"].tolist() == ["batch", "weekly"] and out["release_jp"].tolist() == ["weekly", "weekly"]
    data["review"]["decision_jp"] = ["sometimes", ""]
    with pytest.raises(ValueError):
        b.compute(data)
