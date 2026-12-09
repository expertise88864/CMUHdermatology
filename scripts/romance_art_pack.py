# -*- coding: utf-8 -*-
"""把戀愛遊戲的立繪 PNG 打包成可以走線上更新的文字模組(使用者 2026-12-09 交付立繪,外審第 1 輪)。

診間電腦的更新器只下載 manifest 裡的文字檔(*.py 等),PNG 不會送到。所以交付的立繪轉成
WebP(品質 95、透明度無損)再 base64,寫成 `src/cmuh_common/romance/art_pack/<名字>.py`,
裡面只有一個字串 DATA。遊戲用 `portrait.art_image()` 讀,不寫任何檔案。

用法:
    python scripts/romance_art_pack.py <放 PNG 的資料夾>
檔名規則同 romance/art/README.md:<角色>_<性別>_<表情>.png(例如 bai_f_smile.png)。
只接受 300×340 的 RGBA PNG;同名的打包檔會被覆蓋。
"""
from __future__ import annotations

import base64
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK_DIR = os.path.join(ROOT, "src", "cmuh_common", "romance", "art_pack")
NAME = re.compile(r"^[a-z]+(_[mf])?(_[a-z]+)?$")
SIZE = (300, 340)
CHUNK = 96


def encode(png_path: str) -> str:
    from PIL import Image
    with Image.open(png_path) as im:
        if im.size != SIZE:
            raise ValueError(f"{png_path}: 大小 {im.size},要 {SIZE}")
        im = im.convert("RGBA")
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=95, alpha_quality=100, method=6)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def module_text(name: str, data: str) -> str:
    lines = [data[i:i + CHUNK] for i in range(0, len(data), CHUNK)]
    body = "\n".join(f'    "{ln}"' for ln in lines)
    return ('# -*- coding: utf-8 -*-\n'
            f'"""戀愛遊戲立繪 {name}(WebP、base64;由 scripts/romance_art_pack.py 產生,不要手改)。"""\n'
            f'DATA = (\n{body}\n)\n')


def main(argv: list) -> int:
    if len(argv) != 2 or not os.path.isdir(argv[1]):
        print(__doc__)
        return 2
    os.makedirs(PACK_DIR, exist_ok=True)
    n = 0
    for fn in sorted(os.listdir(argv[1])):
        stem, ext = os.path.splitext(fn)
        if ext.lower() != ".png":
            continue
        if not NAME.match(stem):
            print(f"略過(檔名不合規則):{fn}")
            continue
        text = module_text(stem, encode(os.path.join(argv[1], fn)))
        with open(os.path.join(PACK_DIR, stem + ".py"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        n += 1
    print(f"打包 {n} 張到 {PACK_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
