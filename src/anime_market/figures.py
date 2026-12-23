"""README 用の図（PNG）。色は赤1色を強調に使い、ほかは灰色。数字は reports/tables から読む。"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import paths  # noqa: E402

RED, DARK, MID, LIGHT, INK, SUB = "#C8102E", "#404040", "#8C8C8C", "#D0D0D0", "#1A1A1A", "#595959"
JA = {"FR": "フランス", "HK": "香港", "SA": "サウジアラビア", "VN": "ベトナム", "NG": "ナイジェリア", "ZA": "南アフリカ",
      "KE": "ケニア", "EG": "エジプト", "GB": "英国", "DE": "ドイツ", "TH": "タイ", "US": "米国", "BR": "ブラジル",
      "IN": "インド", "KR": "韓国", "JP": "日本"}


def _style() -> None:
    plt.rcParams.update({
        "font.family": ["Hiragino Sans", "Noto Sans CJK JP", "IPAexGothic", "sans-serif"],
        "font.size": 11, "axes.edgecolor": LIGHT, "axes.labelcolor": SUB, "xtick.color": SUB, "ytick.color": SUB,
        "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 13, "axes.titleweight": "bold",
        "axes.titlecolor": INK, "axes.titlelocation": "left", "figure.dpi": 150, "savefig.bbox": "tight",
    })


def _save(fig, name: str) -> None:
    fig.savefig(paths.FIGURES / name, facecolor="white")
    plt.close(fig)


def fig_shares() -> None:
    s = pd.read_csv(paths.TABLES / "01_entry_shares_one_piece.csv", index_col=0) * 100
    parts = [("anime", "アニメ", DARK, "white"), ("manga", "マンガ", MID, "white"), ("game", "ゲーム", LIGHT, INK),
             ("goods", "グッズ・カード", RED, "white")]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    y = np.arange(len(s))[::-1]
    left = np.zeros(len(s))
    for k, label, color, tc in parts:
        v = s[k].to_numpy()
        ax.barh(y, v, left=left, color=color, height=0.62, label=label, edgecolor="white", linewidth=2)
        for yi, li, vi in zip(y, left, v, strict=True):
            if vi >= 8:
                ax.text(li + vi / 2, yi, f"{vi:.0f}%", ha="center", va="center", color=tc, fontsize=10)
        left += v
    ax.set_yticks(y, [JA[c] for c in s.index])
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(lambda x, _: f"{x:.0f}%")
    ax.tick_params(length=0)
    ax.legend(ncol=4, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.1))
    ax.set_title("同じ作品でも、国によって検索の中身が違う（ONE PIECE の検索の内訳）")
    _save(fig, "fig1_shares_one_piece.png")


def fig_entry() -> None:
    t = pd.read_csv(paths.TABLES / "01_entry_intervals.csv").set_index(["set", "metric", "country"])
    rows = [("forms_dragon_ball", "game_index", "NG", "ゲーム"), ("forms_dragon_ball", "game_index", "ZA", "ゲーム"),
            ("forms_dragon_ball", "game_index", "KE", "ゲーム"), ("forms_one_piece", "manga_index", "SA", "マンガ"),
            ("forms_one_piece", "manga_index", "EG", "マンガ"), ("forms_one_piece", "goods_index", "VN", "グッズ・カード")]
    r = pd.DataFrame([{**t.loc[(s, m, c)].to_dict(), "label": f"{JA[c]}　{f}"} for s, m, c, f in rows])
    fig, ax = plt.subplots(figsize=(8, 3.8))
    y = np.arange(len(r))[::-1]
    colors = [RED] * 5 + [DARK]
    ax.barh(y, r["mid"], color=colors, height=0.6)
    ax.errorbar(r["mid"], y, xerr=[r["mid"] - r["lo"], r["hi"] - r["mid"]], fmt="none", ecolor=INK, capsize=3, lw=1.2)
    for yi, (_, row) in zip(y, r.iterrows(), strict=True):
        ax.text(row["hi"] + 0.08, yi, f"{row['mid']:.2f}倍" if row["mid"] < 0.5 else f"{row['mid']:.1f}倍",
                va="center", color=INK, fontsize=10)
    ax.axvline(1, color=MID, lw=1, ls="--")
    ax.text(1.03, y[-1] - 0.45, "仏・香港＝1", color=SUB, fontsize=9, va="center")
    ax.set_yticks(y, r["label"])
    ax.set_xlim(0, 4.3)
    ax.set_ylim(y[-1] - 0.7, y[0] + 0.5)
    ax.tick_params(length=0)
    ax.set_xlabel("検索に占める比重（仏・香港を1とした倍率。線は95%区間）")
    ax.set_title("アフリカはゲーム、中東はマンガ。ベトナムはグッズが約1割")
    _save(fig, "fig2_entry_index.png")


def fig_theatrical() -> None:
    c = pd.read_csv(paths.TABLES / "02_theatrical_weekly_curve.csv")
    real, fake = c[c["kind"] == "real"], c[c["kind"] == "placebo"]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.fill_between(real["e"], real["lo"] * 100, real["hi"] * 100, color=RED, alpha=0.15, lw=0, label="95%区間")
    ax.plot(real["e"], real["pct"] * 100, color=RED, lw=2, label="実際の公開日")
    ax.plot(fake["e"], fake["pct"] * 100, color=MID, lw=1.6, label="偽の公開日（40週前）")
    ax.axhline(0, color=LIGHT, lw=1)
    ax.axvline(0, color=LIGHT, lw=1, ls=":")
    peak = real.loc[real["pct"].idxmax()]
    ax.annotate(f"公開週 +{peak['pct'] * 100:.0f}%", (peak["e"], peak["pct"] * 100), xytext=(4, peak["pct"] * 100),
                color=INK, fontsize=10, arrowprops={"arrowstyle": "-", "color": SUB, "lw": 0.8})
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.set_xlabel("公開からの週（0＝公開週）")
    ax.set_ylabel("検索の伸び（未公開の国と比べて）")
    ax.legend(frameon=False, loc="upper right")
    ax.set_title("劇場公開の山は約1か月で消える（3作品・53の国と作品）")
    _save(fig, "fig3_theatrical_curve.png")


def fig_streaming() -> None:
    n = pd.read_csv(paths.TABLES / "03_streaming_netflix.csv", index_col=0)
    cs = ["GB", "DE", "TH", "NG", "ZA", "KE", "FR", "US", "BR", "IN", "EG", "KR", "JP", "SA", "VN"]
    v = 1 + n.loc[cs, "pct"]
    color = [RED if c in ("NG", "ZA", "KE") else DARK if c in ("VN", "SA", "JP") else LIGHT for c in cs]
    fig, ax = plt.subplots(figsize=(8, 4.6))
    y = np.arange(len(cs))[::-1]
    ax.barh(y, v, color=color, height=0.7)
    for yi, vi in zip(y, v, strict=True):
        ax.text(vi + 0.05, yi, f"{vi:.1f}倍", va="center", fontsize=9, color=INK)
    ax.set_yticks(y, [JA[c] for c in cs])
    ax.set_xlim(0, 4.5)
    ax.tick_params(length=0)
    ax.set_xlabel("公開後4週の検索 ÷ 公開前12週（赤＝アフリカ、黒＝伸びの小さい国）")
    ax.set_title("配信で大きく動く国と、ほとんど動かない国がある（Netflix 実写版 ONE PIECE）")
    _save(fig, "fig4_streaming_netflix.png")


def main() -> None:
    paths.ensure_dirs()
    _style()
    fig_shares()
    fig_entry()
    fig_theatrical()
    fig_streaming()
    print("figures: done")


if __name__ == "__main__":
    main()
