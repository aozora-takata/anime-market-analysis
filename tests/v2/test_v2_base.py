"""v2 の土台（Config・Analysis）が決めたとおりに動くか。"""
import pandas as pd
import pytest

from anime_market.v2.base import Analysis, Config


class _Double(Analysis):
    """テスト用：列 x を2倍にするだけの分析。"""

    name = "double"

    def load(self) -> dict[str, pd.DataFrame]:
        """テスト用の小さな表を返す。

        入力：なし
        出力：{"input": 列 x の表}
        """
        return {"input": pd.DataFrame({"x": [1, 2, 3]})}

    def compute(self, data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """x を2倍にする。

        入力：data — {"input": 列 x の表}
        出力：{"doubled": 列 x の表}
        """
        return {"doubled": data["input"].assign(x=lambda d: d["x"] * 2)}


def test_run_writes_named_csv(tmp_path):
    written = _Double(output_dir=tmp_path).run()
    assert written["doubled"] == tmp_path / "double_doubled.csv"
    assert pd.read_csv(written["doubled"])["x"].tolist() == [2, 4, 6]


def test_rng_is_reproducible(tmp_path):
    a = _Double(output_dir=tmp_path, seed=1)
    assert a.rng().random() == a.rng().random()


def test_config_section(tmp_path):
    p = tmp_path / "v2.yaml"
    p.write_text("netflix_labels:\n  min_members: 100\n", encoding="utf-8")
    cfg = Config(p)
    assert cfg.section("netflix_labels")["min_members"] == 100
    with pytest.raises(KeyError):
        cfg.section("missing")


def test_analysis_cannot_skip_compute():
    class _Broken(Analysis):
        name = "broken"

        def load(self):
            return {}

    with pytest.raises(TypeError):
        _Broken()
