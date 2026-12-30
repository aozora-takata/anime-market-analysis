"""アニメのシーズンごとの「配信の出し方」（毎週配信・一挙配信）のラベルを作る（#13）。

1. ReleaseCandidates：Top10 に何度も入ったアニメのシーズンを並べ、確認用の表を作る（判定は空欄）
2. ユーザーが確認用の表の decision に weekly・batch・unknown を入れる（推測では埋めない）
3. ReleaseLabelBuilder：確認した表から、確定したラベル（config/netflix_release_labels.csv）を作る
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .. import paths
from .anime_labels import ReviewSheetReader
from .base import Analysis, Config
from .loaders import AnimeLabelsLoader, NetflixTop10Loader
from .netflix_labels import NetflixAnimeCandidates


class ReleaseCandidates(Analysis):
    """
    Top10（TV）に設定の回数以上入ったアニメのシーズンを、多い順に並べた確認用の表を作る。

    入力：config — v2 の設定（節 release_format）、output_dir — 書き出すフォルダ（既定は data/interim）
    出力：run() で netflix_release_candidates.csv（元の題名の控え）と netflix_release_review.csv（確認用）を書く
    """

    name = "netflix_release"

    def __init__(self, config: Config | None = None, output_dir: Path = paths.INTERIM) -> None:
        """
        設定を読む。

        入力：config — v2 の設定（省略時は config/v2.yaml）、output_dir — 書き出すフォルダ
        出力：なし
        """
        super().__init__(output_dir=output_dir)
        self.cfg = (config or Config()).section("release_format")
        self.kept: list[str] = []

    def load(self) -> dict[str, pd.DataFrame]:
        """
        Netflix Top10 と、アニメのラベル表を読む。

        入力：なし
        出力：{"top10": Top10 の表, "labels": ラベル表}
        """
        return {"top10": NetflixTop10Loader().load(), "labels": AnimeLabelsLoader().load()}

    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        アニメのシーズンごとに、Top10 に入った回数・国の数・最初と最後の週を数え、確認用の表にする。

        入力：data — {"top10": Top10 の表, "labels": 列 show_title, is_anime の表}
        出力：{"candidates": 確認用と同じ表（元の題名の控え）,
               "review": 列 id, show_title, season_title, rows, countries, first_week, last_week, span_weeks,
                         decision（空欄）, decision_jp（空欄。日本だけ出し方が違うときに入れる）, note（空欄）の表
                         （回数の多い順。id は 1 から）}
        """
        anime = set(data["labels"].loc[data["labels"]["is_anime"].astype(bool), "show_title"])
        tv = data["top10"]
        tv = tv[(tv["category"] == "TV") & tv["show_title"].isin(anime)]
        g = tv.groupby(["show_title", "season_title"]).agg(rows=("week", "size"), countries=("country", "nunique"),
                                                           first_week=("week", "min"), last_week=("week", "max"))
        g = g[g["rows"] >= self.cfg["min_rows"]].reset_index()
        g["span_weeks"] = (g["last_week"] - g["first_week"]).dt.days // 7 + 1
        g = g.sort_values(["rows", "show_title", "season_title"], ascending=[False, True, True]).reset_index(drop=True)
        g.insert(0, "id", range(1, len(g) + 1))
        for c in ["first_week", "last_week"]:
            g[c] = g[c].dt.strftime("%Y-%m-%d")
        g = g.assign(decision="", decision_jp="", note="")
        return {"candidates": g, "review": g.copy()}

    def save(self, results: dict[str, pd.DataFrame]) -> dict[str, Path]:
        """
        結果の表を書く。ただし、人が判定を入れた確認用の表は上書きしない。

        入力：results — compute() の戻り値
        出力：書いたファイルの場所の辞書。上書きしなかった表の名前は self.kept に入る
        """
        self.kept = [k for k in ["review"]
                     if NetflixAnimeCandidates.has_decisions(self.output_dir / f"{self.name}_{k}.csv")]
        return super().save({k: v for k, v in results.items() if k not in self.kept})


class ReleaseLabelBuilder(Analysis):
    """
    確認した表から、シーズンごとの配信の出し方のラベルを作る。題名は id で元の表に戻す（Excel の文字化けを防ぐ）。

    入力：config — v2 の設定（節 release_format・netflix_labels）、output_dir — 書き出すフォルダ（既定は config）
    出力：run() で config/netflix_release_labels.csv（列 show_title, season_title, release, release_jp）を書く
    """

    name = "netflix_release"

    def __init__(self, config: Config | None = None, output_dir: Path = paths.CONFIG,
                 review_dir: Path = paths.INTERIM) -> None:
        """
        設定と、確認用の表の場所を決める。

        入力：config — v2 の設定、output_dir — ラベルを書くフォルダ、review_dir — 確認用の表のフォルダ
        出力：なし
        """
        super().__init__(output_dir=output_dir)
        cfg = config or Config()
        self.cfg = cfg.section("release_format")
        self.encodings = cfg.section("netflix_labels")["review_encodings"]
        self.review_dir = Path(review_dir)

    def load(self) -> dict[str, pd.DataFrame]:
        """
        元の題名の控えと、確認した表を読む（確認した表は Excel で保存した文字コードでも読む）。

        入力：なし
        出力：{"candidates": 控えの表, "review": 確認した表}
        """
        cand = pd.read_csv(self.review_dir / "netflix_release_candidates.csv", keep_default_na=False)
        review, _ = ReviewSheetReader(self.encodings).read(self.review_dir / "netflix_release_review.csv")
        return {"candidates": cand, "review": review}

    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        判定を確かめ（空欄や決まっていない値があれば止める）、id で元の題名に戻してラベルにする。
        decision_jp（日本だけの判定）が空欄なら、日本も decision と同じとする。

        入力：data — {"candidates": 列 id, show_title, season_title の表, "review": 列 id, decision（, decision_jp）の表}
        出力：{"labels": 列 show_title, season_title, release（日本以外）, release_jp（日本）の表（id の順）}
        """
        review = data["review"].copy()
        if "decision_jp" not in review.columns:
            review["decision_jp"] = ""
        review["id"] = pd.to_numeric(review["id"])
        review["release"] = review["decision"].astype(str).str.strip().str.lower()
        jp = review["decision_jp"].fillna("").astype(str).str.strip().str.lower()
        review["release_jp"] = jp.where(jp != "", review["release"])
        bad = review[~review["release"].isin(self.cfg["decisions"]) | ~review["release_jp"].isin(self.cfg["decisions"])]
        if not bad.empty:
            raise ValueError(f"decision・decision_jp が空欄か、{self.cfg['decisions']} 以外の行があります"
                             f"（id {bad['id'].tolist()}）")
        cand = data["candidates"][["id", "show_title", "season_title"]]
        merged = cand.merge(review[["id", "release", "release_jp"]], on="id", how="outer", indicator=True,
                            validate="one_to_one")
        if (merged["_merge"] != "both").any():
            raise ValueError("確認した表と控えの表で、id がそろっていません")
        cols = ["show_title", "season_title", "release", "release_jp"]
        return {"labels": merged.sort_values("id")[cols].reset_index(drop=True)}


if __name__ == "__main__":
    import sys

    job = ReleaseLabelBuilder() if "--build" in sys.argv else ReleaseCandidates()
    for path in job.run().values():
        print(f"written: {path}")  # コマンドとして実行したときの表示だけ
    for key in getattr(job, "kept", []):
        print(f"kept（判定が入っているので上書きしない）: {job.name}_{key}.csv")
