"""スライドの数字を reports/tables から集めて deck_data.json に書く（丸めはスライド側の表示形式で行う）。"""
import json
from pathlib import Path

import pandas as pd

T = Path(__file__).resolve().parents[1] / "tables"
iv = pd.read_csv(T / "01_entry_intervals.csv").set_index(["set", "metric", "country"])


def ci(s, m, c):
    r = iv.loc[(s, m, c)]
    return [float(r["mid"]), float(r["lo"]), float(r["hi"])]


D = {}
curve = pd.read_csv(T / "02_theatrical_weekly_curve.csv")
for k in ["real", "placebo"]:
    s = curve[curve["kind"] == k].sort_values("e")
    D["curve_" + k] = {"e": s["e"].astype(int).tolist(), **{c: (s[c] * 100).tolist() for c in ["pct", "lo", "hi"]}}
D["entry"] = [[label, *ci(s, m, c)] for label, s, m, c in [
    ("ナイジェリア　ゲーム", "forms_dragon_ball", "game_index", "NG"), ("南アフリカ　ゲーム", "forms_dragon_ball", "game_index", "ZA"),
    ("ケニア　ゲーム", "forms_dragon_ball", "game_index", "KE"), ("サウジアラビア　マンガ", "forms_one_piece", "manga_index", "SA"),
    ("エジプト　マンガ", "forms_one_piece", "manga_index", "EG")]]
D["vn_goods"] = ci("forms_one_piece", "goods_index", "VN")
D["vn_anime"] = ci("forms_one_piece", "anime_index", "VN")[0]
sh = pd.read_csv(T / "01_entry_shares_one_piece.csv", index_col=0) * 100
D["shares"] = {c: r.to_dict() for c, r in sh.iterrows()}
nf = pd.read_csv(T / "03_streaming_netflix.csv", index_col=0)
D["nf"] = {c: float(1 + nf.loc[c, "pct"]) for c in ["GB", "DE", "TH", "NG", "ZA", "KE", "FR", "US", "BR", "IN", "EG", "KR", "JP", "SA", "VN"]}
g = pd.read_csv(T / "03_streaming_groups.csv").set_index("group")["ratio"]
D["nf_group"] = {"アフリカ3か国": g["アフリカ3か国"], "欧州6か国": g["欧州6か国"],
                 "ベトナム": D["nf"]["VN"], "サウジアラビア": D["nf"]["SA"]}
s = pd.read_csv(T / "02_theatrical_summary.csv")
s = s[s["film"] == "all"]
D["periods"] = {f"{r.kind}|{r.window}": [r.pct * 100, r.lo * 100, r.hi * 100] for r in s.itertuples()}
(Path(__file__).parent / "deck_data.json").write_text(json.dumps(D, ensure_ascii=False, indent=1), encoding="utf-8")
print("deck_data.json written")
