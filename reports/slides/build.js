// SpeakerDeck 用スライド（16:9）。白背景・枠なし・アクセントは赤1色。
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const D = require("./deck_data.json");

const HEX = { light: "D0D0D0", ink: "1A1A1A", sub: "595959", mute: "8C8C8C", line: "D9D9D9", red: "C8102E", pale: "EBA9B3", gray: "BFBFBF", dark: "404040" };
const THEME = {
  name: "Anime IP Analysis",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: HEX.ink, lt1: "FFFFFF", dk2: HEX.sub, lt2: "F2F2F2",
    accent1: HEX.red, accent2: HEX.mute, accent3: HEX.gray, accent4: HEX.dark, accent5: HEX.pale, accent6: HEX.sub,
    hlink: HEX.red, folHlink: HEX.sub,
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "日本のアニメIPは、どの国で、何から広がるか";
const C = pres.SchemeColor;
const W = 13.333, M = 0.6;

// ---- レイアウト ----
pres.defineSlideMaster({
  title: "COVER",
  background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 2.2, w: 11.5, h: 1.6, fontSize: 40, bold: true, color: C.text1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: M, y: 4.0, w: 11.5, h: 0.6, fontSize: 20, color: C.text2, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: "FFFFFF" },
  slideNumber: { x: W - M - 0.6, y: 6.95, w: 0.6, h: 0.3, fontSize: 10, color: HEX.mute, align: "right" },
  objects: [
    { placeholder: { options: { name: "kicker", type: "body", x: M, y: 0.4, w: 9, h: 0.35, fontSize: 14, bold: true, color: C.accent1, margin: 0, valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.8, w: W - 2 * M, h: 0.9, fontSize: 30, bold: true, color: C.text1, margin: 0, valign: "top", align: "left" }, text: "" } },
  ],
});

// ---- 部品 ----
const chartFont = { fontFace: "+mn-lt" };
function base(kicker, title, section) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(kicker, { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  return s;
}
function source(s, text) {
  s.addText(text, { x: M, y: 6.8, w: 11.4, h: 0.45, fontSize: 10, color: C.accent2, margin: 0, valign: "top", isTextBox: true, objectName: "source" });
}
function circleNum(s, n, x, y, d = 0.55, name = "num") {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: C.accent1 }, line: { type: "none" }, objectName: name + "_circle" });
  s.addText(String(n), { x, y, w: d, h: d, fontSize: d > 0.5 ? 20 : 16, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: name + "_text" });
}
const axisCommon = () => ({
  ...{ catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt", catAxisTitleFontFace: "+mn-lt", valAxisTitleFontFace: "+mn-lt" },
  catAxisLabelColor: HEX.sub, valAxisLabelColor: HEX.sub, catAxisLabelFontSize: 13, valAxisLabelFontSize: 12,
  valGridLine: { color: "E6E6E6", size: 0.75 }, catGridLine: { style: "none" },
  catAxisLineShow: true, valAxisLineShow: false, catAxisLineColor: HEX.gray,
  dataLabelColor: HEX.ink, dataLabelFontSize: 12,
});

// 小さなグラフ用の共通設定（軸を最小限に）
const mini = () => ({
  ...axisCommon(), valAxisHidden: true, valGridLine: { style: "none" }, showLegend: false, catAxisLabelFontSize: 12,
  showValue: true, dataLabelFontSize: 12,
});

// =========================================================
// 1. 表紙
pres.addSection({ title: "表紙" });
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: "表紙" });
  s.addText("日本のアニメIPは、\nどの国で、何から広がるか", { placeholder: "title" });
  s.addText("45か国のGoogle検索 × 公開日・配信日の自然実験", { placeholder: "body" });
  s.addText("github.com/aozora-takata/anime-market-analysis", {
    x: M, y: 6.15, w: 11.5, h: 0.4, fontSize: 14, color: C.text2, margin: 0, isTextBox: true, objectName: "cover_url",
    hyperlink: { url: "https://github.com/aozora-takata/anime-market-analysis" } });
  s.addText("事例：ONE PIECE／ドラゴンボール／SLAM DUNK（東映アニメーション作品）　｜　2026年12月", {
    x: M, y: 6.6, w: 11.5, h: 0.4, fontSize: 14, color: C.accent2, margin: 0, isTextBox: true, objectName: "cover_meta" });
  s.addNotes("日本のアニメIPを海外に広げるとき、国ごとに最初の接点は違うのか。Google検索のデータを、統計の手法で確かめた分析です。事例は東映アニメーションの3作品です。");
}

