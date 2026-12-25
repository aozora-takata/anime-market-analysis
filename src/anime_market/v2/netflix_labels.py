"""#1 Netflix Top10 の作品のうち「アニメかもしれない」候補を、確認用の一覧に書き出す。

使い方：.venv/bin/python -m anime_market.v2.netflix_labels
出力：data/interim/netflix_anime_candidates.csv（照合の全件）
      data/interim/netflix_anime_review.csv（強い一致）・netflix_anime_review_weak.csv（弱い一致）
      （人が確かめる表。decision に TRUE / FALSE を入れる。判定が入っていれば上書きしない）
      どちらも GitHub には上げない
「日本のアニメ」＝日本のスタジオが作ったアニメ（原作の国は問わない）
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from .. import paths
from .base import Analysis, Config
from .loaders import MalAnimeLoader, NetflixTop10Loader
from .title_match import TitleMatcher


class NetflixAnimeCandidates(Analysis):
    """
    Netflix Top10 の作品名を MyAnimeList の作品一覧と照合し、アニメの候補を根拠つきで並べる。

    入力：config — 設定（節 netflix_labels）、labels_path — 既にある手作業のラベルの場所、output_dir — 出力先
    出力：run() で、候補一覧（anime_candidates）と、一致の強さごとの確認用の表（anime_review*）を書き出し、その場所を返す
    """

    name = "netflix"

    def __init__(self, config: Config | None = None, labels_path: Path = paths.NETFLIX_LABELS_CSV,
                 output_dir: Path = paths.INTERIM) -> None:
        """
        設定と、読み書きする場所を決める。

        入力：config — v2 の設定（省略時は config/v2.yaml）、labels_path — 手作業のラベル、output_dir — 出力先
        出力：なし
        """
        super().__init__(output_dir=output_dir)
        cfg = (config or Config()).section("netflix_labels")
        self.matcher = TitleMatcher(cfg["min_members"], cfg["min_key_length"], cfg["type_map"])
        self.labels_path = Path(labels_path)
        self.review_sheets: dict[str, str] = cfg["review_sheets"]

    def load(self) -> dict[str, pd.DataFrame]:
        """
        Netflix Top10・MyAnimeList の作品一覧・既にある手作業のラベルを読む。

        入力：なし
        出力：{"top10": Top10 の表, "mal": 作品一覧の表, "labels": 列 title, content_type の表（無ければ空）}
        """
        labels = (pd.read_csv(self.labels_path) if self.labels_path.exists()
                  else pd.DataFrame(columns=["title", "content_type"]))
        return {"top10": NetflixTop10Loader().load(), "mal": MalAnimeLoader().load(), "labels": labels}

    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        照合し、既にある手作業のラベルを横に並べ、確認の欄（decision）を空で足す。

        入力：data — load() の戻り値
        出力：{"anime_candidates": TitleMatcher.match() の列 ＋ existing_label, decision の表,
               確認用の表の名前（例 "anime_review"）: その強さの review() の表, ...}
        """
        cand = self.matcher.match(data["top10"], data["mal"])
        lab = data["labels"].rename(columns={"title": "show_title", "content_type": "existing_label"})
        cand = cand.merge(lab[["show_title", "existing_label"]], on="show_title", how="left")
        cand["decision"] = ""  # 人が確かめて anime / not_anime を入れる
        sheets = {name: self.review(cand, strength) for strength, name in self.review_sheets.items()}
        return {"anime_candidates": cand, **sheets}

    def review(self, cand: pd.DataFrame, strength: str) -> pd.DataFrame:
        """
        人が確かめる表を作る。指定した強さの一致だけに絞り、確かめやすい列の順に並べる。

        入力：cand — compute() の anime_candidates の表、strength — 一致の強さ（"強い" / "弱い"）
        出力：列 show_title, category, slots, n_countries, netflix_first_year, matched_text,
              mal_title, mal_english, mal_type, mal_start_year, mal_studios, mal_members, mal_id, decision の表
              （Top10 に入った回数の多い順）
        """
        r = cand[cand["strength"] == strength].copy()
        r["netflix_first_year"] = pd.to_datetime(r["first_week"]).dt.year
        cols = ["show_title", "category", "slots", "n_countries", "netflix_first_year", "matched_text",
                "mal_title", "mal_english", "mal_type", "mal_start_year", "mal_studios", "mal_members", "mal_id",
                "decision"]
        return r[cols].sort_values("slots", ascending=False).reset_index(drop=True)

    @staticmethod
    def has_decisions(path: Path) -> bool:
        """
        確認用の表に、人が入れた判定がひとつでもあるかを調べる。
        判定の列は英数字だけなので、どんな文字コードでも読める latin-1 で読む（Excel で保存した表でも失敗しない）。

        入力：path — 確認用の表の場所
        出力：判定が1つでも入っていれば True。ファイルが無いか、判定が全部空なら False
        """
        if not Path(path).exists():
            return False
        df = pd.read_csv(io.StringIO(Path(path).read_bytes().decode("latin-1")), dtype=str, keep_default_na=False)
        return "decision" in df.columns and df["decision"].str.strip().ne("").any()

    def save(self, results: dict[str, pd.DataFrame]) -> dict[str, Path]:
        """
        結果の表を書く。ただし、人が判定を入れた確認用の表は上書きしない（確認の作業を消さないため）。

        入力：results — compute() の戻り値
        出力：書いたファイルの場所の辞書（上書きしなかった表は含まない）。
              上書きしなかった表の名前は self.kept に入る
        """
        self.kept = sorted(k for k in results if k.startswith("anime_review")
                           and self.has_decisions(self.output_dir / f"{self.name}_{k}.csv"))
        return super().save({k: v for k, v in results.items() if k not in self.kept})


if __name__ == "__main__":
    job = NetflixAnimeCandidates()
    for path in job.run().values():
        print(f"written: {path}")  # コマンドとして実行したときの表示だけ
    for key in job.kept:
        print(f"kept（判定が入っているので上書きしない）: {job.name}_{key}.csv")
