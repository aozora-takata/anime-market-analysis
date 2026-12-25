"""Netflix の作品名を MyAnimeList の作品一覧と照合し、「アニメかもしれない」候補を出す。

ここでは判定はしない。根拠（どの名前で一致したか・種類・登録者数）を並べ、人が確かめる。
"""
from __future__ import annotations

import re
import unicodedata

import pandas as pd

MATCH_ORDER = ("show_title", "season_title", "show_prefix")  # 一致の確かさの順（前ほど確か）


class TitleNormalizer:
    """
    作品名を、照合しやすい形（小文字・記号なし）にそろえる。

    入力：なし
    出力：normalize() で、そろえた文字列を返す
    """

    def normalize(self, name: object) -> str:
        """
        全角・半角をそろえ、小文字にし、文字と数字以外を取り除く。

        入力：name — 作品名（空欄なら空文字）
        出力：そろえた文字列（例 "Demon Slayer: Kimetsu no Yaiba" → "demonslayerkimetsunoyaiba"）
        """
        if name is None or (isinstance(name, float) and pd.isna(name)):
            return ""
        s = unicodedata.normalize("NFKC", str(name)).lower()
        return re.sub(r"[\W_]+", "", s)

    def prefix(self, name: object) -> str:
        """
        最初の「:」より前だけをそろえる（シリーズ名で照合するため）。

        入力：name — 作品名
        出力：「:」より前をそろえた文字列。「:」が無ければ空文字
        """
        s = "" if name is None or (isinstance(name, float) and pd.isna(name)) else str(name)
        return self.normalize(s.split(":")[0]) if ":" in s else ""


class TitleMatcher:
    """
    Netflix の作品ごとに、名前の一致する MyAnimeList の作品を探し、根拠つきの候補表を作る。

    入力：min_members — これ未満の登録者数の作品との一致は「弱い」とする
          min_key_length — 照合に使う名前の最短の長さ
          type_map — Netflix の区分 → 対応する MyAnimeList の種類の一覧
    出力：match() で、Netflix の作品1つにつき1行の候補表を返す
    """

    def __init__(self, min_members: int, min_key_length: int, type_map: dict[str, list[str]]) -> None:
        """
        照合の条件を決める。

        入力：min_members, min_key_length, type_map（クラスの説明を参照）
        出力：なし
        """
        self.min_members = min_members
        self.min_key_length = min_key_length
        self.type_map = type_map
        self.norm = TitleNormalizer()

    def mal_keys(self, mal: pd.DataFrame) -> pd.DataFrame:
        """
        MyAnimeList の作品ごとに、照合に使う名前（原題・英題・日本語題・別名・英題のシリーズ名）を縦に並べる。

        入力：mal — MalAnimeLoader の表（列 mal_id, title, english, japanese, synonyms, ...）
        出力：列 mal_id, key の表（短すぎる名前は除く。同じ組は1つにまとめる）
        """
        parts = [mal[["mal_id", c]].rename(columns={c: "name"}) for c in ("title", "english", "japanese")]
        syn = mal[["mal_id", "synonyms"]].dropna()
        syn = syn.assign(name=syn["synonyms"].str.split(", ")).explode("name")[["mal_id", "name"]]
        keys = pd.concat([*parts, syn], ignore_index=True)
        keys["key"] = keys["name"].map(self.norm.normalize)
        eng_prefix = mal[["mal_id"]].assign(key=mal["english"].map(self.norm.prefix))
        keys = pd.concat([keys[["mal_id", "key"]], eng_prefix], ignore_index=True)
        keys = keys[keys["key"].str.len() >= self.min_key_length]
        return keys.drop_duplicates().reset_index(drop=True)

    def netflix_titles(self, top10: pd.DataFrame) -> pd.DataFrame:
        """
        Netflix の作品（show_title）ごとに、Top10 に入った回数・国の数・シーズン名をまとめる。

        入力：top10 — NetflixTop10Loader の表
        出力：列 show_title, category, slots, n_countries, first_week, season_titles（シーズン名のリスト）の表
        """
        g = top10.groupby("show_title")
        out = g.agg(category=("category", "first"), slots=("week", "size"),
                    n_countries=("country", "nunique"), first_week=("week", "min")).reset_index()
        seasons = g["season_title"].agg(lambda s: sorted(set(s.dropna()))).rename("season_titles")
        return out.merge(seasons, on="show_title")

    def _netflix_keys(self, titles: pd.DataFrame) -> pd.DataFrame:
        """
        Netflix の作品ごとに、照合に使う名前を「一致の種類」つきで縦に並べる。

        入力：titles — netflix_titles() の表
        出力：列 show_title, match_on, matched_text, key の表
        """
        rows = []
        for t in titles.itertuples(index=False):
            rows.append((t.show_title, "show_title", t.show_title, self.norm.normalize(t.show_title)))
            rows += [(t.show_title, "season_title", s, self.norm.normalize(s)) for s in t.season_titles]
            rows.append((t.show_title, "show_prefix", t.show_title, self.norm.prefix(t.show_title)))
        keys = pd.DataFrame(rows, columns=["show_title", "match_on", "matched_text", "key"])
        return keys[keys["key"].str.len() >= self.min_key_length]

    def match(self, top10: pd.DataFrame, mal: pd.DataFrame) -> pd.DataFrame:
        """
        Netflix の作品ごとに、一致する MyAnimeList の作品のうち最も確かなものを1つ選び、根拠を並べる。

        入力：top10 — NetflixTop10Loader の表、mal — MalAnimeLoader の表
        出力：一致した Netflix の作品1つにつき1行の表。列は
              show_title, category, slots, n_countries, first_week,
              match_on（show_title / season_title / show_prefix）, matched_text,
              mal_id, mal_title, mal_english, mal_type, mal_members, mal_start_year, mal_studios,
              n_mal_hits（一致した MyAnimeList の作品の数）, type_ok（種類が対応するか）, strength（強い / 弱い）
              並びは strength → slots の多い順
        """
        titles = self.netflix_titles(top10)
        hits = self._netflix_keys(titles).merge(self.mal_keys(mal), on="key")
        info = mal.rename(columns={"title": "mal_title", "english": "mal_english", "item_type": "mal_type",
                                   "members": "mal_members", "start_year": "mal_start_year",
                                   "studios": "mal_studios"})
        hits = hits.merge(info[["mal_id", "mal_title", "mal_english", "mal_type", "mal_members", "mal_start_year",
                               "mal_studios"]],
                          on="mal_id")
        n_hits = hits.groupby("show_title")["mal_id"].nunique().rename("n_mal_hits")
        hits["order"] = hits["match_on"].map({m: i for i, m in enumerate(MATCH_ORDER)})
        best = (hits.sort_values(["show_title", "order", "mal_members"], ascending=[True, True, False])
                .drop_duplicates("show_title"))
        out = titles.drop(columns="season_titles").merge(best.drop(columns=["key", "order"]), on="show_title")
        out = out.merge(n_hits, on="show_title")
        out["type_ok"] = [t in self.type_map.get(c, []) for c, t in zip(out["category"], out["mal_type"], strict=True)]
        strong = out["match_on"].ne("show_prefix") & out["type_ok"] & (out["mal_members"] >= self.min_members)
        out["strength"] = strong.map({True: "強い", False: "弱い"})
        out = out.assign(_strong=strong).sort_values(["_strong", "slots"], ascending=[False, False])
        return out.drop(columns="_strong").reset_index(drop=True)