// 2. 問い（検索の内訳の100%積み上げ）
pres.addSection({ title: "問いと結論" });
{
  const s = base("問い", "同じ作品でも、国によって検索の中身がまるで違う", "問いと結論");
  const cs = [["FR", "フランス"], ["HK", "香港"], ["SA", "サウジアラビア"], ["VN", "ベトナム"]];
  const parts = [["anime", "アニメ", HEX.dark], ["manga", "マンガ", HEX.mute], ["game", "ゲーム", HEX.light], ["goods", "グッズ・カード", HEX.red]];
  s.addChart(pres.charts.BAR, parts.map(([k, n]) => ({ name: n, labels: cs.map(c => c[1]), values: cs.map(c => D.shares[c[0]][k]) })), {
    x: M, y: 1.9, w: 7.9, h: 4.7, barDir: "bar", barGrouping: "percentStacked", catAxisOrientation: "maxMin", barGapWidthPct: 45,
    chartColors: parts.map(p => p[2]), showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "0\"%\";;;",
    showLegend: true, legendPos: "b", legendFontSize: 12, legendFontFace: "+mn-lt", legendColor: HEX.sub,
    showTitle: true, title: "ONE PIECE の検索の内訳（2026年）", titleFontSize: 13, titleColor: HEX.sub, valAxisLabelFormatCode: "0%",
    ...axisCommon(), dataLabelColor: "FFFFFF", objectName: "chart_shares",
  });
  const qs = [["国ごとに入口は違うか", "アニメ・マンガ・ゲーム・グッズ"], ["何が関心を動かすか", "劇場公開と、配信の開始"]];
  qs.forEach((q, i) => {
    const y = 2.3 + i * 1.7;
    circleNum(s, i + 1, 9.0, y, 0.6, "q" + (i + 1));
    s.addText(q[0], { x: 9.8, y: y - 0.05, w: 3.3, h: 0.7, fontSize: 20, bold: true, color: C.text1, margin: 0, valign: "top", isTextBox: true, objectName: `q${i + 1}_head` });
    s.addText(q[1], { x: 9.8, y: y + 0.65, w: 3.0, h: 0.5, fontSize: 14, color: C.text2, margin: 0, valign: "top", isTextBox: true, objectName: `q${i + 1}_body` });
  });
  source(s, "Googleトレンド（直近12か月、15回取得の中央値）。検索語をアニメ・マンガ・ゲーム・グッズに分けて比較。データ期間 2021年12月〜2026年12月、45か国");
  s.addNotes("ONE PIECEの検索の中身を国ごとに分けると、香港はグッズ・カードが6割、サウジアラビアはマンガが6割、ベトナムはアニメが5割でグッズはわずか4%です。同じ作品でも、国によって入口が違いそうです。そこで2つの問いを立てました。国ごとに入口は違うのか。そして、劇場公開や配信は関心をどれだけ、どのくらいの期間動かすのか。");
}

