"""03 配信: Netflix 実写版 ONE PIECE（2023-08-31、全世界同時）で、国ごとの検索の伸び方の違いを測る。

全世界同時なので「まだ配信していない国」という対照は無い。そこで、イベントの無い偽の日を24通り選び、
国どうしの差が偶然どれくらい揺れるか（標準偏差）を測って、実際の日の差を z で表す。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import paths
from ..events import jump_by_country

RELEASE = "2023-08-31"
GROUPS = {"アフリカ3か国": ["NG", "ZA", "KE"], "欧州6か国": ["GB", "DE", "FR", "ES", "IT", "NL"],
          "中東": ["SA", "AE", "EG"], "東南アジア": ["VN", "TH", "ID", "PH", "MY"],
          "中南米": ["BR", "MX", "AR", "CL", "PE", "CO"], "インド": ["IN"], "日本・韓国": ["JP", "KR"]}


def placebo_dates() -> list[pd.Timestamp]:
    """公開と重ならない偽の日（2022〜2023年前半に5週おき、2024〜2025年前半に6週おき）。"""
    return list(pd.date_range("2022-03-06", "2023-05-01", freq="5W")) + list(
        pd.date_range("2024-03-03", "2025-06-01", freq="6W"))


def netflix(op: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    real = jump_by_country(op, RELEASE)
    fakes = pd.concat([jump_by_country(op, d).assign(date=d) for d in placebo_dates()])
    fakes["rel"] = fakes.groupby("date")["jump"].transform(lambda s: s - s.median())
    noise_sd = float(fakes["rel"].std())
    real["rel"] = real["jump"] - real["jump"].median()
    real["z"] = real["rel"] / noise_sd
    real["pct"] = np.exp(real["jump"]) - 1
    real["keep_pct"] = np.exp(real["keep"]) - 1
    return real.sort_values("pct", ascending=False), noise_sd


def groups(real: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, cs in GROUPS.items():
        cs = [c for c in cs if c in real.index]
        rows.append({"group": name, "countries": " ".join(cs), "ratio": float(np.exp(real.loc[cs, "jump"].mean()))})
    return pd.DataFrame(rows)


def main() -> None:
    paths.ensure_dirs()
    ts = pd.read_csv(paths.PROCESSED / "trends_weekly.csv", parse_dates=["week"])
    ts["y"] = np.log1p(ts["value"])
    real, sd = netflix(ts[ts["film"] == "one_piece"])
    real.index.name = "country"
    real.to_csv(paths.TABLES / "03_streaming_netflix.csv")
    groups(real).to_csv(paths.TABLES / "03_streaming_groups.csv", index=False)
    pd.DataFrame([{"placebo_dates": len(placebo_dates()), "noise_sd_log": sd}]).to_csv(
        paths.TABLES / "03_streaming_noise.csv", index=False)
    print("03 streaming: done")


if __name__ == "__main__":
    main()
