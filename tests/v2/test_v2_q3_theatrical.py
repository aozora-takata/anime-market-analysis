"""Q3 劇場公開：答えの分かっている合成データで、効果を正しく取り出すか。"""
import numpy as np
import pandas as pd
import pytest

from anime_market.v2.base import Config
from anime_market.v2.q3_theatrical import Q3Theatrical

WEEKS = pd.date_range("2022-01-02", periods=80, freq="7D")  # 日曜日
EFFECT = {(0, 3): 0.5, (4, 12): 0.2, (13, 26): 0.0}  # 公開からの週 → log(1+検索) の上がり方
RELEASE = {"AA": 20, "BB": 30, "CC": 40, "JP": 25}  # 国 → 公開の週（JP は除く国）


def _config(tmp_path, n_perm=200):
    p = tmp_path / "v2.yaml"
    p.write_text(
        "q3_theatrical:\n  films: {f1: 作品1}\n  pre: 12\n  post: 26\n"
        "  windows: {w0_3: [0, 3], w4_12: [4, 12], w13_26: [13, 26]}\n  weekly_ref: [-12, -5]\n"
        f"  exclude: [JP]\n  n_perm: {n_perm}\n  ci: 0.95\n", encoding="utf-8")
    return Config(p)


def _data():
    rng = np.random.default_rng(0)
    countries = ["AA", "BB", "CC", "DD", "EE", "FF", "GG", "JP"]
    unit = dict(zip(countries, rng.normal(2, 0.5, len(countries)), strict=True))
    time = rng.normal(0, 0.3, len(WEEKS))
    rows = []
    for c in countries:
        for i, w in enumerate(WEEKS):
            y = unit[c] + time[i]
            if c in RELEASE:
                e = i - RELEASE[c]
                y += sum(v for (a, b), v in EFFECT.items() if a <= e <= b)
            rows.append(("f1", c, w, np.expm1(y)))
    trends = pd.DataFrame(rows, columns=["film", "country", "week", "value"])
    # 公開日は週の途中（水曜日）。その週の日曜日に丸められる
    releases = pd.DataFrame({"film": "f1", "country": list(RELEASE),
                             "release": [WEEKS[i] + pd.Timedelta(days=3) for i in RELEASE.values()]})
    return {"trends": trends, "releases": releases}


def test_events_use_clean_controls(tmp_path):
    q = Q3Theatrical(config=_config(tmp_path), output_dir=tmp_path)
    ev = q.events(q.panels(_data()["trends"]), _data()["releases"]).set_index("country")
    assert "JP" not in ev.index  # 除く国は使わない
    # AA（20週）の対照：まだ公開していない国のうち、公開が 20+26 週より後の国と、公開しない国
    assert ev.loc["AA", "controls"] == ["DD", "EE", "FF", "GG"]  # BB(30)・CC(40) は窓の中で公開するので外す


def test_bins_recover_effect(tmp_path):
    q = Q3Theatrical(config=_config(tmp_path), output_dir=tmp_path)
    out = q.compute(_data())
    b = out["bins"].query("film == 'all'").set_index("window")
    assert b.loc["w0_3", "coef"] == pytest.approx(0.5, abs=1e-6)
    assert b.loc["w4_12", "coef"] == pytest.approx(0.2, abs=1e-6)
    assert b.loc["w13_26", "coef"] == pytest.approx(0.0, abs=1e-6)
    assert b.loc["w0_3", "pct"] == pytest.approx((np.exp(0.5) - 1) * 100)
    assert b.loc["w0_3", "p_perm"] < 0.05  # 公開日を入れ替えると、こんな上がり方はめったに出ない


def test_weekly_curve_flat_before_release(tmp_path):
    q = Q3Theatrical(config=_config(tmp_path), output_dir=tmp_path)
    weekly = q.compute(_data())["weekly"]
    assert set(weekly["film"]) == {"all", "f1"}  # 作品ごとと、まとめた値
    w = weekly.query("film == 'f1'").set_index("e")["coef"]
    assert w.loc[-4:-1].abs().max() == pytest.approx(0.0, abs=1e-6)  # 公開前は動かない
    assert w.loc[0:3].to_numpy() == pytest.approx([0.5] * 4, abs=1e-6)


def test_permutation_is_reproducible(tmp_path):
    a = Q3Theatrical(config=_config(tmp_path, n_perm=20), output_dir=tmp_path).compute(_data())["perm"]
    b = Q3Theatrical(config=_config(tmp_path, n_perm=20), output_dir=tmp_path).compute(_data())["perm"]
    pd.testing.assert_frame_equal(a, b)
    assert set(a.columns) == {"draw", "window", "coef"}