// 3. 結論（数字＋小さなグラフ）
{
  const s = base("結論", "入口も、関心の動き方も、国によって違う", "問いと結論");
  const rows = [
    ["3.6倍", "入口は国で違う", "ナイジェリアはゲームが仏・香港の3.6倍。\nベトナムはグッズが約1割"],
    ["1か月", "劇場公開の山は短い", "公開週に+130%。\n1か月でほぼ元に戻る"],
    ["3.3倍", "配信の反応も国で違う", "アフリカは欧州並みの3.3倍。\nベトナム・サウジは1.4倍"],
  ];
  rows.forEach((r, i) => {
    const y = 1.85 + i * 1.65;
    s.addText(r[0], { x: M, y, w: 2.4, h: 1.2, fontSize: 48, bold: true, color: C.accent1, margin: 0, valign: "middle", isTextBox: true, objectName: `concl${i + 1}_num` });
    s.addText(r[1], { x: 3.1, y: y + 0.08, w: 4.8, h: 0.45, fontSize: 20, bold: true, color: C.text1, margin: 0, valign: "top", isTextBox: true, objectName: `concl${i + 1}_head` });
    s.addText(r[2], { x: 3.1, y: y + 0.55, w: 4.8, h: 0.75, fontSize: 15, color: C.text2, margin: 0, valign: "top", isTextBox: true, objectName: `concl${i + 1}_body` });
  });
  const cx = 8.2, cw = 4.5, ch = 1.45;
  s.addChart(pres.charts.BAR, [{ name: "比重", labels: ["仏・香港", "ナイジェリア ゲーム", "ベトナム グッズ"], values: [1, D.entry[0][1], D.vn_goods[0]] }], {
    x: cx, y: 1.8, w: cw, h: ch, barDir: "bar", catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 5.2, barGapWidthPct: 35,
    chartColors: [HEX.gray, HEX.red, HEX.dark], dataLabelPosition: "outEnd", dataLabelFormatCode: "[<0.5]0.00\"倍\";0.0\"倍\"", ...mini(), objectName: "mini_entry",
  });
  const r = D.curve_real, k = r.e.map((e, i) => [e, i]).filter(([e]) => e >= -4);
  s.addChart(pres.charts.LINE, [{ name: "劇場", labels: k.map(([e]) => (e === 0 ? "公開" : e === 26 ? "26週" : "")), values: k.map(([, i]) => r.pct[i]) }], {
    x: cx, y: 3.45, w: cw, h: ch, chartColors: [HEX.red], lineSize: 2.5, lineDataSymbol: "none", valAxisMinVal: -30, valAxisMaxVal: 150,
    ...mini(), showValue: false, catAxisLabelFrequency: 1, objectName: "mini_theater",
  });
  const g = D.nf_group;
  s.addChart(pres.charts.BAR, [{ name: "配信", labels: Object.keys(g), values: Object.values(g) }], {
    x: cx, y: 5.1, w: cw, h: ch, barDir: "bar", catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 4.8, barGapWidthPct: 30,
    chartColors: [HEX.red, HEX.gray, HEX.dark, HEX.dark], dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0\"倍\"", ...mini(), catAxisLabelFontSize: 11, objectName: "mini_netflix",
  });
  s.addNotes("結論は3つです。入口は国で違います。劇場公開の山は約1か月と短い。そして、配信への反応も国で違います。以下、それぞれの根拠を示します。");
}

// 6. 入口
pres.addSection({ title: "1 入口の違い" });
{
  const s = base("① 国ごとに入口は違うか", "アフリカはゲーム、中東はマンガから入る", "1 入口の違い");
  const e = D.entry;
  s.addChart(pres.charts.BAR, [{ name: "入口の比重", labels: e.map(r => r[0]), values: e.map(r => r[1]) }], {
    x: M, y: 1.9, w: 7.8, h: 4.8, barDir: "bar", catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 4, valAxisMajorUnit: 1,
    chartColors: [HEX.red], barGapWidthPct: 55, showValue: true, dataLabelPosition: "inBase", dataLabelColor: "FFFFFF", dataLabelFormatCode: "0.0\"倍\"",
    showLegend: false, showTitle: true, title: "検索に占める比重（仏・香港＝1、線は95%区間）", titleFontSize: 13, titleColor: HEX.sub,
    ...axisCommon(), dataLabelColor: "FFFFFF", objectName: "chart_entry",
  });
  s.addText("ベトナムのグッズ・カード", { x: 9.1, y: 2.3, w: 3.7, h: 0.4, fontSize: 16, color: C.text2, margin: 0, isTextBox: true, objectName: "vn_lead" });
  s.addText([{ text: "0.09", options: { fontSize: 66, bold: true, color: C.accent1 } }, { text: " 倍", options: { fontSize: 24, bold: true, color: C.accent1 } }],
    { x: 9.1, y: 2.75, w: 3.7, h: 1.2, margin: 0, valign: "middle", isTextBox: true, objectName: "vn_num" });
  s.addText(`仏・香港の約1割\n95%区間 ${D.vn_goods[1].toFixed(2)}〜${D.vn_goods[2].toFixed(2)}`, { x: 9.1, y: 3.95, w: 3.8, h: 0.65, fontSize: 14, color: C.text2, margin: 0, isTextBox: true, objectName: "vn_ci" });
  s.addText("アニメの比重は1.8倍。\n見てはいるが、モノは買っていない", { x: 9.1, y: 4.9, w: 3.8, h: 0.9, fontSize: 16, bold: true, color: C.text1, margin: 0, valign: "top", isTextBox: true, objectName: "vn_msg" });
  source(s, "ゲーム＝ドラゴンボール、マンガ・グッズ＝ONE PIECE。各国の検索に占めるアニメ・マンガ・ゲーム・グッズの割合を、仏・香港の平均で割った値（15回 × 丸め200回）");
  s.addNotes("作品の検索を、アニメ・マンガ・ゲーム・グッズに分けて、既存の拠点であるフランス・香港と比べました。ナイジェリア・南アフリカ・ケニアでは、ドラゴンボールのゲームの比重が3倍前後。サウジアラビア・エジプトでは、ONE PIECEのマンガの比重が2倍以上です。一方ベトナムは、アニメの比重が1.8倍と高いのに、グッズ・カードは約1割。見てはいるが、モノにはつながっていません。どの数字も95%区間が狭く、揺れで逆転することはありません。");
}

