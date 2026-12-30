"""確認用の表からラベル表を作る処理が、文字コードの違いや文字化けに強いか。"""
import pandas as pd
import pytest

from anime_market.v2.anime_labels import AnimeLabelBuilder, ReviewSheetReader
from anime_market.v2.base import Config

KEY = ["mal_id", "slots", "n_countries", "netflix_first_year", "category"]


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text(
        "netflix_labels:\n  min_members: 10\n  min_key_length: 4\n  type_map: {TV: [TV]}\n  review_sheets: {強い: anime_review, 弱い: anime_review_weak}\n"
        "  review_encodings: [utf-8-sig, cp932, mac_roman]\n"
        f"  review_key: {KEY}\n", encoding="utf-8")
    return Config(p)


def _candidates():
    return pd.DataFrame({
        "show_title": ["Pokémon Concierge", "Alice in Borderland", "Yomi no Tsugai"], "category": ["TV", "TV", "TV"],
        "slots": [10, 20, 3], "n_countries": [5, 9, 1], "first_week": ["2023-12-31", "2021-01-03", "2026-04-05"],
        "matched_text": ["x", "y", "z"], "mal_title": ["a", "b", "c"], "mal_english": ["a", "b", "c"],
        "mal_type": ["TV", "TV", "TV"], "mal_start_year": [2023, 2014, 2026], "mal_studios": ["dwarf", "SILVER LINK.", "Bones"],
        "mal_members": [100, 100, 5], "mal_id": [1, 2, 3], "strength": ["強い", "強い", "弱い"],
    })


@pytest.mark.parametrize("enc", ["utf-8-sig", "cp932", "mac_roman"])
def test_reader_reads_ascii_columns_whatever_the_encoding(tmp_path, enc):
    p = tmp_path / "r.csv"
    title = "【OSHI NO KO】" if enc != "mac_roman" else "Pokémon ‘x’"
    p.write_bytes(f"show_title,mal_id,decision\n{title},42,TRUE\n".encode(enc))
    df, _ = ReviewSheetReader(["utf-8-sig", "cp932", "mac_roman"]).read(p)
    assert df.loc[0, "mal_id"] == "42" and df.loc[0, "decision"] == "TRUE"  # 英数字の列は正しく読める


def test_reader_rejects_unreadable(tmp_path):
    p = tmp_path / "r.csv"
    p.write_bytes(b"\x81\xff")
    with pytest.raises(ValueError):
        ReviewSheetReader(["utf-8-sig", "cp932"]).read(p)


def test_parse_decision():
    f = AnimeLabelBuilder.parse_decision
    assert f("TRUE") is True and f(" anime ") is True and f("False") is False and f("not_anime") is False
    assert f("") is None and f("maybe") is None


def test_compute_restores_titles_from_candidates(tmp_path):
    b = AnimeLabelBuilder(config=_config(tmp_path), output_dir=tmp_path)
    garbled = pd.DataFrame({  # 作品名が文字化けし、並びも逆
        "show_title": ["Alice in Borderland", "Pok√©mon Concierge"], "category": ["TV", "TV"], "slots": ["20", "10"],
        "n_countries": ["9", "5"], "netflix_first_year": ["2021", "2023"], "mal_id": ["2", "1"],
        "decision": ["FALSE", "TRUE"],
    })
    out = b.compute({"anime_review": garbled, "anime_review_weak": _weak("TRUE"), "candidates": _candidates()})
    out = out["anime_labels"].set_index("show_title")
    assert bool(out.loc["Pokémon Concierge", "is_anime"])  # 作品名は元の表から戻る
    assert not bool(out.loc["Alice in Borderland", "is_anime"])
    assert bool(out.loc["Yomi no Tsugai", "is_anime"]) and out.loc["Yomi no Tsugai", "strength"] == "弱い"


def test_compute_rejects_blank_or_extra_rows(tmp_path):
    b = AnimeLabelBuilder(config=_config(tmp_path), output_dir=tmp_path)
    base = {"category": ["TV"], "slots": ["10"], "n_countries": ["5"], "netflix_first_year": ["2023"], "mal_id": ["1"]}
    with pytest.raises(ValueError, match="空か読めない"):
        b.compute({"anime_review": pd.DataFrame({**base, "decision": [""]}), "anime_review_weak": _weak("TRUE"),
                   "candidates": _candidates()})
    with pytest.raises(ValueError, match="anime_review：確認用の表と元の表で、合わない行"):
        b.compute({"anime_review": pd.DataFrame({**base, "decision": ["TRUE"]}), "anime_review_weak": _weak("TRUE"),
                   "candidates": _candidates()})


