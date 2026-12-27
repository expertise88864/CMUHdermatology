"""把 art.txt 的圖變成數織題目（src/cmuh_common/tablegames/nonogram_art.py）。

大寫是要塗的格子，小寫是解完才上色、不用塗的格子，「-」是白色，「.」是空白。每張圖挑一種
「哪些顏色不用塗」的方式，讓線推理解得完；都不行時再試著放過一兩格。
用法：python tools/nonogram_art/build.py
"""
import itertools
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from cmuh_common.tablegames import nonogram  # noqa: E402

OUT = ROOT / "src" / "cmuh_common" / "tablegames" / "nonogram_art.py"


def load() -> list[tuple[str, str, list[str]]]:
    out, size = [], 10
    for part in (Path(__file__).parent / "art.txt").read_text(encoding="utf-8").split("@"):
        for block in part.strip().split("\n\n"):
            head, *rows = block.strip().split("\n")
            key, name = head.split(" ", 1)
            if len(rows) != size or any(len(row) != size for row in rows):
                raise SystemExit(f"{key}：大小不對")
            out.append((key, name, rows))
        size = 15
    return out


def works(cells: list[bool], size: int) -> int | None:
    """解得完就回傳有多少段數字（越多越有內容）；解不完回傳 None。"""
    solution = [int(on) for on in cells]
    if not .36 <= sum(solution) / len(solution) <= .74:
        return None
    rows = [nonogram.clues(solution[r * size:(r + 1) * size]) for r in range(size)]
    cols = [nonogram.clues(solution[c::size]) for c in range(size)]
    if nonogram.line_solve(rows, cols) != solution:
        return None
    lines = rows + cols
    return sum(len(line) for line in lines if line != (0,)) - 3 * sum(line in ((0,), (size,)) for line in lines)


def pick(picture: tuple[str, str, list[str]]) -> str | None:
    key, name, rows = picture
    size, text = len(rows), "".join(rows).replace("w", "-")
    letters = sorted({c for c in text if c.isupper()})
    best: tuple[int, str] | None = None
    tried = []
    for count in range(len(letters)):
        for light in itertools.combinations(letters, count):
            on = [c.isupper() and c not in light for c in text]
            tried.append(on)
            score = works(on, size)
            if score is not None:
                best = max(best or (-999, ""), (score, _written(text, on, size)))
    for spare in (1, 2):
        for on in tried if best is None else ():
            cells = [i for i, v in enumerate(on) if v]
            if not .36 <= len(cells) / len(on) <= .76:
                continue
            for off in itertools.combinations(cells, spare) if len(on) == 100 or spare == 1 else ():
                less = [v and i not in off for i, v in enumerate(on)]
                score = works(less, size)
                if score is not None:
                    best = max(best or (-999, ""), (score, _written(text, less, size)))
    return f"{key} {name}\n{best[1]}" if best else None


def _written(text: str, on: list[bool], size: int) -> str:
    line = "".join(c if v else c.lower() for c, v in zip(text, on, strict=True))
    return "\n".join(line[r * size:(r + 1) * size] for r in range(size))


if __name__ == "__main__":
    pictures = load()
    with ProcessPoolExecutor(12) as pool:
        made = list(pool.map(pick, pictures))
    print("解不完：", [p[0] for p, m in zip(pictures, made, strict=True) if m is None])
    head = '"""數織的圖案。由 tools/nonogram_art/build.py 從 art.txt 產生，不要直接改。\n\n大寫要塗，小寫解完才上色，「-」是白色，「.」是空白。\n"""\nART = """'
    OUT.write_text(head + "\n\n".join(m for m in made if m) + '"""\n', encoding="utf-8", newline="\n")