// 7. 劇場公開
pres.addSection({ title: "2 何が関心を動かすか" });
{
  const s = base("② 何が関心を動かすか", "劇場公開の山は、約1か月で消える", "2 何が関心を動かすか");
  const r = D.curve_real, p = D.curve_placebo;
  const labels = r.e.map(String);
  s.addChart(pres.charts.LINE, [
    { name: "実際の公開日", labels, values: r.pct },
    { name: "95%区間（上）", labels, values: r.hi },
    { name: "95%区間（下）", labels, values: r.lo },
    { name: "偽の公開日（40週前）", labels, values: p.pct },
  ], {
    x: M, y: 1.9, w: 8.6, h: 4.4, chartColors: [HEX.red, HEX.pale, HEX.pale, HEX.mute], lineSize: 2.5, lineDataSymbol: "none",
    valAxisMinVal: -50, valAxisMaxVal: 250, valAxisMajorUnit: 50, valAxisLabelFormatCode: "0\"%\"",
    catAxisLabelFrequency: 4, showLegend: false,
    showCatAxisTitle: true, catAxisTitle: "公開からの週（0＝公開週）", catAxisTitleFontSize: 12, catAxisTitleColor: HEX.sub,
    showValAxisTitle: true, valAxisTitle: "検索の増え方（未公開の国と比べて）", valAxisTitleFontSize: 12, valAxisTitleColor: HEX.sub,
    ...axisCommon(), objectName: "chart_theatrical_curve",
  });
  [["━ 実際の公開日", HEX.red], ["━ 95%区間", HEX.pale], ["━ 偽の公開日（40週前）", HEX.mute]].forEach(([t, c], i) =>
    s.addText(t, { x: M + 0.9 + i * 2.4, y: 6.35, w: 2.4, h: 0.35, fontSize: 12, color: c, bold: true, margin: 0, isTextBox: true, objectName: "legend" + i }));
  s.addText("公開週", { x: 9.7, y: 2.2, w: 3.0, h: 0.4, fontSize: 16, color: C.text2, margin: 0, isTextBox: true, objectName: "th_lead1" });
  s.addText("+130%", { x: 9.7, y: 2.6, w: 3.0, h: 0.9, fontSize: 48, bold: true, color: C.accent1, margin: 0, isTextBox: true, objectName: "th_num1" });
  s.addText("13〜26週後", { x: 9.7, y: 3.8, w: 3.0, h: 0.4, fontSize: 16, color: C.text2, margin: 0, isTextBox: true, objectName: "th_lead2" });
  s.addText("−4%", { x: 9.7, y: 4.2, w: 3.0, h: 0.9, fontSize: 48, bold: true, color: C.text1, margin: 0, isTextBox: true, objectName: "th_num2" });
  s.addText("ほぼ元どおり（区間 −13〜+5%）", { x: 9.7, y: 5.1, w: 3.2, h: 0.4, fontSize: 14, color: C.text2, margin: 0, isTextBox: true, objectName: "th_ci" });
  source(s, "劇場版3作品・53の国と作品（日本・韓国・中国は除く）。国ごとの公開日のずれを使った差の差。対照＝同じ時期に未公開の国");
  s.addNotes("劇場版は国ごとに公開日がずれます。これを自然実験として使い、公開した国と、まだ公開していない国の検索の差が、公開の前後でどう変わるかを見ました。公開週には検索が約2.3倍、プラス130%になりますが、1か月でほぼ消え、13〜26週後はマイナス4%、区間は0をまたぎます。灰色は、公開日を40週前にずらした偽の日で同じ計算をしたもので、ほぼ0です。つまり、この山は公開によるものです。作品別では、ドラゴンボールとONE PIECEが公開後4週で約25%、SLAM DUNKは約4倍でした。");
}

