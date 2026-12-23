"""差の差の部品が、効果を仕込んだ合成データで、その効果を取り出せるか（偽の日では0になるか）。"""
import numpy as np
import pandas as pd

from anime_market.events import controls_for, did_windows, jump_by_country, relative_path, week_start


def panel(effect=0.5, release="2023-06-04", seed=0):
    """全国共通の季節の動き＋国ごとの雑音。国 T だけ、公開から4週間 y が effect 上がる。"""
    rng = np.random.default_rng(seed)
    weeks = pd.date_range("2022-01-02", "2024-12-29", freq="W-SUN")
    common = np.sin(np.arange(len(weeks)) / 8)
    rows = []
    for c in ["T", "C1", "C2", "C3", "C4"]:
        y = 3 + common + rng.normal(0, 0.05, len(weeks))
        if c == "T":
            e = (weeks - pd.Timestamp(release)).days // 7
            y = y + np.where((e >= 0) & (e <= 3), effect, 0)
        rows.append(pd.DataFrame({"country": c, "week": weeks, "y": y}))
    return pd.concat(rows, ignore_index=True)


def test_week_start_is_sunday():
    assert week_start(pd.Timestamp("2023-08-31")) == pd.Timestamp("2023-08-27")  # 木曜 → 日曜
    assert week_start(pd.Timestamp("2023-08-27")) == pd.Timestamp("2023-08-27")


def test_did_recovers_effect_and_placebo_is_zero():
    p = panel(effect=0.5)
    w0 = week_start(pd.Timestamp("2023-06-04"))
    ctrl = ["C1", "C2", "C3", "C4"]
    real = did_windows(relative_path(p, "T", w0, ctrl))
    assert abs(real["w0_3"] - 0.5) < 0.05
    assert abs(real["w13_26"]) < 0.05
    fake = did_windows(relative_path(p, "T", w0 - pd.Timedelta(weeks=40), ctrl))
    assert abs(fake["w0_3"]) < 0.05


def test_controls_exclude_countries_released_soon():
    release = pd.Series({"T": pd.Timestamp("2023-06-04"), "C1": pd.Timestamp("2023-07-01"),
                         "C2": pd.Timestamp("2024-06-01")})
    ctrl = controls_for(release, ["T", "C1", "C2", "C3"], pd.Timestamp("2023-06-04"))
    assert ctrl == ["C2", "C3"]  # C1 は26週以内に公開するので対照にしない


def test_jump_by_country():
    p = panel(effect=0.5)
    j = jump_by_country(p, "2023-06-04")
    assert j.loc["T", "jump"] > j.drop("T")["jump"].max() + 0.3