def test_compute_requires_weak_sheet_decided(tmp_path):
    b = AnimeLabelBuilder(config=_config(tmp_path), output_dir=tmp_path)
    strong = pd.DataFrame({"category": ["TV", "TV"], "slots": ["10", "20"], "n_countries": ["5", "9"],
                           "netflix_first_year": ["2023", "2021"], "mal_id": ["1", "2"], "decision": ["TRUE", "FALSE"]})
    with pytest.raises(ValueError, match="anime_review_weak：decision が空"):
        b.compute({"anime_review": strong, "anime_review_weak": _weak(""), "candidates": _candidates()})


def _weak(decision):
    return pd.DataFrame({"category": ["TV"], "slots": ["3"], "n_countries": ["1"], "netflix_first_year": ["2026"],
                         "mal_id": ["3"], "decision": [decision]})


def _twins():
    # 数字の列がまったく同じ映画2本（強い一致）
    c = _candidates().iloc[[0, 0]].assign(show_title=["Movie Part 1", "Movie Part 2"])
    return pd.concat([c, _candidates().iloc[[2]]], ignore_index=True)


def test_twins_with_same_decision_are_labeled_once_each(tmp_path):
    b = AnimeLabelBuilder(config=_config(tmp_path), output_dir=tmp_path)
    row = {"category": "TV", "slots": "10", "n_countries": "5", "netflix_first_year": "2023", "mal_id": "1"}
    strong = pd.DataFrame([{**row, "decision": "TRUE"}, {**row, "decision": "TRUE"}])
    out = b.compute({"anime_review": strong, "anime_review_weak": _weak("FALSE"), "candidates": _twins()})["anime_labels"]
    assert sorted(out["show_title"]) == ["Movie Part 1", "Movie Part 2", "Yomi no Tsugai"]  # 行が増えない
    assert out.set_index("show_title").loc[["Movie Part 1", "Movie Part 2"], "is_anime"].all()


def test_twins_with_conflicting_decisions_stop(tmp_path):
    b = AnimeLabelBuilder(config=_config(tmp_path), output_dir=tmp_path)
    row = {"category": "TV", "slots": "10", "n_countries": "5", "netflix_first_year": "2023", "mal_id": "1"}
    strong = pd.DataFrame([{**row, "decision": "TRUE"}, {**row, "decision": "FALSE"}])
    with pytest.raises(ValueError, match="判定が食い違って"):
        b.compute({"anime_review": strong, "anime_review_weak": _weak("FALSE"), "candidates": _twins()})


def _config_with_override(tmp_path, title):
    p = tmp_path / "v2.yaml"
    p.write_text(_config(tmp_path).path.read_text(encoding="utf-8")
                 + f"  overrides:\n    {title}: {{is_anime: false, reason: 実写版が中心}}\n", encoding="utf-8")
    return Config(p)


def test_override_changes_label_with_reason(tmp_path):
    b = AnimeLabelBuilder(config=_config_with_override(tmp_path, "Pokémon Concierge"), output_dir=tmp_path)
    review = _candidates().iloc[:2].assign(decision=["TRUE", "FALSE"])
    review = review.assign(netflix_first_year=review["first_week"].str[:4], mal_id=["1", "2"])
    out = b.compute({"anime_review": review.astype(str), "anime_review_weak": _weak("TRUE"),
                     "candidates": _candidates()})["anime_labels"].set_index("show_title")
    assert not bool(out.loc["Pokémon Concierge", "is_anime"]) and out.loc["Pokémon Concierge", "override"] == "実写版が中心"
    assert out.loc["Yomi no Tsugai", "override"] == ""


def test_override_of_unknown_title_stops(tmp_path):
    b = AnimeLabelBuilder(config=_config_with_override(tmp_path, "No Such Show"), output_dir=tmp_path)
    with pytest.raises(ValueError):
        b.apply_overrides(pd.DataFrame({"show_title": ["A"], "is_anime": [True], "mal_id": [1], "strength": ["強い"]}))
