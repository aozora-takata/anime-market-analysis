"""候補一覧の分析が、既にあるラベルを横に並べ、確認の欄を空で足すか。"""
import pandas as pd

from anime_market.v2.base import Config
from anime_market.v2.netflix_labels import NetflixAnimeCandidates


def test_compute_adds_existing_label_and_blank_decision(tmp_path):
    cfg = tmp_path / "v2.yaml"
    cfg.write_text("netflix_labels:\n  min_members: 100\n  min_key_length: 4\n  type_map: {TV: [TV]}\n  review_sheets: {強い: anime_review, 弱い: anime_review_weak}\n", encoding="utf-8")
    top10 = pd.DataFrame({
        "country": ["JP", "US"], "week": pd.to_datetime(["2024-01-07"] * 2), "category": ["TV", "TV"],
        "rank": [1, 2], "show_title": ["Naruto", "Squid Game"], "season_title": [None, "Squid Game: Season 1"],
        "weeks_in_top10": [1, 1],
    })
    mal = pd.DataFrame({
        "mal_id": [20, 99], "title": ["Naruto", "Squid Game"], "english": ["Naruto", None], "japanese": ["ナルト", None],
        "synonyms": [None, None], "item_type": ["TV", "TV"], "members": [2_000_000, 20], "start_year": [2002, 2021], "studios": ["Pierrot", ""],
    })
    labels = pd.DataFrame({"title": ["Squid Game"], "content_type": ["kdrama"]})
    an = NetflixAnimeCandidates(config=Config(cfg), labels_path=tmp_path / "none.csv", output_dir=tmp_path)
    res = an.compute({"top10": top10, "mal": mal, "labels": labels})
    out = res["anime_candidates"].set_index("show_title")
    assert out.loc["Squid Game", "existing_label"] == "kdrama"
    assert pd.isna(out.loc["Naruto", "existing_label"])
    assert (out["decision"] == "").all()
    # 確認用の表は「強い」だけ（Squid Game は登録者20人で弱い）
    assert res["anime_review"]["show_title"].tolist() == ["Naruto"]
    assert res["anime_review"].loc[0, "netflix_first_year"] == 2024
    assert res["anime_review_weak"]["show_title"].tolist() == ["Squid Game"]  # 弱いは別の表


def test_save_keeps_review_sheets_with_decisions(tmp_path):
    cfg = tmp_path / "v2.yaml"
    cfg.write_text("netflix_labels:\n  min_members: 100\n  min_key_length: 4\n  type_map: {TV: [TV]}\n"
                   "  review_sheets: {強い: anime_review, 弱い: anime_review_weak}\n", encoding="utf-8")
    an = NetflixAnimeCandidates(config=Config(cfg), labels_path=tmp_path / "none.csv", output_dir=tmp_path)
    reviewed = tmp_path / "netflix_anime_review.csv"
    reviewed.write_bytes("show_title,decision\nPokémon,TRUE\n".encode("mac_roman"))  # Excel で保存した表
    before = reviewed.read_bytes()
    new = pd.DataFrame({"show_title": ["X"], "decision": [""]})
    written = an.save({"anime_candidates": new, "anime_review": new})
    assert reviewed.read_bytes() == before and an.kept == ["anime_review"]
    assert "anime_candidates" in written and "anime_review" not in written
    reviewed.write_text("show_title,decision\nX,\n", encoding="utf-8")  # 判定が空なら上書きする
    an.save({"anime_review": new})
    assert an.kept == []
