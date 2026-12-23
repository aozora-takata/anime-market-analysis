"""生データ（Google トレンドの JSON、Box Office Mojo、世界銀行）を、分析用の表にそろえる。"""
from __future__ import annotations

import json

import pandas as pd
import pycountry
import yaml

from . import paths

WDI_CODES = {"SP.POP.TOTL": "population", "NY.GDP.PCAP.CD": "gdp_pc", "IT.NET.USER.ZS": "internet_pct",
             "SP.POP.0014.TO.ZS": "age_0_14_pct"}
MOJO_NAMES = {"Domestic": "US", "South Korea": "KR", "Türkiye": "TR", "Vietnam": "VN",
              "United Kingdom": "GB", "United Arab Emirates": "AE", "Hong Kong": "HK"}


def _terms() -> dict[str, list[str]]:
    q = yaml.safe_load((paths.CONFIG / "trends_queries.yaml").read_text(encoding="utf-8"))
    return {k: list(v) for k, v in q.items() if k in ("titles", "forms_one_piece", "forms_dragon_ball")}


def trends_tables(path=paths.TRENDS_JSON) -> dict[str, pd.DataFrame]:
    """JSON を3つの表にする: shift（15回の取得）、prerelease（公開前の関心）、weekly（週次）。"""
    data = json.loads(path.read_text(encoding="utf-8"))["data"]
    terms = _terms()
    shift, pre, weekly = [], [], []
    for key, val in data.items():
        kind, a, b = key.split("|")
        if kind == "shift":
            for c, vals in val.items():
                for term, v in zip(terms[a], vals, strict=True):
                    shift.append({"set": a, "window": b, "country": c, "term": term, "value": v})
        elif kind == "pre":
            for c, vals in val.items():
                pre.append({"film": a, "window": b, "country": c, "pre_interest": vals[0]})
        elif kind == "ts":
            for t, v in val:
                weekly.append({"film": a, "country": b, "week": pd.to_datetime(t, unit="s").date(), "value": v})
    return {"trends_shift": pd.DataFrame(shift), "trends_prerelease": pd.DataFrame(pre),
            "trends_weekly": pd.DataFrame(weekly)}


def _iso2(name: str) -> str | None:
    if name in MOJO_NAMES:
        return MOJO_NAMES[name]
    try:
        return pycountry.countries.lookup(name).alpha_2
    except LookupError:
        return None


def boxoffice_table(path=paths.BOXOFFICE_CSV) -> pd.DataFrame:
    """Box Office Mojo の国別の公開日と興収。Domestic は米国＋カナダ（米国として扱う）。"""
    bo = pd.read_csv(path, na_values=["–"])
    bo["country"] = bo["market"].map(_iso2)
    bo["release"] = pd.to_datetime(bo["release"], format="%b %d, %Y", errors="coerce")
    return bo


def extract_wdi_small(full=paths.WDI_FULL_CSV, out=paths.WDI_SMALL_CSV) -> None:
    """世界銀行の一括ダウンロード（WDICSV.csv）から、使う4指標の2015〜2025年だけを抜き出す。"""
    w = pd.read_csv(full)
    keep = ["Country Name", "Country Code", "Indicator Name", "Indicator Code"] + [str(y) for y in range(2015, 2026)]
    w[w["Indicator Code"].isin(WDI_CODES)][keep].to_csv(out, index=False)


def _a2(code: str) -> str | None:
    c = pycountry.countries.get(alpha_3=code)
    return c.alpha_2 if c else None


def wdi_table(path=paths.WDI_SMALL_CSV) -> pd.DataFrame:
    """国ごとの最新年の値と、2022年（劇場版の公開年）の人口・1人当たりGDP・ネット利用率。"""
    if not path.exists():
        extract_wdi_small(out=path)
    w = pd.read_csv(path)
    years = [c for c in w.columns if c.isdigit()]
    long = w.melt(id_vars=["Country Code", "Indicator Code"], value_vars=years, var_name="year").dropna()
    long["year"] = long["year"].astype(int)
    latest = long.sort_values("year").groupby(["Country Code", "Indicator Code"]).tail(1)
    wide = latest.pivot(index="Country Code", columns="Indicator Code", values="value").rename(columns=WDI_CODES)
    wide["country"] = [_a2(c) for c in wide.index]
    wide = wide.dropna(subset=["country"]).set_index("country")
    y22 = long[long["year"] == 2022].pivot(index="Country Code", columns="Indicator Code", values="value")
    y22.index = [_a2(c) for c in y22.index]
    y22 = y22[y22.index.notna() & ~y22.index.duplicated()]
    for code, name in [("SP.POP.TOTL", "population_2022"), ("NY.GDP.PCAP.CD", "gdp_pc_2022"),
                       ("IT.NET.USER.ZS", "internet_pct_2022")]:
        wide[name] = y22.get(code)
    return wide


def main() -> None:
    paths.ensure_dirs()
    for name, df in trends_tables().items():
        df.to_csv(paths.PROCESSED / f"{name}.csv", index=False)
    boxoffice_table().to_csv(paths.PROCESSED / "boxoffice.csv", index=False)
    wdi_table().to_csv(paths.PROCESSED / "wdi.csv")
    print("prepared:", ", ".join(sorted(p.name for p in paths.PROCESSED.glob("*.csv"))))


if __name__ == "__main__":
    main()
