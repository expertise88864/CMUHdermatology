# -*- coding: utf-8 -*-
"""戀愛遊戲圖檔的共用工具(使用者 2026-12-16:圖片太多,第一次更新很久)。

圖檔放 `assets/romance/<art|cg>/<名字>.webp`(真正的 WebP),★不在★線上更新的 manifest 裡;
程式只帶一份索引 `src/cmuh_common/romance/asset_index.py`(名字 → 大小、SHA256),
診間電腦的主程式在閒置時自己到 GitHub 抓(cmuh_common/romance/assets.py)。

用法:
    python scripts/romance_assets.py          依 assets/romance/ 重寫索引
    python scripts/romance_assets.py --check  只檢查索引跟圖檔一不一致(不一致回 1)
"""
from __future__ import annotations

import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(ROOT, "assets", "romance")
INDEX_FILE = os.path.join(ROOT, "src", "cmuh_common", "romance", "asset_index.py")
KINDS = ("art", "cg")


def save(kind: str, name: str, data: bytes) -> None:
    """寫一張圖(romance_cg_pack / romance_art_pack 用);寫完要再呼叫 write_index()。"""
    d = os.path.join(ASSET_DIR, kind)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name + ".webp"), "wb") as f:
        f.write(data)


def index_text() -> str:
    rows = []
    for kind in KINDS:
        d = os.path.join(ASSET_DIR, kind)
        for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if not fn.endswith(".webp"):
                continue
            with open(os.path.join(d, fn), "rb") as f:
                data = f.read()
            rows.append(f'    "{kind}/{fn[:-5]}": ({len(data)}, "{hashlib.sha256(data).hexdigest()}"),\n')
    return ('# -*- coding: utf-8 -*-\n'
            '"""戀愛遊戲圖檔索引:`<art|cg>/<名字>` → (位元組數, SHA256)。\n\n'
            '由 scripts/romance_assets.py 產生,不要手改。圖檔在 assets/romance/,由 assets.py 背景下載。"""\n'
            f'INDEX: dict = {{\n{"".join(rows)}}}\n')


def write_index() -> int:
    text = index_text()
    with open(INDEX_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return text.count("\n    \"")


def main(argv: list) -> int:
    if argv[1:] == ["--check"]:
        with open(INDEX_FILE, encoding="utf-8") as f:
            same = f.read() == index_text()
        print("索引一致" if same else "索引跟 assets/romance/ 不一致,請跑 python scripts/romance_assets.py")
        return 0 if same else 1
    print(f"索引寫了 {write_index()} 張")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
