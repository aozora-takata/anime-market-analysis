"""v2 の結果のまとめが、表の数字をそのまま文章に入れるか。"""
from anime_market.v2.findings import FindingsV2, p_text, signed


def test_q1_section_has_numbers_from_tables(v2_config, v2_tables):
    text = FindingsV2(config=v2_config).q1(v2_tables)
    assert "| 日本 | 31.5%（27.0〜37.7%） | 159 |" in text
    assert "| 米国 | 0.32%（0.07〜0.43%） | 8 |" in text  # 1% 未満は小数2桁まで
    assert "0.62（0.43〜0.89）" in text and "p = 0.009" in text
    assert "| 東アジア | 6.5% | 26.6% | 20.2% |" in text
    assert "13週ずつ" in text and "2000回" in text  # 設定から入る
    assert "傾向がある」にとどめる" in text  # 回帰の読み方の限界を書く


def test_build_has_header_and_note(v2_config, v2_tables):
    text = FindingsV2(config=v2_config).build(v2_tables)
    assert text.startswith("# v2 分析結果")
    assert "手で書き換えない" in text



def test_q2_section_has_numbers_from_tables(v2_config, v2_tables):
    text = FindingsV2(config=v2_config).q2(v2_tables)
    assert "第1軸（説明割合 77.1%）：右にグッズ、左にマンガ・アニメ" in text
    assert "| マンガ・アニメ型 | 2 | 45.0% | 45.0% | 5.0% | 5.0% | 0.96 | ベトナム、米国 |" in text
    assert "作品Bで同じ手順を回すと" in text and "型の一致は 0.79" in text
    assert "中央値 1.00（0.47〜1.00）" in text



def test_q3_section_has_numbers_from_tables(v2_config, v2_tables):
    text = FindingsV2(config=v2_config).q3(v2_tables)
    assert "| 0〜3週 | +71%（+44〜+103%） | +71%（+44〜+103%） |" in text  # 作品ごと → まとめた値（参考）
    assert "（参考）3作品まとめて" in text and "作品1に引っぱられる" in text
    assert "参考（主張には使わない）" in text and "2回のうち公開〜3週の効果が実際以上になったのは1回" in text
    assert "作品1：いちばん高いのは公開から0週目（+141%）。公開の前の週は +37%（+16〜+62%）" in text
    assert "ハザード比 1.32（1.11〜1.57、p = 0.002）" in text
    assert "| 北米 | 13 | 0.0% | 10.2% | —（滞在が少ない） | — |" in text



def test_q3_release_section_has_numbers_from_tables(v2_config, v2_tables):
    text = FindingsV2(config=v2_config).q3_release(v2_tables)
    assert "毎週配信のアニメ 51作品・一挙配信のアニメ 54作品" in text and "345（138作品）は使わない" in text
    assert "毎週配信のアニメの 2.72倍 抜けやすい（2.14〜3.45、p < 0.001）" in text
    assert "| 全体 | 1,245／1,105 | 30.2%／1.2%／16.2% | 0.84（0.72〜0.98） | 2.28（1.91〜2.73） | 2.72（2.14〜3.45） |" in text
    assert "| 北米 | 5／8 | 0.0%／0.0%／10.2% | — | — | — |" in text
    assert "違いがある」にとどめる" in text  # 因果とまでは言わない


def test_signed_and_p_text():
    assert signed(-0.3) == "±0" and signed(71.4) == "+71" and signed(-4.2) == "-4"
    assert p_text(0.0004) == "< 0.001" and p_text(0.012) == "0.012" and p_text(0.012, eq=True) == "= 0.012"
