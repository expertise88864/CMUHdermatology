"""把 `words/corrections.txt` 裡逐條核對過官方索引的更正，套到 `src/dxcodes/packed_more.py`（公開疾病名稱的同義詞）。

    python tools/diagnosis_codes/correct_more.py          # 重新產生 packed_more 或改了 corrections.txt 之後跑（跑幾次結果都一樣）

一列一個名稱：`名稱<Tab>代碼`（改成這個代碼）、`名稱<Tab>?`（只列出來，不勾）、`名稱<Tab>-`（拿掉：平常的字，不是病名）。
另外拿掉「某某 disorder」：同一個病已經有「某某」時，多這一列只會讓錯的多一次、檔案變大。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "src"
sys.path.insert(0, str(SRC))

import packing  # noqa: E402

from dxcodes import packed_more, tables, words  # noqa: E402

TARGET = SRC / "dxcodes" / "packed_more.py"


def main() -> int:
    fixes = dict(line.split("\t") for line in (HERE / "words" / "corrections.txt").read_text(encoding="utf-8").splitlines() if line)
    english, chinese, short = ([tuple(row) for row in zip(*table, strict=True)] for table in tables.unpack(packed_more.DATA))
    known = {name for name, _code, _use in english}
    plain = known | {words.bag(name) for name in known}
    out = []
    for table in (english, chinese):
        rows = []
        for name, code, use in table:
            base = name.removesuffix(" disorder")
            if base != name and name not in fixes and " " in base and (base in plain or words.bag(base) in plain):
                continue
            fix = fixes.get(name) or (fixes.get(base) if base != name else None)
            if fix == "-":
                continue
            rows.append((name, code, "F") if fix == "?" else (name, fix, use) if fix else (name, code, use))
        out.append(sorted(rows, key=lambda row: (row[1], row[0])))
    data = packing.pack([*out, short], packing.MORE)
    text = TARGET.read_text(encoding="utf-8")
    rows = "\n".join(f'    "{data[n:n + 4000]}"' for n in range(0, len(data), 4000))
    TARGET.write_text(f"{text[:text.index('DATA = (')]}DATA = (\n{rows}\n)\n", encoding="utf-8", newline="\n")
    print("英文", len(english), "→", len(out[0]), "中文", len(chinese), "→", len(out[1]), "大小", len(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
