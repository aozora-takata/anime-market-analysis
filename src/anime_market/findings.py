"""reports/findings.md を、結果の表から自動で作る（スライド・README・面接資料の数字はここにそろえる）。"""
from __future__ import annotations

import pandas as pd

from . import paths

FILMS = {"dragon_ball": "ドラゴンボール超 スーパーヒーロー", "one_piece": "ONE PIECE FILM RED",
         "slam_dunk": "THE FIRST SLAM DUNK", "all": "3作品まとめて"}


def _ci(m, lo, hi, digits=2, pct=False):
    if pct:
        f = lambda v: "±0" if round(v * 100) == 0 else f"{v * 100:+.0f}"  # noqa: E731
        return f"{f(m)}%（{f(lo)}〜{f(hi)}%）"
    return f"{m:.{digits}f}（{lo:.{digits}f}〜{hi:.{digits}f}）"


def build() -> str:
    t = paths.TABLES
    iv = pd.read_csv(t / "01_entry_intervals.csv").set_index(["set", "metric", "country"])
    sn = pd.read_csv(t / "01_entry_signal_to_noise.csv").groupby("country")["ratio"].min()
    sh = pd.read_csv(t / "01_entry_shares_one_piece.csv", index_col=0)
    th = pd.read_csv(t / "02_theatrical_summary.csv")
    cv = pd.read_csv(t / "02_theatrical_weekly_curve.csv")
    nf = pd.read_csv(t / "03_streaming_netflix.csv", index_col=0)
    gr = pd.read_csv(t / "03_streaming_groups.csv").set_index("group")
    noise = pd.read_csv(t / "03_streaming_noise.csv").iloc[0]
    bm = pd.read_csv(t / "A_boxoffice_models.csv").set_index("model")
    br = pd.read_csv(t / "A_boxoffice_robustness.csv").set_index("model")

    L = ["# 分析結果（確定した数字）", "",
         "> このファイルは `python -m anime_market.findings` で結果の表から自動で作っています。手で書き換えないでください。",
         "> データ：Google トレンド（2026-12-21 取得）、Box Office Mojo（2026-12-21 取得）、世界銀行 WDI。［ ］や（ ）は95%区間。", ""]

    L += ["## 01 入口：国ごとに、検索の中身が違う", "",
          "ONE PIECE の検索の内訳（中央値。15回の取得 × 整数の丸めの揺れ200回）", "",
          "| 国 | アニメ | マンガ | ゲーム | グッズ・カード |", "|---|---|---|---|---|"]
    for c, r in sh.iterrows():
        L.append(f"| {c} | {r['anime']:.0%} | {r['manga']:.0%} | {r['game']:.0%} | {r['goods']:.0%} |")
    L += ["", "仏・香港を1としたときの比重", "", "| 国 | 入口 | 作品 | 比重（95%区間） |", "|---|---|---|---|"]
    for s, m, c, form, ip in [("forms_dragon_ball", "game_index", "NG", "ゲーム", "ドラゴンボール"),
                              ("forms_dragon_ball", "game_index", "ZA", "ゲーム", "ドラゴンボール"),
                              ("forms_dragon_ball", "game_index", "KE", "ゲーム", "ドラゴンボール"),
                              ("forms_one_piece", "manga_index", "SA", "マンガ", "ONE PIECE"),
                              ("forms_one_piece", "manga_index", "EG", "マンガ", "ONE PIECE"),
                              ("forms_one_piece", "anime_index", "VN", "アニメ", "ONE PIECE"),
                              ("forms_one_piece", "goods_index", "VN", "グッズ・カード", "ONE PIECE")]:
        r = iv.loc[(s, m, c)]
        L.append(f"| {c} | {form} | {ip} | {_ci(r['mid'], r['lo'], r['hi'])} |")
    r = iv.loc[("titles", "op_per_naruto", "SA")]
    L += ["", f"- サウジアラビアの ONE PIECE ÷ NARUTO：{_ci(r['mid'], r['lo'], r['hi'])}",
          f"- 国の差 ÷ 取り直しの揺れ（Aitchison 距離、国ごとの小さい方）：{sn.min():.1f}〜{sn.max():.1f}倍", ""]

    L += ["## 02 劇場公開：検索の山は約1か月", "",
          "国ごとの差の差（対照＝その週にまだ公開していない国）。日本・韓国・中国は除く。", "",
          "| 作品 | 種類 | 公開〜3週 | 4〜12週 | 13〜26週 | 国の数 |", "|---|---|---|---|---|---|"]
    for f in FILMS:
        for k in ("real", "placebo"):
            g = th[(th["film"] == f) & (th["kind"] == k)].set_index("window")
            cells = [_ci(*g.loc[w, ["pct", "lo", "hi"]], pct=True) for w in ["w0_3", "w4_12", "w13_26"]]
            kind = "実際の公開日" if k == "real" else "偽の公開日（40週前）"
            L.append(f"| {FILMS[f]} | {kind} | {' | '.join(cells)} | {int(g['n'].iloc[0])} |")
    pk = cv[(cv["kind"] == "real") & (cv["e"] == 0)].iloc[0]
    L += ["", f"- 公開週の伸び：{_ci(pk['pct'], pk['lo'], pk['hi'], pct=True)}", ""]

    L += ["## 03 配信：Netflix 実写版 ONE PIECE（2023-08-31、全世界同時）", "",
          f"公開後4週の検索 ÷ 公開前12週。偽の日{int(noise['placebo_dates'])}通りで測った国の差の揺れ（log の標準偏差）は {noise['noise_sd_log']:.3f}。", "",
          "| 国・地域 | 伸び |", "|---|---|"]
    for gname, r in gr.iterrows():
        L.append(f"| {gname}（{r['countries']}） | {r['ratio']:.1f}倍 |")
    for c in ["VN", "SA", "JP"]:
        L.append(f"| {c} | {1 + nf.loc[c, 'pct']:.1f}倍（z = {nf.loc[c, 'z']:.1f}） |")
    L.append("")

    L += ["## 付録A 検索と興収（予測。因果ではない）", "",
          "| モデル | R² | 国を1つ抜いた交差検証の R² |", "|---|---|---|"]
    for m, r in bm.iterrows():
        L.append(f"| {m} | {r['R2']:.2f} | {r['R2_cv']:.2f} |")
    b = br.loc["本推定"]
    L += ["", f"- 公開前の検索の弾力性：{_ci(b['coef'], b['lo'], b['hi'])} → 検索が2倍の国は、1人当たり興収が約{2 ** b['coef']:.1f}倍",
          "- 頑健性：" + "、".join(f"{m} {_ci(r['coef'], r['lo'], r['hi'])}（n={int(r['n'])}）"
                                for m, r in br.iterrows() if m != "本推定"), ""]
    return "\n".join(L)


def main() -> None:
    (paths.ROOT / "reports" / "findings.md").write_text(build(), encoding="utf-8")
    print("findings.md: done")


if __name__ == "__main__":
    main()
