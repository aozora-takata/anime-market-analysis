"""v2 で使うデータを読むクラス。読むだけで、計算はしない。"""
from __future__ import annotations

import json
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
    出力：列 mal_id, title, english, japanese, synonyms, item_type, members, start_year, studios の表
    """

    columns = ("mal_id", "title", "english", "japanese", "synonyms", "item_type", "members", "start_year", "studios")

    def __init__(self, path: Path = paths.MAL_ANIME_CSV) -> None:
        """
        読むファイルを決める。

        入力：path — anime_entries.csv の場所
        出力：なし
        """
        super().__init__(path)

    def read(self) -> pd.DataFrame:
        """
        CSV から照合に要る列だけを読み、放送開始の年とスタジオの名前を取り出す。

        入力：なし
        出力：列 mal_id, title, english, japanese, synonyms, item_type, members, start_year, studios の表
              （studios は「Studio N, Cocktail Media」のようにカンマ区切りの文字列）
        """
        use = ["id", "title_name", "english_name", "japanese_name", "synonymns", "item_type", "members", "airing_date",
               "studios"]
        df = pd.read_csv(self.path, usecols=use)
        df = df.rename(columns={"id": "mal_id", "title_name": "title", "english_name": "english",
                                "japanese_name": "japanese", "synonymns": "synonyms"})
        df["start_year"] = pd.to_numeric(df["airing_date"].str.extract(r"(\d{4})")[0], errors="coerce").astype("Int64")
        df["studios"] = df["studios"].map(self.parse_studios)
        return df

    @staticmethod
    def parse_studios(raw: object) -> str:
        """
        スタジオの欄（JSON のリスト）を、カンマ区切りの文字列にする。

        入力：raw — 例 '["Studio N", "Cocktail Media"]'（空欄や壊れた値もありうる）
        出力：例 "Studio N, Cocktail Media"。読めなければ元の文字列、空欄なら空文字
        """
        if not isinstance(raw, str):
            return ""
        try:
            names = json.loads(raw)
        except json.JSONDecodeError:
            return raw.strip()
        return ", ".join(str(n) for n in names) if isinstance(names, list) else str(names)


class AnimeLabelsLoader(Loader):
    """
    確定したアニメのラベル表（#1 の結果）を読む。

    入力：path — config/netflix_anime_labels.csv の場所
    出力：列 show_title, is_anime の表（is_anime は真偽値）
    """

    columns = ("show_title", "is_anime")

    def __init__(self, path: Path = paths.NETFLIX_ANIME_LABELS_CSV) -> None:
        """
        読むファイルを決める。

        入力：path — ラベル表の場所
        出力：なし
        """
        super().__init__(path)

    def read(self) -> pd.DataFrame:
        """
        CSV を読み、is_anime を真偽値にする。

        入力：なし
        出力：列 show_title, is_anime, mal_id の表
        """
        df = pd.read_csv(self.path)
        df["is_anime"] = df["is_anime"].astype(str).str.lower().eq("true")
        return df


class WdiLoader(Loader):
    """
    世界銀行 WDI の、国ごとの最新値を読む。

    入力：path — data/processed/wdi.csv の場所
    出力：列 country, gdp_pc, internet_pct, age_0_14_pct, population の表
    """

    columns = ("country", "gdp_pc", "internet_pct", "age_0_14_pct", "population")

    def __init__(self, path: Path = paths.WDI_CSV) -> None:
        """
        読むファイルを決める。

        入力：path — wdi.csv の場所
        出力：なし
        """
        super().__init__(path)

    def read(self) -> pd.DataFrame:
        """
        CSV を読み、国の重複を除く。

        入力：なし
        出力：列 country, gdp_pc, internet_pct, age_0_14_pct, population ほかの表
        """
        return pd.read_csv(self.path).drop_duplicates("country")


class TrendsShiftLoader(Loader):
    """
    Google トレンドの「地域別の比較」を、取得日を1日ずつずらして15回とった表を読む。

    入力：path — data/processed/trends_shift.csv の場所
    出力：列 set, window, country, term, value の表（value は国の中で5つの語の合計を100とした割合。空欄はデータ不足で NaN のまま）
    """

    columns = ("set", "window", "country", "term", "value")

    def __init__(self, path: Path = paths.TRENDS_SHIFT_CSV) -> None:
        """
        読むファイルを決める。

        入力：path — trends_shift.csv の場所
        出力：なし
        """
        super().__init__(path)

    def read(self) -> pd.DataFrame:
        """
        CSV を読む。空欄は 0 にせず NaN のまま残す。

        入力：なし
        出力：列 set, window, country, term, value の表
        """
        return pd.read_csv(self.path, keep_default_na=False, na_values=[""])


class TrendsWeeklyLoader(Loader):
    """
    劇場版3作品の、国ごと・週ごとの Google 検索を読む。

    入力：path — data/processed/trends_weekly.csv の場所
    出力：列 film, country, week（日付）, value の表
    """

    columns = ("film", "country", "week", "value")

    def __init__(self, path: Path = paths.TRENDS_WEEKLY_CSV) -> None:
        """
        読むファイルを決める。

        入力：path — trends_weekly.csv の場所
        出力：なし
        """
        super().__init__(path)

    def read(self) -> pd.DataFrame:
        """
        CSV を読み、週を日付にする。"NA"（ナミビア）は欠損と読まない。

        入力：なし
        出力：列 film, country, week, value の表
        """
        return pd.read_csv(self.path, keep_default_na=False, na_values=[""], parse_dates=["week"])


class ReleaseDateLoader(Loader):
    """
    劇場版の国ごとの公開日だけを読む。興収の値（Box Office Mojo）は読み込んだ直後に捨て、外に出さない。

    入力：path — data/processed/boxoffice.csv の場所
    出力：列 film, country, release（日付）の表（作品 × 国 で1行。公開日の無い行は除く）
    """

    columns = ("film", "country", "release")

    def __init__(self, path: Path = paths.RELEASES_CSV) -> None:
        """
        読むファイルを決める。

        入力：path — boxoffice.csv の場所
        出力：なし
        """
        super().__init__(path)

    def read(self) -> pd.DataFrame:
        """
        公開日の列だけを読み、作品 × 国 ごとに最も早い公開日を残す。

        入力：なし
        出力：列 film, country, release の表
        """
        d = pd.read_csv(self.path, usecols=["film", "country", "release"], keep_default_na=False, na_values=[""],
                        parse_dates=["release"]).dropna()
        return d.sort_values("release").drop_duplicates(["film", "country"]).sort_values(["film", "country"])
