# -*- coding: utf-8 -*-
"""把戀愛遊戲的立繪 PNG 存成 assets/romance/art/<名字>.webp 並更新索引(使用者 2026-12-09 交付立繪)。

WebP 品質 95、透明度無損;圖檔由診間電腦在閒置時背景下載(2026-12-16 起不再 base64 進程式,
見 romance_assets.py)。遊戲用 `portrait.art_image()` 讀。

用法:
    python scripts/romance_art_pack.py <放 PNG 的資料夾>
檔名規則同 romance/art/README.md:<角色>_<性別>_<表情>.png(例如 bai_f_smile.png)。
只接受 300×340 的 RGBA PNG;同名的打包檔會被覆蓋。
"""
from __future__ import annotations

import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import romance_assets  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = re.compile(r"^[a-z]+(_[mf])?(_[a-z]+)?$")
SIZE = (300, 340)


def encode(png_path: str) -> bytes:
    from PIL import Image
    with Image.open(png_path) as im:
        if im.size != SIZE:
            raise ValueError(f"{png_path}: 大小 {im.size},要 {SIZE}")
        im = im.convert("RGBA")
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=95, alpha_quality=100, method=6)
    return buf.getvalue()


def main(argv: list) -> int:
    if len(argv) != 2 or not os.path.isdir(argv[1]):
        print(__doc__)
        return 2
    n = 0
    for fn in sorted(os.listdir(argv[1])):
        stem, ext = os.path.splitext(fn)
        if ext.lower() != ".png":
            continue
        if not NAME.match(stem):
            print(f"略過(檔名不合規則):{fn}")
            continue
        romance_assets.save("art", stem, encode(os.path.join(argv[1], fn)))
        n += 1
    romance_assets.write_index()
    print(f"存了 {n} 張到 assets/romance/art,索引已更新")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
