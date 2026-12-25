"""候補一覧の分析が、既にあるラベルを横に並べ、確認の欄を空で足すか。"""
import pandas as pd

from anime_market.v2.base import Config
from anime_market.v2.netflix_labels import NetflixAnimeCandidates


def test_compute_adds_existing_label_and_blank_decision(tmp_path):
    cfg = tmp_path / "v2.yaml"
    cfg.write_text("netflix_labels:\n  min_members: 10\n  min_key_length: 4\n  type_map: {TV: [TV]}\n", encoding="utf-8")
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
    out = an.compute({"top10": top10, "mal": mal, "labels": labels})["anime_candidates"].set_index("show_title")
    assert out.loc["Squid Game", "existing_label"] == "kdrama"
    assert pd.isna(out.loc["Naruto", "existing_label"])
    assert (out["decision"] == "").all()
