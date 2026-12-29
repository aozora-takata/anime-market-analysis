"""v2 の仮スライド：主張の順に、1枚に1つの主張と、それを支える数字と図を並べる（#6）。

本番のスライドは Goodnotes で作る。ここでは、主張の整理（outline.md）と、図を貼った仮の PDF を、結果の表から作る。
数字はすべて reports/tables から入れ、手で書かない。
"""
from __future__ import annotations

import html as html_lib
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .. import paths
from .base import Config
from .findings import FindingsV2, pct, pct_ci, signed

OUT_DIR = paths.ROOT / "reports" / "slides_v2"


@dataclass
class Slide:
    """
    仮スライドの1枚。

    入力：key — 名前、title — 主張（結論の1文）、points — 主張を支える数字の文、figures — 図のファイル名、
          lead — 題の下の短い説明、appendix — 付録か
    出力：なし（データの入れ物）
    """

    key: str
    title: str
    points: list[str] = field(default_factory=list)
    figures: list[str] = field(default_factory=list)
    lead: str = ""
    appendix: bool = False


class DraftDeck:
    """
    結果の表から、主張の順に仮スライドを作り、outline.md・draft.html・draft.pdf に書く。

    入力：config — v2 の設定、table_dir — 結果の表のフォルダ、figure_dir — 図のフォルダ、out_dir — 書き出すフォルダ
    出力：run() で、書き出したファイルの場所の辞書を返す
    """

    def __init__(self, config: Config | None = None, table_dir: Path = paths.TABLES,
                 figure_dir: Path = paths.FIGURES, out_dir: Path = OUT_DIR) -> None:
        """
        設定と、表・図・出力の場所を決める。

        入力：config — v2 の設定（省略時は config/v2.yaml）、table_dir, figure_dir, out_dir — フォルダ
        出力：なし
        """
        self.config = config or Config()
        d = self.config.data
        self.cfg = self.config.section("draft_slides")
        self.names: dict[str, str] = d["country_names"]
        self.fig_cfg = d.get("figures", {})
        self.q2_cfg, self.q3_cfg = d["q2_entry"], d["q3_theatrical"]
        self.table_dir, self.figure_dir, self.out_dir = Path(table_dir), Path(figure_dir), Path(out_dir)

    def load(self) -> dict[str, pd.DataFrame]:
        """
        findings_v2 と同じ結果の表と、残る確率の曲線の表を読む。

        入力：なし
        出力：表の呼び名 → 表 の辞書（FindingsV2.load() の表に "q3_km" を足したもの）
        """
        t = FindingsV2(config=self.config, table_dir=self.table_dir).load()
        t["q3_km"] = pd.read_csv(self.table_dir / "q3_streaming_km.csv")
        return t

    def _full_years(self, ry: pd.DataFrame) -> pd.Series:
        """
        地域×年の表から、データが1年分そろった年だけを選ぶ。

        入力：ry — 列 region, year, weeks, share の表
        出力：その年の、データの週の数（index が年）
        """
        weeks = ry.groupby("year")["weeks"].max()
        return weeks[weeks >= self.fig_cfg["full_year_weeks"]]

    def q1(self, t: dict[str, pd.DataFrame]) -> list[Slide]:
        """
        Q1（どの国で見られているか）の2枚と、付録（国の特徴）の1枚を作る。

        入力：t — load() の辞書
        出力：Slide のリスト
        """
        share, ry = t["share"].sort_values("share", ascending=False), t["region_year"]
        full = self._full_years(ry)
        last_full = full.index.max()
        by_region = ry[ry["year"] == last_full].set_index("region")["share"].sort_values(ascending=False)
        top2, low2 = list(by_region.index[:2]), list(by_region.index[-2:])
        low_max = share[share["region"].isin(low2)]["share"].max()
        top = share.head(self.cfg["top_countries"])
        where = Slide("q1_where", f"日本のアニメは、{top2[0]}と{top2[1]}でよく見られている",
                      lead=f"Netflix の TV の Top10 の枠のうち、日本のアニメが占めた割合（{len(share)}か国）",
                      points=[f"{self.names[r.country]} {pct_ci(r.share, r.lo, r.hi)}" for r in top.itertuples()]
                      + [f"{'・'.join(low2)}の国は、いちばん高い国でも {pct(low_max)}"],
                      figures=["v2_q1_share.png"])

        r1 = top2[0]
        s = ry[ry["region"] == r1].set_index("year")["share"]
        y0, last = s.index.min(), s.index.max()
        weeks_last = int(ry.loc[ry["year"] == last, "weeks"].max())
        weeks_first = int(ry.loc[ry["year"] == y0, "weeks"].max())
        trend = Slide("q1_trend", f"{r1}では、日本のアニメの割合が{s[last_full] / s[y0]:.0f}倍に増えた",
                      lead="地域ごとの、日本のアニメの割合の年ごとの動き",
                      points=[f"{r1}：{y0}年 {pct(s[y0])} → {last_full}年 {pct(s[last_full])}"
                              + (f"（{y0}年は{weeks_first}週分）" if y0 not in full.index else ""),
                              f"{last}年は{weeks_last}週分で {pct(s[last])}"],
                      figures=["v2_q1_region_year.png"])
        if last == last_full:
            trend.points = trend.points[:1]

        reg = t["regression"].iloc[0]
        gdp = Slide("q1_gdp", "1人当たりGDP が高い国ほど、日本のアニメの割合は低い傾向がある", appendix=True,
                    lead=f"準二項のロジスティック回帰（{int(reg['n_countries'])}か国、日本・ロシアを除く）",
                    points=[f"{reg['label']}：オッズ {reg['odds_ratio']:.2f}倍（{reg['or_lo']:.2f}〜{reg['or_hi']:.2f}）",
                            "国の特徴3つでは国ごとの差の多くを説明できないので、傾向として読む"])
        return [where, trend, gdp]

    def q2(self, t: dict[str, pd.DataFrame]) -> list[Slide]:
        """
        Q2（何から入るか）の1枚と、付録（型の確かさ）の1枚を作る。

        入力：t — load() の辞書
        出力：Slide のリスト
        """
        labels = self.q2_cfg["entry_labels"]
        cl = t["q2_clusters"].sort_values("n_countries", ascending=False)
        examples = self.fig_cfg["q2_label_countries"]
        points = []
        for r in cl.itertuples():
            shares = "・".join(f"{labels[e]} {getattr(r, e):.0f}%" for e in labels)
            members = r.countries.split(", ")
            ex = "・".join(self.names[c] for c in examples if c in members)
            points.append(f"{r.type}（{r.n_countries}か国）：{shares}。例 {ex}")
        cols = t["q2_cols"].set_index("entry")["dim1"]
        dim1 = t["q2_inertia"].set_index("dim")["share"]["dim1"]
        right, left = labels[cols.idxmax()], "・".join(labels[e] for e in cols[cols < 0].sort_values().index)
        main = self.q2_cfg["set_labels"][self.q2_cfg["main_set"]]
        entry = Slide("q2_entry", f"作品の入口は、{'と'.join(cl['type'])}の{len(cl)}つに分かれる",
                      lead=f"{main} の Google 検索の内訳（{len(t['q2_table'])}か国）を、国と入口の地図にした",
                      points=points + [f"地図の横の軸（国ごとの差の{dim1 * 100:.0f}%）は {right} 対 {left}"],
                      figures=["v2_q2_map.png"])
        chk = t["q2_check"].iloc[0]
        check = Slide("q2_check", "型の分かれ方は、別の作品でもほぼ同じ", appendix=True,
                      lead="ウォード法の樹形図で、いちばん大きく分かれる位置で切った",
                      points=[f"{self.q2_cfg['set_labels'][chk['set']]}で同じ手順を回すと、型の一致は "
                              f"{chk['ari']:.2f}（1＝完全に一致、{int(chk['n_countries'])}か国）"],
                      figures=["v2_q2_dendrogram.png"])
        return [entry, check]

    def q3(self, t: dict[str, pd.DataFrame]) -> list[Slide]:
        """
        Q3（劇場公開・配信の効果）の2枚を作る。

        入力：t — load() の辞書
        出力：Slide のリスト
        """
        bins, films, windows = t["q3_bins"], self.q3_cfg["films"], self.q3_cfg["windows"]
        w_first, w_last = list(windows)[0], list(windows)[-1]
        points = []
        for f, name in films.items():
            b = bins[bins["film"] == f].set_index("window")
            if b.empty:
                continue
            first = f"公開〜{windows[w_first][1]}週 {signed(b.loc[w_first, 'pct'])}%" \
                    f"（{signed(b.loc[w_first, 'pct_lo'])}〜{signed(b.loc[w_first, 'pct_hi'])}%）"
            a, z = windows[w_last]
            points.append(f"{name}：{first}、{a}〜{z}週 {signed(b.loc[w_last, 'pct'])}%")
        theater = Slide("q3_theater", f"劇場公開で検索が上がるのは、公開から{windows[w_first][1]}週ほど",
                        lead="公開した国の検索を、同じ週にまだ公開していない国と比べた",
                        points=points, figures=["v2_q3_theatrical.png"])

        cox = t["q3_cox"].set_index("region")
        focus = self.cfg["focus_region"]
        faster = cox[(cox.index != "全体") & (cox["hr_lo"] > 1)].sort_values("hr", ascending=False)
        km = t["q3_km"]
        km = km[km["region"] == focus].set_index(["is_anime", "t"])["surv"]
        w1, w2 = self.cfg["km_weeks"]
        points = ["抜けやすさ（アニメでない作品＝1）："
                  + "、".join(f"{r} {h:.2f}倍" for r, h in faster["hr"].head(2).items())]
        points.append(f"{focus}：{w1}週を超えて残る確率 アニメ {km[(True, w1)] * 100:.0f}%・アニメでない作品 "
                      f"{km[(False, w1)] * 100:.0f}%。{w2}週を超えると アニメ {km[(True, w2)] * 100:.0f}%・"
                      f"アニメでない作品 {km[(False, w2)] * 100:.0f}%")
        steady = focus in cox.index and cox.loc[focus, "hr_lo"] <= 1 <= cox.loc[focus, "hr_hi"]
        title = (f"{focus}以外では、アニメは Top10 に入っても早く抜ける" if steady and not faster.empty
                 else "アニメが Top10 に残る長さは、地域によって違う")
        stream = Slide("q3_stream", title, lead="国ごとの Netflix の TV の Top10 に、作品が続けて入っていた週",
                       points=points, figures=["v2_q3_survival.png", "v2_q3_cox.png"])
        return [theater, stream]

    def q3_release(self, t: dict[str, pd.DataFrame]) -> list[Slide]:
        """
        Q3 の配信の出し方（#13）の1枚と、それを受けた考察（自分ならこう考える）の1枚を作る。
        考察では、早く抜ける作品の名前は出さず、出し方で書く。「すべき」とは書かない。

        入力：t — load() の辞書（"q3r_cox", "q3r_summary", "q3_bins" を使う）
        出力：Slide のリスト
        """
        cox = t["q3r_cox"].set_index(["region", "term"])
        summ = t["q3r_summary"].set_index(["region", "group"])["surv_4"]
        w, b, bw = (cox.loc[("全体", k)] for k in ("weekly", "batch", "batch_vs_weekly"))
        focus = self.cfg["focus_region"]
        clear = w["hr_hi"] < 1 < b["hr_lo"]
        title = ("一挙配信のアニメは早く抜け、毎週配信のアニメは長く残る" if clear
                 else "配信の出し方で、アニメが Top10 に残る長さは違う")
        points = [f"抜けやすさ（アニメでない作品＝1）：毎週配信 {w['hr']:.2f}倍（{w['hr_lo']:.2f}〜{w['hr_hi']:.2f}）、"
                  f"一挙配信 {b['hr']:.2f}倍（{b['hr_lo']:.2f}〜{b['hr_hi']:.2f}）",
                  f"4週を超えて残る確率：毎週配信 {summ[('全体', 'weekly')] * 100:.0f}%・一挙配信 "
                  f"{summ[('全体', 'batch')] * 100:.0f}%・アニメでない作品 {summ[('全体', 'other')] * 100:.0f}%"]
        if (focus, "batch_vs_weekly") in cox.index:
            points.append(f"一挙配信は毎週配信の {bw['hr']:.1f}倍 抜けやすい。{focus}では "
                          f"{cox.loc[(focus, 'batch_vs_weekly'), 'hr']:.1f}倍")
        slow = [r for r in dict.fromkeys(cox.index.get_level_values("region"))
                if r != "全体" and (r, "weekly") in cox.index and cox.loc[(r, "weekly"), "hr_lo"] > 1]
        if slow:
            points.append(f"例外：{'・'.join(slow)}では、毎週配信のアニメも早く抜ける")
        release = Slide("q3_release", title, lead="アニメの滞在を、そのシーズンの配信の出し方（毎週・一挙）で分けた",
                        points=points, figures=["v2_q3_release_survival.png", "v2_q3_release_cox.png"])

        windows = self.q3_cfg["windows"]
        weeks = windows[list(windows)[0]][1]
        ideas = [f"劇場公開でも、検索が上がるのは公開から{weeks}週ほど。話題は一度の山では長く続かない",
                 "毎週配信は、次の話までの1週間ごとに話題の山を作り直せる。長く残る理由はここにあると考える（仮説）",
                 "自分なら、1話ごとに続きが気になる終わり方の構成と、毎週配信を組み合わせて、山を何度も作る形を考える"]
        if slow:
            ideas.append(f"ただし{'・'.join(slow)}では毎週配信でも早く抜ける。出し方だけでなく、入口（Q2）に合わせた広げ方も要る")
        ideas.append("限界：出し方は作品ごとに決められていて無作為ではない。出し方を変えたときの効果までは確かめていない")
        thought = Slide("q3_thought", "（考察）長く残る作品にするなら、話題の山を毎週作り直す形を考える",
                        lead="Q3 の結果から、自分ならこう考える", points=ideas)
        return [release, thought]

    def slides(self, t: dict[str, pd.DataFrame]) -> list[Slide]:
        """
        表紙・問い・Q1〜Q3・まとめ・付録の順に、すべての仮スライドを作る。

        入力：t — load() の辞書
        出力：Slide のリスト（本編のあとに付録）
        """
        q1, q2, q3 = self.q1(t), self.q2(t), self.q3(t)
        q3r = self.q3_release(t)
        bins = t["q3_bins"]
        n_events = int(bins.loc[bins["film"] == "all", "n_events"].iloc[0])
        years = t["region_year"]["year"]
        main = self.q2_cfg["set_labels"][self.q2_cfg["main_set"]]
        title = Slide("title", "日本のアニメIPは、どの国で、何から広がるか",
                      lead="Netflix の Top10・Google 検索・劇場版の公開日で確かめる（仮スライド）")
        questions = Slide("questions", "3つの問いを、視聴の結果のデータで確かめる",
                          points=["Q1 どの国で、日本のアニメはよく見られているか",
                                  "Q2 国によって、作品の入口（アニメ・マンガ・ゲーム・グッズ）は違うか",
                                  "Q3 劇場公開と配信は、関心をどれだけ・いつまで動かすか",
                                  f"データ：Netflix の国別 Top10（{len(t['share'])}か国、{years.min()}〜{years.max()}年）、"
                                  f"Google 検索（{main}、{len(t['q2_table'])}か国）、"
                                  f"劇場版{len(self.q3_cfg['films'])}作品の公開日（{n_events}か国の公開）"])
        main_slides = [q1[0], q1[1], q2[0], *q3, q3r[0]]
        summary = Slide("summary", "まとめ", points=[s.title for s in main_slides])
        methods = Slide("methods", "使った手法", appendix=True, points=[
            "Q1 割合の区間：ブロック・ブートストラップ（13週ずつ引き直す）",
            "Q1 国の特徴：準二項のロジスティック回帰（オッズ比）",
            "Q2 地図：コレスポンデンス分析（数量化Ⅲ類）",
            "Q2 国の型：ウォード法のクラスター分析",
            "Q3 劇場公開：差の差（国と週の効果を入れた重回帰）",
            "Q3 配信：カプラン・マイヤー法、Cox 比例ハザードモデル（配信の出し方は3つの群で比べる）"])
        return [title, questions, *main_slides, q3r[1], summary, methods, q1[2], q2[1]]

    def outline(self, slides: list[Slide]) -> str:
        """
        主張の整理（Markdown）を作る。1枚ごとに、主張・説明・数字・図を並べる。

        入力：slides — slides() のリスト
        出力：Markdown の文字列
        """
        L = ["# 仮スライドの主張（v2）", "",
             "> `python -m anime_market.v2.draft_slides` で結果の表から自動で作っています。手で書き換えないでください。",
             "> 本番のスライドは、この順と reports/figures の図を使って Goodnotes で作る。", ""]
        for i, s in enumerate(slides, 1):
            L.append(f"## {i}. {'（付録）' if s.appendix else ''}{s.title}")
            if s.lead:
                L += ["", s.lead]
            if s.points:
                L += [""] + [f"- {p}" for p in s.points]
            if s.figures:
                L += ["", "図：" + "、".join(f"`reports/figures/{f}`" for f in s.figures)]
            L.append("")
        return "\n".join(L)

    def html(self, slides: list[Slide]) -> str:
        """
        16:9 の仮スライドの HTML を作る。白い背景、強調は数字だけ赤。図は reports/figures の PNG をそのまま貼る。

        入力：slides — slides() のリスト
        出力：HTML の文字列（1枚が1ページ）
        """
        def emph(text: str) -> str:
            # 単位の付いた数字（%・倍・か国・週）だけを赤にする
            return re.sub(r"([+\-±]?\d[\d.,]*(?:%|倍|か国|週))", r'<span class="num">\1</span>',
                          html_lib.escape(text))

        pages = []
        for i, s in enumerate(slides, 1):
            figs = "".join(f'<img src="{os.path.relpath(self.figure_dir / f, self.out_dir)}">' for f in s.figures)
            body = "".join(f"<li>{emph(p)}</li>" for p in s.points)
            cls = "slide cover" if s.key == "title" else "slide"
            pages.append(
                f'<section class="{cls}"><h1>{"（付録）" if s.appendix else ""}{html_lib.escape(s.title)}</h1>'
                f'<p class="lead">{html_lib.escape(s.lead)}</p><div class="body n{len(s.figures)}"><ul>{body}</ul>'
                f'<div class="figs n{len(s.figures)}">{figs}</div></div><footer>{i}</footer></section>')
        css = """
@page { size: 13.333in 7.5in; margin: 0; }
body { margin: 0; font-family: Arial, "Hiragino Sans", sans-serif; color: #1A1A1A; }
.slide { width: 13.333in; height: 7.5in; box-sizing: border-box; padding: 0.5in 0.6in; position: relative;
         page-break-after: always; overflow: hidden; }
h1 { font-size: 28pt; margin: 0 0 0.12in; font-weight: bold; }
.lead { font-size: 13pt; color: #595959; margin: 0 0 0.25in; }
.body { display: flex; gap: 0.35in; align-items: flex-start; }
ul { flex: 0 0 38%; font-size: 15pt; line-height: 1.6; padding-left: 1.1em; margin: 0; }
.figs { flex: 1; display: flex; gap: 0.15in; }
.figs img { max-width: 100%; max-height: 5.4in; object-fit: contain; }
.body.n2 { flex-direction: column; gap: 0.2in; }
.body.n2 ul { flex: none; }
.figs.n2 img { max-width: 49%; max-height: 3.9in; }
.figs.n0 { display: none; }
.num { color: #C8102E; font-weight: bold; }
.cover h1 { font-size: 40pt; margin-top: 2.2in; }
footer { position: absolute; right: 0.6in; bottom: 0.3in; font-size: 10pt; color: #8C8C8C; }
"""
        return f'<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><style>{css}</style></head>' \
               f'<body>{"".join(pages)}</body></html>'

    def run(self) -> dict[str, Path]:
        """
        表を読み、outline.md・draft.html を書き、Chrome があれば draft.pdf も書く。

        入力：なし
        出力：書き出したファイルの場所の辞書（"outline", "html", あれば "pdf"）
        """
        slides = self.slides(self.load())
        self.out_dir.mkdir(parents=True, exist_ok=True)
        out = {"outline": self.out_dir / "outline.md", "html": self.out_dir / "draft.html"}
        out["outline"].write_text(self.outline(slides), encoding="utf-8")
        out["html"].write_text(self.html(slides), encoding="utf-8")
        chrome = Path(self.cfg["chrome"])
        if chrome.exists():
            out["pdf"] = self.out_dir / "draft.pdf"
            subprocess.run([str(chrome), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            f"--print-to-pdf={out['pdf']}", out["html"].as_uri()], check=True, capture_output=True)
        return out


if __name__ == "__main__":
    for path in DraftDeck().run().values():
        print(f"written: {path}")  # コマンドとして実行したときの表示だけ
