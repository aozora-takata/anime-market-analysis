"""読み込みクラスが、列の名前をそろえ、足りない列を見つけるか。"""
import pandas as pd
import pytest

from anime_market.v2.loaders import (
    AnimeLabelsLoader,
    MalAnimeLoader,
    NetflixTop10Loader,
    ReleaseDateLoader,
    TrendsShiftLoader,
    TrendsWeeklyLoader,
    WdiLoader,
)


def _netflix_tsv(path):
    path.write_text(
        "country_name\tcountry_iso2\tweek\tcategory\tweekly_rank\tshow_title\tseason_title\tcumulative_weeks_in_top_10\n"
        "Japan\tJP\t2024-01-07\tTV\t1\tONE PIECE\tONE PIECE: Season 1\t3\n"
        "Japan\tJP\t2024-01-07\tFilms\t2\tSome Film\tN/A\t1\n",
        encoding="utf-8",
    )
    return path


def test_netflix_loader_renames_and_blanks_na(tmp_path):
    df = NetflixTop10Loader(_netflix_tsv(tmp_path / "n.tsv")).load()
    assert list(df.columns) == list(NetflixTop10Loader.columns)
    assert df.loc[0, "country"] == "JP" and df.loc[0, "rank"] == 1
    assert pd.isna(df.loc[1, "season_title"])
    assert df["week"].dtype.kind == "M"


def test_mal_loader_extracts_start_year(tmp_path):
    p = tmp_path / "a.csv"
    pd.DataFrame({
        "id": [21], "title_name": ["One Piece"], "english_name": ["One Piece"], "japanese_name": ["ONE PIECE"],
        "synonymns": ["OP"], "item_type": ["TV"], "members": [100], "airing_date": ["Oct 20, 1999 to ?"], "studios": ['["Toei Animation"]'],
        "description": ["..."],
    }).to_csv(p, index=False)
    df = MalAnimeLoader(p).load()
    assert df.loc[0, "mal_id"] == 21 and df.loc[0, "start_year"] == 1999
    assert df.loc[0, "studios"] == "Toei Animation"


def test_parse_studios():
    p = MalAnimeLoader.parse_studios
    assert p('["Studio N", "Cocktail Media"]') == "Studio N, Cocktail Media"
    assert p(float("nan")) == "" and p("broken[") == "broken["


def test_missing_file_and_columns(tmp_path):
    with pytest.raises(FileNotFoundError):
        NetflixTop10Loader(tmp_path / "none.tsv").load()
    p = tmp_path / "bad.tsv"
    p.write_text("country_iso2\tweek\n", encoding="utf-8")
    with pytest.raises(ValueError):
        NetflixTop10Loader(p).load()


def test_labels_loader_reads_booleans(tmp_path):
    p = tmp_path / "l.csv"
    p.write_text("show_title,is_anime,mal_id\nA,True,1\nB,False,2\n", encoding="utf-8")
    df = AnimeLabelsLoader(p).load()
    assert df["is_anime"].tolist() == [True, False]


def test_wdi_loader_drops_duplicate_countries(tmp_path):
    p = tmp_path / "w.csv"
    p.write_text("country,gdp_pc,internet_pct,age_0_14_pct,population\nVN,5000,84,23,1\nVN,5000,84,23,1\n", encoding="utf-8")
    assert len(WdiLoader(p).load()) == 1


def test_trends_shift_loader_keeps_blank_as_nan(tmp_path):
    p = tmp_path / "trends_shift.csv"
    p.write_text("set,window,country,term,value\nforms_one_piece,w1,JP,anime,40\nforms_one_piece,w1,JP,card,\n",
                 encoding="utf-8")
    df = TrendsShiftLoader(p).load()
    assert list(df.columns) == ["set", "window", "country", "term", "value"]
    assert df["value"].isna().sum() == 1  # 空欄（データ不足）は 0 にしない


def test_release_date_loader_drops_gross(tmp_path):
    p = tmp_path / "boxoffice.csv"
    p.write_text("film,market,release,opening,gross,country\n"
                 "one_piece,France,2022-08-10,100,999,FR\none_piece,France 2,2022-08-03,1,2,FR\n"
                 "one_piece,Namibia,2022-09-01,1,2,NA\none_piece,Unknown,,1,2,XX\n", encoding="utf-8")
    df = ReleaseDateLoader(p).load()
    assert list(df.columns) == ["film", "country", "release"]  # 興収の列は出さない
    assert df.set_index("country").loc["FR", "release"] == pd.Timestamp("2022-08-03")  # 早い方
    assert "NA" in df["country"].tolist() and "XX" not in df["country"].tolist()


def test_trends_weekly_loader(tmp_path):
    p = tmp_path / "trends_weekly.csv"
    p.write_text("film,country,week,value\none_piece,NA,2022-01-02,5\n", encoding="utf-8")
    df = TrendsWeeklyLoader(p).load()
    assert df["country"].iloc[0] == "NA" and df["week"].dtype.kind == "M"
