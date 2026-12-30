"""仮スライドが、結果の表の数字をそのまま使い、主張の順に並ぶか。"""
from anime_market.v2.draft_slides import DraftDeck


def _deck(v2_config, tmp_path):
    return DraftDeck(config=v2_config, figure_dir=tmp_path / "figures", out_dir=tmp_path / "slides")


def test_slides_follow_the_story(v2_config, v2_tables, tmp_path):
    slides = _deck(v2_config, tmp_path).slides(v2_tables)
    keys = [s.key for s in slides]
    assert keys[:9] == ["title", "conclusion", "data", "methods", "q1_where", "q2_entry", "q3_theater", "q3_release",
                        "q3_thought"]
    assert keys[9:11] == ["summary", "references"]
    assert all(s.appendix for s in slides[11:]) and not any(s.appendix for s in slides[:11])  # 残りは付録
    assert [s.label for s in slides[4:9]] == ["Q1", "Q2", "Q3", "Q3 補足", "考察"]


def test_conclusion_answers_each_question(v2_config, v2_tables, tmp_path):
    s = {x.key: x for x in _deck(v2_config, tmp_path).slides(v2_tables)}
    c = s["conclusion"].points
    assert c[0].startswith("Q1") and s["q1_where"].title == f"日本のアニメは、{c[0].split('→ ')[1]}でよく見られている"
    assert c[1].endswith("→ 異なる。主にマンガ・アニメ型とグッズ型の2つに分かれる")
    assert c[2].endswith("→ 劇場公開で検索が上がるのは、公開から3週間ほど")
    assert s["references"].points == ["文献1", "文献2"] and s["title"].points == ["[氏名]"]


def test_numbers_come_from_tables(v2_config, v2_tables, tmp_path):
    s = {x.key: x for x in _deck(v2_config, tmp_path).slides(v2_tables)}
    q1 = " ".join(s["q1_where"].points)
    assert "日本 31.5%" in q1 and "ベトナム 12.6%" in q1
    assert "2021年 6.5%" in " ".join(s["q1_trend"].points) and "2025年 26.6%" in " ".join(s["q1_trend"].points)
    assert "東アジア" in s["q1_trend"].title
    q2 = " ".join(s["q2_entry"].points)
    assert "マンガ・アニメ型" in s["q2_entry"].title and "グッズ型" in s["q2_entry"].title
    assert "ベトナム" in q2 and "グッズ 35%" in q2
    assert "+71%（+44〜+103%）" in " ".join(s["q3_theater"].points)
    q3 = " ".join(s["q3_stream"].points)
    r = " ".join(s["q3_release"].points)
    assert s["q3_release"].title == "一挙配信のアニメは早く抜け、毎週配信のアニメは長く残る"
    assert "アニメ全体では、アニメでない作品の 1.32倍 抜けやすい" in r
    assert "毎週配信 0.84倍（0.72〜0.98）" in r and "一挙配信 2.28倍" in r and "毎週配信 30%・一挙配信 1%" in r
    assert "東アジアでは 3.3倍" in r and "例外：欧州では" in r
    assert "限界" in " ".join(s["q3_thought"].points) and "公開から3週間ほど" in " ".join(s["q3_thought"].points)
    assert "欧州 2.92倍" in q3 and "58%" in q3 and "72%" in q3 and "13%" in q3


def test_titles_have_no_should(v2_config, v2_tables, tmp_path):
    # 東映向けにも使うので「〜すべき」とは書かない
    text = _deck(v2_config, tmp_path).outline(_deck(v2_config, tmp_path).slides(v2_tables))
    assert "すべき" not in text and text.startswith("# ")


def test_html_has_one_page_per_slide(v2_config, v2_tables, tmp_path):
    deck = _deck(v2_config, tmp_path)
    slides = deck.slides(v2_tables)
    html = deck.html(slides)
    assert html.count('<section') == len(slides)
    assert "v2_q1_share.png" in html  # 図はリポジトリの図をそのまま使う