// 8. Netflix
{
  const s = base("② 何が関心を動かすか", "配信で大きく動く国と、ほとんど動かない国がある", "2 何が関心を動かすか");
  const names = { GB: "英国", DE: "ドイツ", TH: "タイ", NG: "ナイジェリア", ZA: "南アフリカ", KE: "ケニア", FR: "フランス", US: "米国", BR: "ブラジル", IN: "インド", EG: "エジプト", KR: "韓国", JP: "日本", SA: "サウジアラビア", VN: "ベトナム" };
  const ks = Object.keys(D.nf);
  const col = k => (["NG", "ZA", "KE"].includes(k) ? HEX.red : ["VN", "SA", "JP"].includes(k) ? HEX.dark : HEX.gray);
  s.addChart(pres.charts.BAR, [{ name: "公開後4週の検索の伸び", labels: ks.map(k => names[k]), values: ks.map(k => D.nf[k]) }], {
    x: M, y: 1.8, w: 7.6, h: 5.0, barDir: "bar", catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 4.5, valAxisMajorUnit: 1,
    chartColors: ks.map(col), barGapWidthPct: 40, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0\"倍\"",
    showLegend: false, showTitle: true, title: "公開後4週の検索 ÷ 公開前12週", titleFontSize: 13, titleColor: HEX.sub,
    ...axisCommon(), catAxisLabelFontSize: 12, objectName: "chart_netflix",
  });
  s.addText("アフリカ3か国", { x: 8.9, y: 2.2, w: 3.9, h: 0.4, fontSize: 16, color: C.text2, margin: 0, isTextBox: true, objectName: "nf_lead1" });
  s.addText("3.3倍", { x: 8.9, y: 2.6, w: 3.9, h: 0.9, fontSize: 48, bold: true, color: C.accent1, margin: 0, isTextBox: true, objectName: "nf_num1" });
  s.addText("欧州と同じくらい動く", { x: 8.9, y: 3.5, w: 3.9, h: 0.4, fontSize: 15, color: C.text2, margin: 0, isTextBox: true, objectName: "nf_sub1" });
  s.addText("ベトナム・サウジアラビア", { x: 8.9, y: 4.2, w: 3.9, h: 0.4, fontSize: 16, color: C.text2, margin: 0, isTextBox: true, objectName: "nf_lead2" });
  s.addText("1.4倍", { x: 8.9, y: 4.6, w: 3.9, h: 0.9, fontSize: 48, bold: true, color: C.accent4, margin: 0, isTextBox: true, objectName: "nf_num2" });
  s.addText("偶然の揺れでは説明できない差", { x: 8.9, y: 5.5, w: 3.9, h: 0.4, fontSize: 15, color: C.text2, margin: 0, isTextBox: true, objectName: "nf_sub2" });
  source(s, "Netflix実写版ONE PIECE（2023年8月31日、全世界同時）。偽の日24通りで測った揺れに対し、ベトナム・サウジは z≈−7");
  s.addNotes("Netflixの実写版ONE PIECEは、2023年8月31日に全世界同時に配信されました。同じ日に全世界で始まったので、国ごとの反応の違いが比べやすい事例です。ナイジェリア・南アフリカ・ケニアの検索は、公開後4週で平均3.3倍。欧州と同じくらい大きく動きました。一方、ベトナム・サウジアラビアは1.4倍、日本は1.4倍にとどまりました。偽の日を24通り使って、国の差がどれくらい偶然で揺れるかを測ると、ベトナム・サウジアラビアの小ささは揺れの約7倍で、偶然では説明できません。ただし、どの国も26週後にはほぼ元に戻りました。");
}

