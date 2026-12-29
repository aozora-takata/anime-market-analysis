"""フォルダの場所と、分析全体で共通の設定。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "reports" / "tables"
FIGURES = ROOT / "reports" / "figures"

TRENDS_JSON = RAW / "trends" / "cc_trends_2026-12-21.json"
BOXOFFICE_CSV = RAW / "boxoffice" / "boxoffice_mojo_2026-12-21.csv"
WDI_SMALL_CSV = RAW / "wdi" / "wdi_small_2015_2025.csv"
WDI_FULL_CSV = RAW / "wdi" / "WDICSV.csv"

# v2 で使うデータ
INTERIM = ROOT / "data" / "interim"
NETFLIX_TOP10_TSV = RAW / "netflix" / "all-weeks-countries.tsv"
MAL_ANIME_CSV = RAW / "mal_meta" / "anime_entries.csv"  # 作品一覧（名前の照合だけに使う）
NETFLIX_LABELS_CSV = INTERIM / "netflix_title_labels.csv"  # 手作業のラベル（列 title, content_type）
NETFLIX_ANIME_LABELS_CSV = CONFIG / "netflix_anime_labels.csv"  # 確定したアニメのラベル（GitHub に上げる）
RELEASE_LABELS_CSV = CONFIG / "netflix_release_labels.csv"  # 確定した配信の出し方のラベル（GitHub に上げる）
WDI_CSV = PROCESSED / "wdi.csv"  # 世界銀行 WDI（v1 の prepare で作る。国ごとの最新値）
TRENDS_SHIFT_CSV = PROCESSED / "trends_shift.csv"  # Google トレンドの検索の内訳（v1 の prepare で作る。15回の取得）
TRENDS_WEEKLY_CSV = PROCESSED / "trends_weekly.csv"  # 劇場版3作品の週ごとの検索（v1 の prepare で作る）
RELEASES_CSV = PROCESSED / "boxoffice.csv"  # 公開日を読む Box Office Mojo の整えた表（v1 の prepare で作る。興収の値を含むので GitHub に上げない）

BENCH = ["FR", "HK"]  # 既存拠点（比較の基準）
TARGETS = ["VN", "IN", "SA", "AE", "EG", "NG", "KE", "ZA"]  # まだ行き届いていない地域
EXCLUDE_EVENTS = ["JP", "KR", "CN"]  # 本国と、Google が主でない国
SEED = 42


def ensure_dirs() -> None:
    for p in (PROCESSED, TABLES, FIGURES):
        p.mkdir(parents=True, exist_ok=True)
