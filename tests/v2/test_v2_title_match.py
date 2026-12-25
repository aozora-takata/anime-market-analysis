"""作品名の照合が、答えの分かっている小さな例で正しく動くか。"""
import pandas as pd

from anime_market.v2.title_match import TitleMatcher, TitleNormalizer

TYPE_MAP = {"Films": ["Movie"], "TV": ["TV", "ONA"]}


def _matcher():
    return TitleMatcher(min_members=1000, min_key_length=4, type_map=TYPE_MAP)


def _mal():
    return pd.DataFrame({
        "mal_id": [1, 2, 3, 4],
        "title": ["Kimetsu no Yaiba: Yuukaku-hen", "Spy x Family", "Nemesis", "Sakamoto Days"],
        "english": ["Demon Slayer: Kimetsu no Yaiba Entertainment District Arc", "Spy x Family", "Nemesis", None],
        "japanese": ["鬼滅の刃 遊郭編", "SPY×FAMILY", "ネメシス", "SAKAMOTO DAYS"],
        "synonyms": [None, "SxF", None, None],
        "item_type": ["TV", "TV", "TV", "ONA"],
        "members": [1_600_000, 1_500_000, 50, 300_000],
        "start_year": [2021, 2022, 1990, 2025],
        "studios": ["ufotable", "Wit Studio, CloverWorks", "", "TMS Entertainment"],
    })


def _top10():
    rows = [
        ("JP", "2024-01-07", "TV", "Demon Slayer: Kimetsu no Yaiba", "Demon Slayer: Kimetsu no Yaiba Entertainment District Arc"),
        ("FR", "2024-01-07", "TV", "Demon Slayer: Kimetsu no Yaiba", "Demon Slayer: Kimetsu no Yaiba Entertainment District Arc"),
        ("JP", "2024-01-07", "TV", "SPY x FAMILY", "SPY x FAMILY: Season 1"),
        ("US", "2024-01-07", "Films", "Nemesis", None),
        ("US", "2024-01-07", "Films", "Barbie", None),
        ("US", "2025-01-12", "TV", "SAKAMOTO DAYS", "SAKAMOTO DAYS: Season 1"),
    ]
    df = pd.DataFrame(rows, columns=["country", "week", "category", "show_title", "season_title"])
    return df.assign(week=pd.to_datetime(df["week"]), rank=1, weeks_in_top10=1)


def test_normalizer():
    n = TitleNormalizer()
    assert n.normalize("SPY x FAMILY") == n.normalize("Spy x Family") == "spyxfamily"
    assert n.normalize("Demon Slayer: Kimetsu no Yaiba") == "demonslayerkimetsunoyaiba"
    assert n.normalize(None) == "" and n.normalize(float("nan")) == ""
    assert n.prefix("ONE PIECE: Season 1") == "onepiece" and n.prefix("Leo") == ""


def test_match_finds_season_and_show_titles():
    out = _matcher().match(_top10(), _mal()).set_index("show_title")
    assert "Barbie" not in out.index  # 一致しない作品は出さない
    ds = out.loc["Demon Slayer: Kimetsu no Yaiba"]
    assert ds["match_on"] == "season_title" and ds["mal_id"] == 1 and ds["strength"] == "強い"
    assert ds["slots"] == 2 and ds["n_countries"] == 2 and ds["mal_studios"] == "ufotable"
    assert out.loc["SPY x FAMILY", "match_on"] == "show_title" and out.loc["SPY x FAMILY", "strength"] == "強い"
    assert out.loc["SAKAMOTO DAYS", "mal_id"] == 4  # 日本語題（英字）でも一致する


def test_weak_when_type_or_members_do_not_fit():
    out = _matcher().match(_top10(), _mal()).set_index("show_title")
    nem = out.loc["Nemesis"]  # 映画とTVの違い、登録者50人の同名作品 → 弱い
    assert not nem["type_ok"] and nem["strength"] == "弱い"
    assert out["strength"].iloc[0] == "強い" and out["strength"].iloc[-1] == "弱い"  # 強い が先に並ぶ


def test_short_keys_are_ignored():
    keys = _matcher().mal_keys(_mal())
    assert "sxf" not in set(keys["key"])  # 4文字未満の別名は使わない
    assert "nemesis" in set(keys["key"])
