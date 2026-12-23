"""把醫院網站的「院區大樓配置」頁整理成內建資料（`src/cmuh_common/floor_guide_data.py`）。

醫院更新樓層配置時，把 https://www.cmuh.cmu.edu.tw/Contact/FloorGuide 存成檔案，再執行：
    python tools/floor_guide/build.py 存好的網頁.html 2026-12-23
第二個參數是存檔的日期。護理站縮寫不在網頁上，另外寫在 `src/cmuh_common/floor_guide.py`。
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "src/cmuh_common/floor_guide_data.py"
_BUILDING = re.compile(r'<div class="step_div_square" id="n\d+">(.*?)(?=<div class="step_div_square"|商家資訊 SHOP)', re.S)
_FLOOR = re.compile(r'<div class="step_num">\s*<h3>(.*?)</h3>\s*</div>\s*<div class="step_content">(.*?)</div>', re.S)


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text))).strip()


def places(page: str) -> list[tuple[str, str, str, str]]:
    """每個地點：大樓、棟別、樓層、名稱（中文，後面接英文）。"""
    found: list[tuple[str, str, str, str]] = []
    for part in _BUILDING.findall(re.sub(r"<!--.*?-->", "", page, flags=re.S)):
        heading = plain(re.search(r"<h3>(.*?)</h3>", part, re.S)[1])        # type: ignore[index]
        letter = re.search(r"\((\w)棟\)", heading)
        building = heading.split("(")[0].removeprefix("中國醫藥大學").strip()
        for floor, content in _FLOOR.findall(part):
            lines = [part for line in re.split(r"<br\s*/?>", content) for part in re.split(r"(?<=[A-Z.)])\s+(?=[一-鿿])", plain(line))]      # 有的沒寫換行
            for line in filter(None, lines):
                if found and not re.search(r"[一-鿿]", line) and line != "PRO-CARE":           # 英文另起一行的，接回上一個
                    found[-1] = (*found[-1][:3], f"{found[-1][3]} {line}")
                else:
                    found.append((building, letter[1] if letter else "", plain(floor).replace(" ", ""), line))
    return found


def main(argv: list[str]) -> int:
    rows = places(Path(argv[1]).read_text(encoding="utf-8"))
    if len(rows) < 150 or len({row[0] for row in rows}) < 10:
        print(f"只讀到 {len(rows)} 個地點，網頁格式可能改了，沒有寫入。")
        return 1
    body = "".join(f"    {row!r},\n" for row in rows)
    OUT.write_text(f'"""院區大樓配置，由 tools/floor_guide/build.py 產生，不要手動修改。\n\n來源：中國醫藥大學附設醫院網站「院區大樓配置」，{argv[2]} 讀取。\n"""\n\n'
                   f"#: 大樓、棟別、樓層、名稱\nPLACES = (\n{body})\n", encoding="utf-8", newline="\n")
    print(len(rows), "個地點")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