// 示唆（各列に根拠のグラフ）
pres.addSection({ title: "示唆と限界" });
{
  const s = base("示唆", "国ごとに、最初の接点を変える", "示唆と限界");
  const heads = [["アフリカ", "配信 × モバイルゲーム"], ["ベトナム", "現地配信と身近な商品"], ["劇場公開のあと", "1か月以内に次の接点"]];
  heads.forEach((h, i) => {
    const x = M + i * 4.1;
    s.addText(h[0], { x, y: 1.9, w: 3.8, h: 0.45, fontSize: 18, bold: true, color: C.accent1, margin: 0, isTextBox: true, objectName: `imp${i + 1}_where` });
    s.addText(h[1], { x, y: 2.35, w: 3.8, h: 0.55, fontSize: 22, bold: true, color: C.text1, margin: 0, isTextBox: true, objectName: `imp${i + 1}_what` });
  });
  const y = 3.1, w = 3.8, h = 3.3;
  s.addChart(pres.charts.BAR, [{ name: "ゲームの比重", labels: ["仏・香港", "ナイジェリア", "南アフリカ", "ケニア"], values: [1, D.entry[0][1], D.entry[1][1], D.entry[2][1]] }], {
    x: M, y, w, h, barDir: "col", valAxisMinVal: 0, valAxisMaxVal: 4.5, barGapWidthPct: 45, chartColors: [HEX.gray, HEX.red, HEX.red, HEX.red],
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0\"倍\"", showTitle: true, title: "ドラゴンボールのゲームの比重", titleFontSize: 12, titleColor: HEX.sub,
    ...mini(), catAxisLabelFontSize: 11, objectName: "imp_chart_africa",
  });
  s.addChart(pres.charts.BAR, [
    { name: "仏・香港", labels: ["アニメ", "グッズ・カード"], values: [1, 1] },
    { name: "ベトナム", labels: ["アニメ", "グッズ・カード"], values: [D.vn_anime, D.vn_goods[0]] },
  ], {
    x: M + 4.1, y, w, h, barDir: "col", valAxisMinVal: 0, valAxisMaxVal: 2.2, barGapWidthPct: 60, chartColors: [HEX.gray, HEX.red],
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0#\"倍\"", showTitle: true, title: "ONE PIECE の比重（仏・香港＝1）", titleFontSize: 12, titleColor: HEX.sub,
    ...mini(), showLegend: true, legendPos: "b", legendFontSize: 11, legendFontFace: "+mn-lt", legendColor: HEX.sub, objectName: "imp_chart_vietnam",
  });
  const P = D.periods;
  s.addChart(pres.charts.BAR, [{ name: "劇場公開の効果", labels: ["公開〜3週", "4〜12週", "13〜26週"], values: [P["real|w0_3"][0], P["real|w4_12"][0], P["real|w13_26"][0]] }], {
    x: M + 8.2, y, w, h, barDir: "col", valAxisMinVal: -20, valAxisMaxVal: 120, barGapWidthPct: 45, chartColors: [HEX.red, HEX.gray, HEX.gray],
    dataLabelPosition: "outEnd", dataLabelFormatCode: "+0\"%\";−0\"%\"", showTitle: true, title: "劇場公開による検索の伸び（3作品）", titleFontSize: 12, titleColor: HEX.sub,
    ...mini(), objectName: "imp_chart_theater",
  });
  s.addText("いずれも検索から立てた仮説。売上・視聴のデータで確かめる前提", { x: M, y: 6.5, w: 11.5, h: 0.35, fontSize: 13, color: C.accent2, margin: 0, isTextBox: true, objectName: "imp_note" });
  s.addNotes("ここからは仮説です。アフリカは、ゲームの比重が仏・香港の3倍前後で、配信でも大きく動く国なので、配信とモバイルゲームを入口にするのが合いそうです。ベトナムは、アニメの比重は1.8倍なのに、グッズ・カードは約1割。見てはいるがモノにはつながっていません。現地の配信や、お菓子・飲料・文具のような手に取りやすい商品で接点を増やすのが合いそうです。劇場公開は、伸びが公開から4週に集中し、その後はほぼ元に戻るので、その間に配信やゲーム内イベントなど次の接点を用意することが大事だと考えます。");
}

