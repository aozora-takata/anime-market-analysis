.PHONY: setup test lint data analysis figures findings all slides

setup:      ## 仮想環境を作り、パッケージを入れる
	python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"

test:       ## テスト（データ不要。合成データで手法を確かめる）
	pytest -q

lint:
	ruff check src tests scripts reports/slides

data:       ## data/raw → data/processed
	python -m anime_market.prepare

analysis: data   ## 01 入口 / 02 劇場公開 / 03 配信 / 付録A 興収
	python -m anime_market.analysis.entry
	python -m anime_market.analysis.theatrical
	python -m anime_market.analysis.streaming
	python -m anime_market.analysis.boxoffice

figures:
	python -m anime_market.figures

findings:
	python -m anime_market.findings

all: analysis figures findings   ## 全部

slides:     ## スライド（Node.js と pptxgenjs が必要）
	bash reports/slides/make.sh
