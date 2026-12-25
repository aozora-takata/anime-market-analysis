"""v2 の分析に共通する土台：設定の読み込みと、分析クラスの型。"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, ClassVar

import numpy as np
import pandas as pd
import yaml

from .. import paths

V2_CONFIG = paths.CONFIG / "v2.yaml"


class Config:
    """
    v2 の設定ファイル（config/v2.yaml）を読み、節ごとに渡す。

    入力：path — 設定ファイルの場所（既定は config/v2.yaml）
    出力：section() で、節の名前に対応する辞書を返す
    """

    def __init__(self, path: Path = V2_CONFIG) -> None:
        """
        設定ファイルを読み込む。

        入力：path — YAML の設定ファイルの場所
        出力：なし（読み込んだ中身を self.data に持つ）
        """
        self.path = Path(path)
        self.data: dict[str, Any] = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}

    def section(self, name: str) -> dict[str, Any]:
        """
        設定の1つの節を返す。

        入力：name — 節の名前（例 "netflix_labels"）
        出力：その節の辞書。節が無ければ KeyError
        """
        if name not in self.data:
            raise KeyError(f"{self.path} に節 '{name}' がありません")
        return self.data[name]


class Analysis(ABC):
    """
    v2 の分析の型。load（読む）→ compute（計算する）→ save（書く）の順に動く。

    入力：output_dir — 結果の表を書くフォルダ、seed — 乱数の種
    出力：run() で、書き出したファイルの場所の辞書を返す
    """

    name: ClassVar[str]  # 結果のファイル名の頭に付ける名前（例 "q1_anime_share"）

    def __init__(self, output_dir: Path = paths.TABLES, seed: int = paths.SEED) -> None:
        """
        出力先と乱数の種を決める。

        入力：output_dir — 結果の表を書くフォルダ、seed — 乱数の種
        出力：なし
        """
        self.output_dir = Path(output_dir)
        self.seed = seed

    def rng(self) -> np.random.Generator:
        """
        毎回同じ種から乱数の生成器を作る（同じ入力なら同じ結果にするため）。

        入力：なし
        出力：numpy の乱数の生成器
        """
        return np.random.default_rng(self.seed)

    @abstractmethod
    def load(self) -> dict[str, pd.DataFrame]:
        """
        分析に使うデータを読み込む。

        入力：なし（読み込み元は各クラスで決める）
        出力：名前 → 表 の辞書
        """

    @abstractmethod
    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        読み込んだデータから結果の表を作る。ファイルは読み書きしない（テストの対象）。

        入力：data — load() の戻り値と同じ形の辞書
        出力：名前 → 結果の表 の辞書
        """

    def save(self, results: dict[str, pd.DataFrame]) -> dict[str, Path]:
        """
        結果の表を CSV に書く。ファイル名は「<name>_<結果の名前>.csv」。

        入力：results — compute() の戻り値
        出力：結果の名前 → 書いたファイルの場所 の辞書
        """
        self.output_dir.mkdir(parents=True, exist_ok=True)
        written = {}
        for key, table in results.items():
            path = self.output_dir / f"{self.name}_{key}.csv"
            table.to_csv(path, index=False)
            written[key] = path
        return written

    def run(self) -> dict[str, Path]:
        """
        読む → 計算する → 書く を順に行う。

        入力：なし
        出力：結果の名前 → 書いたファイルの場所 の辞書
        """
        return self.save(self.compute(self.load()))