// 分析の型（左に手順、右にプラセボ検定のグラフ）
{
  const s = base("この分析の型", "偶然ではないことを、偽の日で確かめる", "示唆と限界");
  const steps = [
    ["幅を測る", "取り直しと丸めで95%区間をつける"],
    ["比べる", "割合は組成データとして国どうしを比べる"],
    ["効果を測る", "公開日のずれで差の差。偽の日でも計算"],
  ];
  steps.forEach((st, i) => {
    const y = 2.0 + i * 1.45;
    circleNum(s, i + 1, M, y, 0.6, "step" + (i + 1));
    s.addText(st[0], { x: M + 0.85, y: y - 0.02, w: 4.2, h: 0.5, fontSize: 20, bold: true, color: C.text1, margin: 0, isTextBox: true, objectName: `step${i + 1}_head` });
    s.addText(st[1], { x: M + 0.85, y: y + 0.5, w: 4.2, h: 0.5, fontSize: 14, color: C.text2, margin: 0, valign: "top", isTextBox: true, objectName: `step${i + 1}_body` });
  });
  const P = D.periods;
  s.addChart(pres.charts.BAR, [{ name: "プラセボ検定", labels: [`実際の公開日　+${Math.round(P["real|w0_3"][0])}%`, `偽の公開日（40週前）　${Math.round(P["placebo|w0_3"][0]) === 0 ? "±0" : Math.round(P["placebo|w0_3"][0])}%`], values: [P["real|w0_3"][0], P["placebo|w0_3"][0]] }], {
    x: 6.3, y: 1.9, w: 6.4, h: 4.2, barDir: "col", valAxisMinVal: -20, valAxisMaxVal: 120, valAxisMajorUnit: 20, valAxisLabelFormatCode: "0\"%\"",
    barGapWidthPct: 80, chartColors: [HEX.red, HEX.gray], showValue: false,
    showLegend: false, showTitle: true, title: "公開〜3週の検索の伸び（線は95%区間、53の国と作品）", titleFontSize: 13, titleColor: HEX.sub,
    ...axisCommon(), dataLabelColor: "FFFFFF", objectName: "chart_placebo",
  });
  s.addText("同じ型で、広告出稿・配信開始・ゲーム内イベントの効果も、国ごとに測れる", { x: M, y: 6.3, w: 12, h: 0.45, fontSize: 17, bold: true, color: C.text1, margin: 0, isTextBox: true, objectName: "type_apply" });
  s.addNotes("分析は3つの手順でできています。数字の幅を測る。割合を組成データとして比べる。公開日のずれを自然実験として使って効果を測る。右のグラフが、偶然でないことの確認です。実際の公開日では、公開から3週の検索が約7割伸びますが、公開日を40週前にずらした偽の日で同じ計算をすると、ほぼ0です。この型は、広告出稿や配信開始、ゲーム内イベントの効果測定にもそのまま使えます。");
}

// 11. 限界
{
  const s = base("限界と次の一手", "検索は関心の目安。売上・視聴データで確かめたい", "示唆と限界");
  s.addText("まだ言えないこと", { x: M, y: 2.0, w: 5.6, h: 0.5, fontSize: 20, bold: true, color: C.text1, margin: 0, isTextBox: true, objectName: "lim_head" });
  s.addText([
    "検索は関心の目安で、売上そのものではない",
    "Googleが主でない国（韓国・中国）は外れる",
    "興収は Box Office Mojo に載る国だけ",
    "対照の国にも未記録の公開がありうる（効果は小さめに出る）",
  ].map((t, j, a) => ({ text: t, options: { bullet: true, breakLine: j < a.length - 1 } })),
    { x: M, y: 2.6, w: 5.8, h: 3.2, fontSize: 16, color: C.text2, margin: 0, paraSpaceAfter: 10, valign: "top", isTextBox: true, objectName: "lim_body" });
  s.addText("次に確かめたいこと", { x: 7.1, y: 2.0, w: 5.6, h: 0.5, fontSize: 20, bold: true, color: C.accent1, margin: 0, isTextBox: true, objectName: "next_head" });
  s.addText([
    "国別の配信ランキング（Netflix Top 10）で、配信の効果を確かめる",
    "ゲームのダウンロード・売上ランキングと突き合わせる",
    "ベトナムで、身近な商品とのコラボの前後を測る",
  ].map((t, j, a) => ({ text: t, options: { bullet: true, breakLine: j < a.length - 1 } })),
    { x: 7.1, y: 2.6, w: 5.6, h: 3.2, fontSize: 16, color: C.text2, margin: 0, paraSpaceAfter: 10, valign: "top", isTextBox: true, objectName: "next_body" });
  s.addNotes("限界です。検索は関心の目安で、売上そのものではありません。韓国や中国のようにGoogleが主でない国では使えません。興収はBox Office Mojoに載っている国だけで、対照の国にも記録されていない公開があれば、効果は小さめに出ます。次は、国別の配信ランキングやゲームのランキングと突き合わせて、検索で立てた仮説を確かめたいと考えています。");
}


