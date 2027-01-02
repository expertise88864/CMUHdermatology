"""把 `words/` 裡逐條審過的說法壓成 `src/dxcodes/packed_words.py`（更新檔只帶壓縮過的，小三分之二）。

    python tools/diagnosis_codes/pack_words.py            # 改了 words/ 裡的文字之後跑
    python tools/diagnosis_codes/pack_words.py --check    # 兩邊一樣嗎

`names.txt`：代碼＋說法（分號隔開）；`names_many.txt`：一個說法有好幾種意思；`eyeent*.txt`：眼科、耳鼻喉、牙科；`clinics.txt`：婦產、兒科、泌尿。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "src"
sys.path.insert(0, str(SRC))

import packing  # noqa: E402

from dxcodes import tables  # noqa: E402

FILES = ("names", "names_many", "eyeent", "eyeent_many", "clinics")
TARGET = SRC / "dxcodes" / "packed_words.py"


def texts() -> list[str]:
    return [(HERE / "words" / f"{name}.txt").read_text(encoding="utf-8").strip() for name in FILES]


def main() -> int:
    data = packing.squeeze("\f".join(texts()))
    if "--check" in sys.argv:
        from dxcodes import packed_words
        same = tables.expand(packed_words.DATA) == "\f".join(texts())
        print("一樣" if same else "不一樣，請重跑 pack_words.py")
        return 0 if same else 1
    rows = "\n".join(f'    r"{data[n:n + 4000]}"' for n in range(0, len(data), 4000))
    TARGET.write_text('"""由 `tools/diagnosis_codes/pack_words.py` 產生，不要手改；原文在 `tools/diagnosis_codes/words/`。"""\n# ruff: noqa: E501\n'
                      f"DATA = (\n{rows}\n)\n", encoding="utf-8", newline="\n")
    print(len(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
