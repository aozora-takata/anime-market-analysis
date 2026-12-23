"""イベント（劇場公開・配信開始）の前後で、検索がどう動いたかを測る部品。"""
from __future__ import annotations

import pandas as pd

PRE, POST = 12, 26  # 公開前12週を基準に、公開後26週まで見る
WINDOWS = {"w0_3": (0, 3), "w4_12": (4, 12), "w13_26": (13, POST)}


def week_start(d: pd.Timestamp) -> pd.Timestamp:
    """その日を含む週の日曜日（Google トレンドの週の始まり）。"""
    d = pd.Timestamp(d)
    return d - pd.Timedelta(days=(d.weekday() + 1) % 7)


def relative_path(series: pd.DataFrame, country: str, w0: pd.Timestamp, controls: list[str]) -> pd.Series | None:
    """公開した国と対照の国（平均）の差を、公開前12週の平均を0として週ごとに返す（index = 公開からの週）。

    series は列 country, week, y（= log1p(検索の値)）を持つ。公開前のデータが無ければ None。
    """
    s = series[series["country"].isin([country, *controls])].copy()
    s["e"] = ((s["week"] - w0).dt.days // 7).astype(int)
    s = s[s["e"].between(-PRE, POST)]
    treated = s[s["country"] == country].set_index("e")["y"]
    control = s[s["country"] != country].groupby("e")["y"].mean()
    d = (treated - control).dropna()
    if d.loc[-PRE:-1].empty:
        return None
    return d - d.loc[-PRE:-1].mean()


def did_windows(path: pd.Series) -> dict[str, float]:
    """週ごとの差（relative_path の結果）を、公開〜3週・4〜12週・13〜26週の平均にまとめる（差の差）。"""
    return {k: float(path.loc[a:b].mean()) for k, (a, b) in WINDOWS.items()}


def controls_for(release: pd.Series, countries: list[str], w0: pd.Timestamp) -> list[str]:
    """対照の国: その作品が公開されていない国か、公開がこの週より26週以上あと。"""
    return [k for k in countries if k not in release.index or release[k] > w0 + pd.Timedelta(weeks=POST)]


def jump_by_country(series: pd.DataFrame, date) -> pd.DataFrame:
    """全世界同時のイベント用: 各国で、公開〜3週と13〜26週の検索が、公開前12週の平均からどれだけ動いたか（log）。"""
    w0 = week_start(pd.Timestamp(date))
    rows = {}
    for c, g in series.groupby("country"):
        y = g.assign(e=((g["week"] - w0).dt.days // 7)).set_index("e")["y"]
        base = y.loc[-PRE:-1].mean()
        rows[c] = (y.loc[0:3].mean() - base, y.loc[13:POST].mean() - base)
    return pd.DataFrame(rows, index=["jump", "keep"]).T
