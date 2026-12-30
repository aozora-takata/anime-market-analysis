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
QUESTIONS = {"q1": "Q1 どの国で、日本のアニメはよく見られているのか",
             "q2": "Q2 国によって、作品の入口（アニメ・マンガ・ゲーム・グッズ）は違うのか",
             "q3": "Q3 劇場公開と配信は、関心をどれだけ・いつまで動かすか"}


@dataclass
class Slide:
    """
    仮スライドの1枚。

    入力：key — 名前、title — 主張（結論の1文）、points — 主張を支える数字の文、figures — 図のファイル名、
          lead — 題の下の短い説明、appendix — 付録か、label — 題の上の小さな見出し（Q1 など）
    出力：なし（データの入れ物）
    """

    key: str
    title: str
    points: list[str] = field(default_factory=list)
    figures: list[str] = field(default_factory=list)
    lead: str = ""
    appendix: bool = False
    label: str = ""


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
                      figures=["v2_q1_share.png"], label="Q1")

        r1 = top2[0]
        s = ry[ry["region"] == r1].set_index("year")["share"]
        y0, last = s.index.min(), s.index.max()
        weeks_last = int(ry.loc[ry["year"] == last, "weeks"].max())
        weeks_first = int(ry.loc[ry["year"] == y0, "weeks"].max())
        trend = Slide("q1_trend", f"{r1}では、日本のアニメの割合が{s[last_full] / s[y0]:.0f}倍に増えた",
                      lead="地域ごとの、日本のアニメの割合の年ごとの動き", appendix=True,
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
                      figures=["v2_q2_map.png"], label="Q2")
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
        theater = Slide("q3_theater", f"劇場公開で検索が上がるのは、公開から{windows[w_first][1]}週間ほど", label="Q3",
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
        stream = Slide("q3_stream", title, appendix=True, lead="国ごとの Netflix の TV の Top10 に、作品が続けて入っていた週",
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
        a = t["q3_cox"].set_index("region").loc["全体"]
        points.insert(0, f"アニメ全体では、アニメでない作品の {a['hr']:.2f}倍 抜けやすい（{a['hr_lo']:.2f}〜{a['hr_hi']:.2f}）")
        release = Slide("q3_release", title, label="Q3 補足",
                        lead="配信：Netflix の TV の Top10 に続けて入っていた週を、アニメのシーズンの配信の出し方（毎週・一挙）で分けた",
                        points=points, figures=["v2_q3_release_survival.png", "v2_q3_release_cox.png"])

        windows = self.q3_cfg["windows"]
        weeks = windows[list(windows)[0]][1]
        ideas = [f"劇場公開でも、検索が上がるのは公開から{weeks}週間ほど。話題は一度の山では長く続かない",
                 "毎週配信は、次の話が出るたびに話題の山を作り直せる。長く残る理由はここにあると考える（仮説）",
                 "自分なら、1話ごとに続きが気になる終わり方の構成と、毎週配信を組み合わせて、山を何度も作る形を考える"]
        if slow:
            ideas.append(f"ただし{'・'.join(slow)}では毎週配信でも早く抜ける。出し方だけでなく、入口（Q2）に合わせた広げ方も要る")
        ideas.append("限界：出し方は作品ごとに決められていて無作為ではない。出し方を変えたときの効果までは確かめていない")
        thought = Slide("q3_thought", "長く残る作品にするなら、話題の山を毎週作り直す形を考える", label="考察",
                        lead="Q3 の結果から、自分ならこう考える", points=ideas)
        return [release, thought]

    def slides(self, t: dict[str, pd.DataFrame]) -> list[Slide]:
        """
        表紙・結論・データ・手法・Q1・Q2・Q3・Q3 補足・考察・まとめ・参考文献・付録の順に、すべての仮スライドを作る。

        入力：t — load() の辞書
        出力：Slide のリスト（本編のあとに付録）
        """
        q1, q2, q3 = self.q1(t), self.q2(t), self.q3(t)
        release, thought = self.q3_release(t)
        where, trend, gdp = q1
        entry, check = q2
        theater, stream = q3
        bins = t["q3_bins"]
        n_events = int(bins.loc[bins["film"] == "all", "n_events"].iloc[0])
        years = t["region_year"]["year"]
        main = self.q2_cfg["set_labels"][self.q2_cfg["main_set"]]
        cl = t["q2_clusters"].sort_values("n_countries", ascending=False)
        top2 = where.title.removeprefix("日本のアニメは、").removesuffix("でよく見られている")
        reg = t["regression"].iloc[0]

        title = Slide("title", self.cfg["title"], lead=self.cfg["subtitle"], points=[self.cfg["author"]])
        conclusion = Slide("conclusion", "結論", points=[
            f"{QUESTIONS['q1']} → {top2}",
            f"{QUESTIONS['q2']} → 異なる。主に{'と'.join(cl['type'])}の{len(cl)}つに分かれる",
            f"{QUESTIONS['q3']} → {theater.title}"])
        data = Slide("data", "使用データセット", points=[
            f"Netflix の国別・週間 Top10（TV）：{len(t['share'])}か国、{years.min()}〜{years.max()}年（Q1・Q3 補足）",
            f"Google トレンド：{main} の入口4つ（アニメ・マンガ・ゲーム・グッズ）の検索、"
            f"{len(t['q2_table'])}か国（Q2）。劇場版の作品名の週ごとの検索（Q3）",
            f"Box Office Mojo：劇場版{len(self.q3_cfg['films'])}作品の国ごとの公開日、{n_events}か国の公開（Q3）",
            f"世界銀行 WDI：1人当たりGDP などの国の特徴、{int(reg['n_countries'])}か国（Q1 の付録）",
            "MyAnimeList の作品一覧：Netflix の作品名を照合し、アニメかどうかを判定するためだけに使う"])
        methods = Slide("methods", "分析手法と、選んだ理由", points=[
            f"Q1 割合と区間：ブロック・ブートストラップ。週ごとの値は前後の週と似ているので、"
            f"{self.config.section('q1_anime_share')['block_weeks']}週ずつまとめて引き直す",
            "Q2 コレスポンデンス分析とウォード法：国 × 入口の表を1枚の地図にし、似た国を型にまとめられる",
            "Q3 差の差：公開日が国ごとにずれるので、まだ公開していない国と比べて、季節や話題の動きを除ける",
            "Q3 補足 カプラン・マイヤー法と Cox モデル：データの最後まで残っている作品も使え、"
            "国ごとの入れ替わりの速さの違いを層で除ける"])
        main_slides = [where, entry, theater, release]
        summary = Slide("summary", "まとめ", points=[s.title for s in main_slides] + [thought.title])
        references = Slide("references", "参考文献", points=list(self.cfg["references"]))
        appendix = [trend, gdp, check, stream]
        return [title, conclusion, data, methods, *main_slides, thought, summary, references, *appendix]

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
            tag = f"{s.label}｜" if s.label else ""
            L.append(f"## {i}. {'（付録）' if s.appendix else ''}{tag}{s.title}")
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
            return re.sub(r"([+\-±]?\d[\d.,]*(?:%|倍|か国|週間|週))", r'<span class="num">\1</span>',
                          html_lib.escape(text))

        pages = []
        for i, s in enumerate(slides, 1):
            figs = "".join(f'<img src="{os.path.relpath(self.figure_dir / f, self.out_dir)}">' for f in s.figures)
            body = "".join(f"<li>{emph(p)}</li>" for p in s.points)
            cls = "slide cover" if s.key == "title" else f"slide {s.key}"
            pages.append(
                f'<section class="{cls}"><p class="tag">{html_lib.escape(s.label)}</p><h1>{"（付録）" if s.appendix else ""}{html_lib.escape(s.title)}</h1>'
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
.body.n0 ul { flex: 1; }
.body.n2 ul { font-size: 13pt; line-height: 1.45; }
.figs.n2 img { max-height: 3.5in; }
.references ul { font-size: 10.5pt; line-height: 1.45; columns: 2; column-gap: 0.4in; }
.num { color: #C8102E; font-weight: bold; }
.cover h1 { font-size: 32pt; margin-top: 2.2in; }
.cover ul { list-style: none; padding: 0; margin-top: 0.4in; }
.tag { font-size: 12pt; color: #C8102E; font-weight: bold; margin: 0; min-height: 1em; }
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
