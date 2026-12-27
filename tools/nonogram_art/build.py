"""把 art.txt、murals.txt 的圖變成數織題目（src/cmuh_common/tablegames/nonogram_art.py）。

大寫是要塗的格子，小寫是解完才上色、不用塗的格子，「-」是白色，「.」是空白。每張圖挑一種
「哪些顏色不用塗」的方式，讓線推理解得完；都不行時再試著放過一兩格，或一塊一塊決定。
murals.txt 是 30×20 的大圖，切成 6 塊 10×10，每一塊各自挑。
用法：python tools/nonogram_art/build.py
"""
import itertools
import random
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


def murals() -> list[tuple[str, str, list[str]]]:
    out = []
    for block in (Path(__file__).parent / "murals.txt").read_text(encoding="utf-8").strip().split("\n\n"):
        head, *rows = block.split("\n")
        if len(rows) != 20 or any(len(row) != 30 for row in rows):
            raise SystemExit(f"{head}：大小不對")
        out.append((*head.split(" ", 1), rows))
    return out


def pieces(mural: tuple[str, str, list[str]]) -> list[tuple[str, str, list[str]]]:
    key, name, rows = mural
    return [(f"{key}{k}", name, [row[k % 3 * 10:k % 3 * 10 + 10] for row in rows[k // 3 * 10:k // 3 * 10 + 10]]) for k in range(6)]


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
    return sum(len(line) for line in lines if line != (0,)) - 3 * lines.count((size,)) - 9 * lines.count((0,))             # 整排空的最沒意思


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
    if best is None or _empty(best[1], size):
        best = _by_patch(key, text, size, tried, best)
    return f"{key} {name}\n{best[1]}" if best else None


def _empty(written: str, size: int) -> int:
    """有幾排整排不用塗。"""
    rows = written.split("\n")
    return sum(not any(c.isupper() for c in line) for line in (*rows, *zip(*rows, strict=True)))


def _patches(text: str, size: int) -> list[list[int]]:
    """同一個顏色連在一起的格子。"""
    seen: set[int] = set()
    out = []
    for first, c in enumerate(text):
        if not c.isupper() or first in seen:
            continue
        patch, todo = [], [first]
        seen.add(first)
        while todo:
            i = todo.pop()
            patch.append(i)
            near = [i - size, i + size] + [i - 1] * (i % size > 0) + [i + 1] * (i % size < size - 1)
            for j in near:
                if 0 <= j < len(text) and j not in seen and text[j] == c:
                    seen.add(j)
                    todo.append(j)
        out.append(patch)
    return out


def _by_patch(key: str, text: str, size: int, tried: list[list[bool]], best: tuple[int, str] | None) -> tuple[int, str] | None:
    """整個顏色一起塗或不塗都還有空的一排時：改成一塊一塊決定，盡量每一排都有得塗。"""
    rng, patches = random.Random(key), _patches(text, size)
    for on in [[c.isupper() for c in best[1].replace("\n", "")]] * 2 if best else rng.sample(tried, min(6, len(tried))):
        now, score = list(on), works(on, size)
        for _ in range(2500):
            new = list(now)
            for patch in rng.sample(patches, min(len(patches), rng.choice((1, 1, 2, 3)))):
                for i in patch:
                    new[i] = not now[patch[0]]
            got = works(new, size)
            if got is not None and (score is None or got >= score):
                now, score = new, got
        if score is not None:
            best = max(best or (-999, ""), (score, _written(text, now, size)))
    return best


def _written(text: str, on: list[bool], size: int) -> str:
    line = "".join(c if v else c.lower() for c, v in zip(text, on, strict=True))
    return "\n".join(line[r * size:(r + 1) * size] for r in range(size))


if __name__ == "__main__":
    pictures = load()
    with ProcessPoolExecutor(12) as pool:
        made = list(pool.map(pick, pictures))
        big = murals()
        cut = [piece for mural in big for piece in pieces(mural)]
        done = list(pool.map(pick, cut))
    if missing := [p[0] for p, m in zip(cut, done, strict=True) if m is None]:
        raise SystemExit(f"大圖解不完：{missing}")
    walls = []
    for n, (key, name, _rows) in enumerate(big):
        six = [str(m).split("\n")[1:] for m in done[n * 6:n * 6 + 6]]
        walls.append("\n".join([f"{key} {name}", *("".join(six[r // 10 * 3 + c][r % 10] for c in range(3)) for r in range(20))]))
    print("解不完：", [p[0] for p, m in zip(pictures, made, strict=True) if m is None])
    head = '"""數織的圖案。由 tools/nonogram_art/build.py 從 art.txt 產生，不要直接改。\n\n大寫要塗，小寫解完才上色，「-」是白色，「.」是空白。\n"""\nART = """'
    OUT.write_text(head + "\n\n".join(m for m in made if m) + '"""\n\n#: 大圖，30×20\nMURALS = """' + "\n\n".join(walls) + '"""\n', encoding="utf-8", newline="\n")
