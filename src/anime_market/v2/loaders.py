"""v2 で使うデータを読むクラス。読むだけで、計算はしない。"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd

from .. import paths


class Loader(ABC):
    """
    データを1つ読み、決まった列の表にそろえて返す型。

    入力：path — 読むファイルの場所
    出力：load() で、columns に並べた列をもつ表を返す
    """

    columns: tuple[str, ...] = ()

    def __init__(self, path: Path) -> None:
        """
        読むファイルを決める。

        入力：path — ファイルの場所
        出力：なし
        """
        self.path = Path(path)

    @abstractmethod
    def read(self) -> pd.DataFrame:
        """
        ファイルを読み、列の名前をそろえた表にする。

        入力：なし
        出力：columns の列をもつ表
        """

    def load(self) -> pd.DataFrame:
        """
        read() の結果に、決めた列がそろっているかを確かめて返す。

        入力：なし
        出力：columns の順に並べた表。列が足りなければ ValueError
        """
        if not self.path.exists():
            raise FileNotFoundError(f"{self.path} がありません（入手方法は data/README.md）")
        df = self.read()
        missing = [c for c in self.columns if c not in df.columns]
        if missing:
            raise ValueError(f"{self.path.name} に列 {missing} がありません")
        return df[list(self.columns)].reset_index(drop=True)


class NetflixTop10Loader(Loader):
    """
    Netflix の国別 Top10（週ごと）を読む。

    入力：path — all-weeks-countries.tsv の場所
    出力：列 country, week, category, rank, show_title, season_title, weeks_in_top10 の表
          （season_title が "N/A" のときは空欄）
    """

    columns = ("country", "week", "category", "rank", "show_title", "season_title", "weeks_in_top10")

    def __init__(self, path: Path = paths.NETFLIX_TOP10_TSV) -> None:
        """
        読むファイルを決める。

        入力：path — all-weeks-countries.tsv の場所
        出力：なし
        """
        super().__init__(path)

    def read(self) -> pd.DataFrame:
        """
        TSV を読み、列の名前を v2 の名前にそろえる。

        入力：なし
        出力：列 country, week, category, rank, show_title, season_title, weeks_in_top10 の表
        """
        df = pd.read_csv(self.path, sep="\t", na_values=["N/A"], keep_default_na=False)
        df = df.rename(columns={"country_iso2": "country", "weekly_rank": "rank",
                                "cumulative_weeks_in_top_10": "weeks_in_top10"})
        df["week"] = pd.to_datetime(df["week"])
        return df


class MalAnimeLoader(Loader):
    """
    MyAnimeList の作品一覧を読む（作品名の照合だけに使う）。

    入力：path — anime_entries.csv の場所
    出力：列 mal_id, title, english, japanese, synonyms, item_type, members, start_year の表
    """

    columns = ("mal_id", "title", "english", "japanese", "synonyms", "item_type", "members", "start_year")

    def __init__(self, path: Path = paths.MAL_ANIME_CSV) -> None:
        """
        読むファイルを決める。

        入力：path — anime_entries.csv の場所
        出力：なし
        """
        super().__init__(path)

    def read(self) -> pd.DataFrame:
        """
        CSV から照合に要る列だけを読み、放送開始の年を取り出す。

        入力：なし
        出力：列 mal_id, title, english, japanese, synonyms, item_type, members, start_year の表
        """
        use = ["id", "title_name", "english_name", "japanese_name", "synonymns", "item_type", "members", "airing_date"]
        df = pd.read_csv(self.path, usecols=use)
        df = df.rename(columns={"id": "mal_id", "title_name": "title", "english_name": "english",
                                "japanese_name": "japanese", "synonymns": "synonyms"})
        df["start_year"] = pd.to_numeric(df["airing_date"].str.extract(r"(\d{4})")[0], errors="coerce").astype("Int64")
        return df
