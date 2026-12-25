#!/usr/bin/env bash
# スライドを作る: 表の数字 → deck_data.json → PowerPoint（誤差線・テーマの色・日本語フォントを後から書き込む）
# 必要なもの: Node.js（npm install pptxgenjs）、Python（pandas）
set -euo pipefail
cd "$(dirname "$0")"
OUT="anime-ip-market-2026-12.pptx"
python3 make_deck_data.py
node build.js
python3 errbars.py deck.pptx
python3 theme.py deck.pptx
mv deck.pptx "$OUT"
rm -f theme.json
echo "written: reports/slides/${OUT}（PDF は PowerPoint の「書き出し」で作る）"
