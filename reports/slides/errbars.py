"""pptxgenjs のグラフを後から直す: 95%区間の誤差線を足し、100%積み上げの小さい区切り（8%未満）のラベルを消す。"""
import json
import re
import shutil
import sys
import zipfile

D = json.load(open("deck_data.json", encoding="utf-8"))
P = D["periods"]
TARGETS = {  # 系列名: (上側の幅, 下側の幅)
    "入口の比重": ([r[3] - r[1] for r in D["entry"]], [r[1] - r[2] for r in D["entry"]]),
    "プラセボ検定": ([P[k][2] - P[k][0] for k in ("real|w0_3", "placebo|w0_3")],
                [P[k][0] - P[k][1] for k in ("real|w0_3", "placebo|w0_3")]),
}


def lit(v):
    pts = "".join(f'<c:pt idx="{i}"><c:v>{x:.4f}</c:v></c:pt>' for i, x in enumerate(v))
    return f'<c:numLit><c:formatCode>General</c:formatCode><c:ptCount val="{len(v)}"/>{pts}</c:numLit>'


def errbars(plus, minus):
    return ('<c:errBars><c:errBarType val="both"/><c:errValType val="cust"/><c:noEndCap val="0"/>'
            f"<c:plus>{lit(plus)}</c:plus><c:minus>{lit(minus)}</c:minus>"
            '<c:spPr><a:ln w="19050"><a:solidFill><a:srgbClr val="1A1A1A"/></a:solidFill></a:ln></c:spPr></c:errBars>')


def hide_small_labels(ser: str) -> str:
    vals = re.findall(r"<c:val>.*?</c:val>", ser, re.S)[0]
    pts = re.findall(r'<c:pt idx="(\d+)">\s*<c:v>([^<]+)</c:v>', vals)
    dl = "".join(f'<c:dLbl><c:idx val="{i}"/><c:delete val="1"/></c:dLbl>' for i, v in pts if float(v) < 8)
    return ser.replace("<c:dLbls>", "<c:dLbls>" + dl, 1) if dl else ser


def main(src: str) -> None:
    tmp, done = src + ".tmp", 0
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            b = zi.read(it.filename)
            if re.match(r"ppt/charts/chart\d+\.xml$", it.filename):
                x = b.decode("utf8")
                if 'grouping val="percentStacked"' in x:
                    x = re.sub(r"<c:ser>.*?</c:ser>", lambda m: hide_small_labels(m.group(0)), x, flags=re.S)
                for name, (plus, minus) in TARGETS.items():
                    if f"<c:v>{name}</c:v>" in x and "<c:errBars>" not in x:
                        x = x.replace("<c:cat>", errbars(plus, minus) + "<c:cat>", 1)
                        done += 1
                b = x.encode("utf8")
            zo.writestr(it, b)
    shutil.move(tmp, src)
    print("errbars added:", done)


if __name__ == "__main__":
    main(sys.argv[1])