// 付録
pres.addSection({ title: "付録" });
{
  const s = base("付録", "データと手法", "付録");
  const hdr = (t) => ({ text: t, options: { bold: true, color: HEX.ink } });
  const sg = (v) => { const r = Math.round(v); return r === 0 ? "±0" : (r > 0 ? "+" : "−") + Math.abs(r); };
  const pctCI = ([m, lo, hi]) => `${sg(m)}%［${sg(lo)}, ${sg(hi)}］`;
  const rows = [
    [hdr("問い"), hdr("データ"), hdr("手法"), hdr("主な結果")],
    ["① 入口", "Googleトレンド比較値。検索語をアニメ・マンガ・ゲーム・グッズに分け、12か月の窓を1日ずつ15通り", "丸めの揺れ U(−0.5, 0.5) を200回足した経験分布で95%区間。中心化対数比（CLR）とAitchison距離。国の差は揺れの4.8〜29倍", "NGゲーム3.62［3.45, 3.77］、VNグッズ0.09［0.06, 0.11］"],
    ["② 劇場", "45か国の週次検索（2021-12〜2026-12）、Box Office Mojo の国別公開日", "国ごとの差の差（対照＝26週以内に未公開の国）。国でt分布。40週前の偽の日でプラセボ", `0〜3週 ${pctCI(D.periods["real|w0_3"])}、偽の日 ${pctCI(D.periods["placebo|w0_3"])}`],
    ["② 配信", "同上（ONE PIECE、2023-08-31 全世界同時）", "公開前12週比の伸び。偽の日24通りで国の差の揺れ（SD 0.098）", "VN・SA z≈−7"],
  ];
  s.addTable(rows, {
    x: M, y: 1.9, w: W - 2 * M, colW: [1.2, 3.4, 4.6, 2.933], fontSize: 13, color: HEX.sub, valign: "middle",
    border: { type: "solid", pt: 0.75, color: HEX.line }, margin: [0.06, 0.08, 0.06, 0.08], rowH: [0.45, 1.25, 1.0, 0.8], objectName: "table_methods",
  });
  source(s, "コードと再現手順：github.com/aozora-takata/anime-market-analysis（データの入手方法は data/README.md）");
  s.addNotes("手法の一覧です。詳しい方向けに、データ、手法、主な結果をまとめています。");
}
{
  const s = base("付録", "推定の詳細", "付録");
  const hdr = (t) => ({ text: t, options: { bold: true, color: HEX.ink } });
  s.addText("入口の比重（仏・香港＝1）", { x: M, y: 1.9, w: 5.4, h: 0.4, fontSize: 16, bold: true, color: C.text1, margin: 0, isTextBox: true, objectName: "app2_entry_head" });
  const f = (v) => v.toFixed(2);
  s.addTable([
    [hdr("国・入口"), hdr("中央値"), hdr("95%区間")],
    ...D.entry.map(r => [r[0].replace("　", "・"), f(r[1]), `${f(r[2])}〜${f(r[3])}`]),
    ["ベトナム・グッズ", f(D.vn_goods[0]), `${f(D.vn_goods[1])}〜${f(D.vn_goods[2])}`],
  ], { x: M, y: 2.4, w: 5.4, colW: [2.8, 1.0, 1.6], fontSize: 13, color: HEX.sub, valign: "middle", border: { type: "solid", pt: 0.75, color: HEX.line }, margin: [0.05, 0.08, 0.05, 0.08], rowH: 0.42, objectName: "table_entry" });
  s.addText("劇場公開の効果（国ごとの差の差）", { x: 6.4, y: 1.9, w: 6.3, h: 0.4, fontSize: 16, bold: true, color: C.text1, margin: 0, isTextBox: true, objectName: "app2_did_head" });
  s.addTable([
    [hdr("作品（国数）"), hdr("公開〜3週"), hdr("13〜26週")],
    ["ドラゴンボール（21）", "+24%［+16, +32］", "−5%［−9, −1］"],
    ["ONE PIECE（18）", "+25%［+15, +35］", "+5%［+1, +10］"],
    ["SLAM DUNK（14）", "+322%［+142, +635］", "−14%［−41, +24］"],
    ["3作品（53）", "+71%［+40, +110］", "−4%［−13, +5］"],
    ["偽の公開日（35）", "±0%［−12, +13］", "−12%［−25, +5］"],
  ], { x: 6.4, y: 2.4, w: 6.333, colW: [2.2, 2.2, 1.933], fontSize: 13, color: HEX.sub, valign: "middle", border: { type: "solid", pt: 0.75, color: HEX.line }, margin: [0.05, 0.06, 0.05, 0.06], rowH: 0.42, objectName: "table_did" });
  source(s, "ゲーム＝ドラゴンボール、マンガ・グッズ＝ONE PIECE。［ ］は95%区間。日本・韓国・中国は除く");
  s.addNotes("推定の詳細です。入口の比重は、どれも95%区間が狭く、揺れで順位が入れ替わることはありません。劇場公開の効果は、偽の公開日では0〜3週がほぼ0です。");
}

(async () => {
  await pres.writeFile({ fileName: "deck.pptx" });
  fs.writeFileSync("theme.json", JSON.stringify(THEME));
  console.log("written");
})();
