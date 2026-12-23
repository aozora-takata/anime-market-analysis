"""テーマの色（theme.json）と、日本語フォント（Hiragino Sans、macOS 標準）を .pptx に書き込む。"""
import json
import re
import shutil
import sys
import zipfile

JA = "Hiragino Sans"


def main(src: str) -> None:
    colors = json.load(open("theme.json", encoding="utf-8"))["colors"]
    tmp = src + ".tmp"
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            if it.filename.endswith("/"):
                continue  # フォルダの項目は入れない（クラウドで開けないことがある）
            b = zi.read(it.filename)
            if re.match(r"ppt/theme/theme\d+\.xml$", it.filename):
                x = b.decode("utf8")
                x = x.replace('<a:ea typeface=""/>', f'<a:ea typeface="{JA}"/>')
                x = re.sub(r'<a:font script="Jpan" typeface="[^"]*"/>', f'<a:font script="Jpan" typeface="{JA}"/>', x)
                for k, v in colors.items():
                    x = re.sub(rf"<a:{k}>.*?</a:{k}>", f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>', x, count=1, flags=re.S)
                b = x.encode("utf8")
            zo.writestr(it, b)
    shutil.move(tmp, src)


if __name__ == "__main__":
    main(sys.argv[1])
