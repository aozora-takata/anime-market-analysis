"""確認用の表からラベル表を作る処理が、文字コードの違いや文字化けに強いか。"""
import pandas as pd
import pytest

from anime_market.v2.anime_labels import AnimeLabelBuilder, ReviewSheetReader
from anime_market.v2.base import Config

KEY = ["mal_id", "slots", "n_countries", "netflix_first_year", "category"]


def _config(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text(
        "netflix_labels:\n  min_members: 10\n  min_key_length: 4\n  type_map: {TV: [TV]}\n  review_strength: 強い\n"
        "  review_encodings: [utf-8-sig, cp932, mac_roman]\n"
        f"  review_key: {KEY}\n", encoding="utf-8")
    return Config(p)


def _candidates():
    return pd.DataFrame({
        "show_title": ["Pokémon Concierge", "Alice in Borderland"], "category": ["TV", "TV"], "slots": [10, 20],
        "n_countries": [5, 9], "first_week": ["2023-12-31", "2021-01-03"], "matched_text": ["x", "y"],
        "mal_title": ["a", "b"], "mal_english": ["a", "b"], "mal_type": ["TV", "TV"], "mal_start_year": [2023, 2014],
        "mal_studios": ["dwarf", "SILVER LINK."], "mal_members": [100, 100], "mal_id": [1, 2], "strength": ["強い", "強い"],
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
    out = b.compute({"review": garbled, "candidates": _candidates()})["anime_labels"].set_index("show_title")
    assert bool(out.loc["Pokémon Concierge", "is_anime"])  # 作品名は元の表から戻る
    assert not bool(out.loc["Alice in Borderland", "is_anime"])


def test_compute_rejects_blank_or_extra_rows(tmp_path):
    b = AnimeLabelBuilder(config=_config(tmp_path), output_dir=tmp_path)
    base = {"category": ["TV"], "slots": ["10"], "n_countries": ["5"], "netflix_first_year": ["2023"], "mal_id": ["1"]}
    with pytest.raises(ValueError, match="空か読めない"):
        b.compute({"review": pd.DataFrame({**base, "decision": [""]}), "candidates": _candidates()})
    with pytest.raises(ValueError, match="合わない行"):
        b.compute({"review": pd.DataFrame({**base, "decision": ["TRUE"]}), "candidates": _candidates()})
