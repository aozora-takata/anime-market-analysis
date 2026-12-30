"""
#1 人が確かめた表（netflix_anime_review.csv）から、Netflix の作品の「アニメか」のラベル表を作る。

使い方：.venv/bin/python -m anime_market.v2.anime_labels
出力：config/netflix_anime_labels.csv（列 show_title, is_anime, mal_id, strength）
      作品名とラベルだけで Netflix の元データの数字は含まないので、再現のために GitHub に上げる（2026-12-25 決定）
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from .. import paths
from .base import Analysis, Config
from .netflix_labels import NetflixAnimeCandidates

TRUE_WORDS = {"true", "anime", "1", "yes"}
FALSE_WORDS = {"false", "not_anime", "0", "no"}


class ReviewSheetReader:
    """
    人が編集した確認用の表を、文字コードを順に試して読む（Excel で保存すると UTF-8 でなくなることがあるため）。
    使うのは英数字の列（decision と数字の列）だけなので、どの文字コードで読めても結果は変わらない。
    作品名は文字化けしうるので使わず、元の候補の表から戻す。

    入力：encodings — 試す文字コードの順
    出力：read() で、全列を文字列のまま読んだ表と、読めた文字コードを返す
    """

    def __init__(self, encodings: list[str]) -> None:
        """
        試す文字コードを決める。

        入力：encodings — 例 ["utf-8-sig", "cp932", "mac_roman"]
        出力：なし
        """
        self.encodings = encodings

    def read(self, path: Path) -> tuple[pd.DataFrame, str]:
        """
        ファイルを、最初に読めた文字コードで読む。

        入力：path — 確認用の表の場所
        出力：（全列が文字列の表, 読めた文字コード）。どれでも読めなければ ValueError
        """
        raw = Path(path).read_bytes()
        for enc in self.encodings:
            try:
                text = raw.decode(enc)
            except UnicodeDecodeError:
                continue
            return pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False), enc
        raise ValueError(f"{path} を {self.encodings} のどれでも読めません")


class AnimeLabelBuilder(Analysis):
    """
    確認用の表（一致の強さごと）の decision を、元の候補の表と数字の列で突き合わせ、作品ごとのラベル表にする。

    入力：config — 設定（節 netflix_labels）、review_dir — 人が確かめた表のあるフォルダ、
          candidates_path — 照合の全件の表（作品名を正しく戻すため）、output_dir — 出力先
    出力：run() で、ラベル表（anime_labels）を書き出し、その場所を返す
    """

    name = "netflix"

    def __init__(self, config: Config | None = None,
                 review_dir: Path = paths.INTERIM,
                 candidates_path: Path = paths.INTERIM / "netflix_anime_candidates.csv",
                 output_dir: Path = paths.NETFLIX_ANIME_LABELS_CSV.parent) -> None:
        """
        設定と、読み書きする場所を決める。

        入力：config, review_dir, candidates_path, output_dir（クラスの説明を参照）
        出力：なし
        """
        super().__init__(output_dir=output_dir)
        self.config = config or Config()
        cfg = self.config.section("netflix_labels")
        self.reader = ReviewSheetReader(cfg["review_encodings"])
        self.key = list(cfg["review_key"])
        self.review_sheets: dict[str, str] = cfg["review_sheets"]
        self.review_dir = Path(review_dir)
        self.candidates_path = Path(candidates_path)

    def load(self) -> dict[str, pd.DataFrame]:
        """
        人が確かめた表と、照合の全件の表を読む。

        入力：なし
        出力：{"candidates": 照合の全件の表, 確認用の表の名前（例 "anime_review"）: その表（全列が文字列）, ...}
        """
        sheets = {name: self.reader.read(self.review_dir / f"netflix_{name}.csv")[0]
                  for name in self.review_sheets.values()}
        return {"candidates": pd.read_csv(self.candidates_path), **sheets}

    @staticmethod
    def parse_decision(value: str) -> bool | None:
        """
        decision の欄の値を、真偽値にする。

        入力：value — 例 "TRUE", "anime", "FALSE", "not_anime"（大文字・小文字は問わない）
        出力：True（アニメ）/ False（アニメでない）/ None（空欄や読めない値）
        """
        v = str(value).strip().lower()
        return True if v in TRUE_WORDS else False if v in FALSE_WORDS else None

    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        確認用の表ごとに decision を元の候補の表の作品名に戻し、ひとつのラベル表にまとめる。

        入力：data — {"candidates": 照合の全件の表, 確認用の表の名前: 確認用の表, ...}
        出力：{"anime_labels": 列 show_title, is_anime, mal_id, strength の表（作品名の順）}
              決めていない行・元の表と合わない行があれば、表の名前を添えて ValueError
        """
        cand = data["candidates"]
        cand = cand if "decision" in cand.columns else cand.assign(decision="")
        maker = NetflixAnimeCandidates(config=self.config)
        parts = []
        for strength, name in self.review_sheets.items():
            original = maker.review(cand, strength).astype({k: str for k in self.key})
            review = data[name].assign(is_anime=data[name]["decision"].map(self.parse_decision))
            undecided = review[review["is_anime"].isna()]
            if len(undecided):
                raise ValueError(f"{name}：decision が空か読めない行が {len(undecided)} 行あります"
                                 f"（mal_id {undecided['mal_id'].tolist()[:10]}）")
            # 数字の列の組が同じ作品（例 Top10 に1回だけ入った映画の続編2本）は、行を見分けられない。
            # 判定がそろっていればその判定を全員に付け、食い違っていれば止める
            conflict = review.groupby(self.key)["is_anime"].nunique()
            if (conflict > 1).any():
                ids = conflict[conflict > 1].reset_index()["mal_id"].tolist()
                raise ValueError(f"{name}：数字の列が同じ作品で判定が食い違っています（mal_id {ids}）。同じ判定にそろえる")
            review = review.drop_duplicates(self.key)
            merged = original.merge(review[self.key + ["is_anime"]], on=self.key, how="outer", indicator=True,
                                    validate="many_to_one")
            if not (merged["_merge"] == "both").all():
                raise ValueError(f"{name}：確認用の表と元の表で、合わない行があります（行を足したり消したりしていないか確かめる）")
            parts.append(merged[["show_title", "is_anime", "mal_id"]].assign(strength=strength))
        out = pd.concat(parts, ignore_index=True).astype({"is_anime": bool})
        return {"anime_labels": self.apply_overrides(out).sort_values("show_title").reset_index(drop=True)}

    def apply_overrides(self, labels: pd.DataFrame) -> pd.DataFrame:
        """
        設定の overrides に書いた作品の判定を、理由つきで上書きする（確認のあとで分かったことを、確認用の表に触らずに直すため）。

        入力：labels — 列 show_title, is_anime, mal_id, strength の表
        出力：列 override（上書きの理由。上書きしない行は空）を足した表。設定の作品がラベル表に無ければ ValueError
        """
        out = labels.assign(override="")
        for title, spec in self.config.section("netflix_labels").get("overrides", {}).items():
            hit = out["show_title"] == title
            if not hit.any():
                raise ValueError(f"上書きする作品 {title} がラベル表にありません")
            out.loc[hit, "is_anime"] = bool(spec["is_anime"])
            out.loc[hit, "override"] = spec["reason"]
        return out

if __name__ == "__main__":
    for path in AnimeLabelBuilder().run().values():
        print(f"written: {path}")  # コマンドとして実行したときの表示だけ
