"""データの整形 → 01〜03・付録A の分析 → 図 → findings.md を順に実行する。"""
from anime_market import figures, findings, prepare
from anime_market.analysis import boxoffice, entry, streaming, theatrical

if __name__ == "__main__":
    prepare.main()
    for step in (entry, theatrical, streaming, boxoffice):
        step.main()
    figures.main()
    findings.main()
