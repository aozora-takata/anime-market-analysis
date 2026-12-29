.PHONY: setup test lint check data analysis figures findings all slides v2

# 仮想環境を作る Python（3.10 以上）。macOS の python3 は 3.9 のことがあるので、既定は python3.12
BOOT_PYTHON ?= python3.12
VENV := .venv
PY := $(VENV)/bin/python

setup:      ## 仮想環境を作り、パッケージを入れる（例: make setup BOOT_PYTHON=python3.11）
	$(BOOT_PYTHON) -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10 以上が必要です"'
	$(BOOT_PYTHON) -m venv $(VENV)
	$(PY) -m pip install -q -U pip
	$(PY) -m pip install -e ".[dev]"

test:       ## テスト（データ不要。合成データで手法を確かめる）
	$(PY) -m pytest -q

lint:
	$(VENV)/bin/ruff check src tests scripts reports/slides

check: lint test   ## PR の前に通す確認

data:       ## data/raw → data/processed
	$(PY) -m anime_market.prepare

analysis: data   ## 01 入口 / 02 劇場公開 / 03 配信 / 付録A 興収
	$(PY) -m anime_market.analysis.entry
	$(PY) -m anime_market.analysis.theatrical
	$(PY) -m anime_market.analysis.streaming
	$(PY) -m anime_market.analysis.boxoffice

figures:
	$(PY) -m anime_market.figures

findings:
	$(PY) -m anime_market.findings

v2:         ## v2：Q1〜Q3 の表 → 図 → findings_v2.md → 仮スライド（data/raw・data/processed と config/netflix_anime_labels.csv が必要）
	$(PY) -m anime_market.v2.q1_anime_share
	$(PY) -m anime_market.v2.q2_entry
	$(PY) -m anime_market.v2.q3_theatrical
	$(PY) -m anime_market.v2.q3_streaming
	$(PY) -m anime_market.v2.q3_release
	$(PY) -m anime_market.v2.figures
	$(PY) -m anime_market.v2.findings
	$(PY) -m anime_market.v2.draft_slides

all: analysis figures findings   ## 全部

slides:     ## スライド（Node.js と pptxgenjs が必要）
	bash reports/slides/make.sh
