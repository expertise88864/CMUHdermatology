"""出象棋殘局的題目（src/cmuh_common/tablegames/xiangqi_puzzles_data.py）。

隨機擺子，不用任何現成的題目。收進來的每一題都由 `xiangqi_mate` 看完每一種變化：紅先，剛好 N 步將死、更少步不行、第一步只有一種走法。
再把拿掉也不影響答案的棋子拿掉，最後挑殺法多樣、有誘著的。

用法（一分鐘約出 50 題，可以用不同的種子分幾次跑）：
    python tools/xiangqi_puzzles/build.py find <種子> <秒數> <暫存檔>
    python tools/xiangqi_puzzles/build.py pick <暫存檔>...
"""
import json
import random
import sys
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from cmuh_common.tablegames import xiangqi as xq, xiangqi_puzzles as puzzles  # noqa: E402
from cmuh_common.tablegames.xiangqi_mate import Hunt  # noqa: E402

OUT = ROOT / "src" / "cmuh_common" / "tablegames" / "xiangqi_puzzles_data.py"
WEEKS = 52                                                 # 每個星期幾各幾題：一年，之後左右相反再一年
at = xq.idx
KINGS = {at(4, 0): 4, at(3, 0): 2, at(5, 0): 2, at(4, 1): 2, at(3, 1): 1, at(5, 1): 1, at(3, 2): .4, at(5, 2): .4, at(4, 2): .3}
ADVISORS = [at(3, 0), at(5, 0), at(4, 1), at(3, 2), at(5, 2)]
ELEPHANTS = [at(2, 0), at(6, 0), at(0, 2), at(4, 2), at(8, 2), at(2, 4), at(6, 4)]


def pack(board: Sequence[int]) -> str:
    """盤面寫成一行：由上到下、由左到右，數字是連續幾個空格。"""
    rows = []
    for y in range(xq.H):
        row, gap = "", 0
        for p in board[y * xq.W:(y + 1) * xq.W]:
            if p:
                row += (str(gap) if gap else "") + (puzzles._LETTERS[p].upper() if p > 0 else puzzles._LETTERS[-p])
                gap = 0
            else:
                gap += 1
        rows.append(row + (str(gap) if gap else ""))
    return "/".join(rows)


def scatter(rng: random.Random) -> list[int]:
    """隨便擺一個看起來像殘局的盤面。"""
    board = [0] * (xq.W * xq.H)

    def put(piece: int, cells) -> None:
        board[rng.choice([i for i in cells if not board[i]])] = piece
    board[rng.choices(list(KINGS), list(KINGS.values()))[0]] = -xq.KING
    board[rng.choices((at(4, 9), at(3, 9), at(5, 9), at(4, 8)), (5, 2, 2, 1))[0]] = xq.KING
    for side in (xq.BLACK, xq.RED):
        turned = (lambda i: i) if side == xq.BLACK else (lambda i: len(board) - 1 - i)
        for piece, homes, counts in ((xq.ADVISOR, ADVISORS, (0, 1, 2, 2)), (xq.ELEPHANT, ELEPHANTS, (0, 1, 2))):
            for _ in range(rng.choice(counts)):
                put(piece * side, map(turned, homes))
    big = [xq.ROOK, xq.CANNON, xq.HORSE, xq.PAWN] * 2
    for side, many in ((xq.RED, (2, 3, 3, 4)), (xq.BLACK, (1, 2, 3, 3, 4))):
        for piece in rng.sample(big, rng.choice(many)):
            pawns = range(9, 45) if side == xq.RED else range(45, 81)
            put(piece * side, pawns if piece == xq.PAWN else range(54) if piece == xq.HORSE and side == xq.RED else range(90))
    return board


def by_checks(hunt: Hunt, steps: int) -> bool:
    """每一步都將軍的話，`steps` 步之內將得死嗎。很快，用來先篩。"""
    b = hunt.b
    for mv in xq.pseudo_moves(b, xq.RED):
        taken = hunt._go(mv)
        good = xq.in_check(b, xq.BLACK) and not xq.in_check(b, xq.RED)
        for reply in xq.pseudo_moves(b, xq.BLACK) if good else ():
            also = hunt._go(reply)
            good = xq.in_check(b, xq.BLACK) or (steps > 1 and by_checks(hunt, steps - 1))
            hunt._back(reply, also)
            if not good:
                break
        hunt._back(mv, taken)
        if good:
            return True
    return False


def only_move(board: list[int], steps: int) -> tuple[int, int] | None:
    """剛好 `steps` 步將死、第一步只有一種走法的話，是哪一步。"""
    if xq.in_check(board, xq.BLACK) or xq.in_check(board, xq.RED):
        return None
    hunt = Hunt(board)
    if hunt.wins(xq.RED, steps - 1):
        return None
    found = None
    for mv in hunt._winners(xq.RED, steps):
        if found is not None:
            return None
        found = mv
    return found


def trim(board: list[int], steps: int, key: tuple[int, int], rng: random.Random) -> list[int]:
    """拿掉沒有用到的紅方大子；黑方的留著，盤面才像真的下出來的。"""
    order = [i for i, p in enumerate(board) if p > xq.ELEPHANT and i != key[0]]
    rng.shuffle(order)
    for i in order:
        less = list(board)
        less[i] = 0
        if only_move(less, steps) == key:
            board = less
    return board


def describe(board: list[int], steps: int, key: tuple[int, int]) -> dict:
    """這一題的答案和特色。"""
    hunt = Hunt(board)
    checks = sum(hunt._checks(xq.RED, mv) for mv in xq.legal_moves(board, xq.RED)) - hunt._checks(xq.RED, key)
    row = {"steps": steps, "key": key, "reply": None, "takes": bool(board[key[1]]), "quiet": not hunt._checks(xq.RED, key), "checks": checks,
           "gives": 0, "wide": 0, "kinds": 0}
    line, left, now = [], steps, key
    while True:
        line.append(now)
        hunt._go(now)
        left -= 1
        if not left or hunt.stuck(xq.BLACK):
            break
        replies = xq.legal_moves(hunt.b, xq.BLACK)
        row["gives"] += any(hunt.b[t] for _f, t in replies)
        row["wide"] += len(replies)
        reply = puzzles.answer(hunt, left)
        row["reply"] = row["reply"] or reply
        hunt._go(reply)
        now = hunt.winners(xq.RED, 1 if hunt.wins(xq.RED, 1) else left)[0]
    passed = Hunt(board)
    return row | {"way": puzzles.way(hunt.b), "threat": passed.wins(xq.BLACK, 1), "moved": sorted({abs(board[f]) for f, _t in line[:1]}),
                  "pieces": sum(1 for p in board if p), "board": pack(board), "length": len(line)}


def find(seed: int, seconds: float, path: Path) -> None:
    rng, end, count = random.Random(seed), time.monotonic() + seconds, Counter()
    with path.open("a", encoding="utf-8", newline="\n") as out:
        while time.monotonic() < end:
            board = scatter(rng)
            if xq.in_check(board, xq.BLACK) or xq.in_check(board, xq.RED):
                continue
            hunt = Hunt(board)
            steps = next((n for n in (1, 2, 3) if by_checks(hunt, n)), 0)
            if not steps and rng.random() < .5 and hunt.wins(xq.RED, 2):                    # 第一步不將軍的兩步殺：少，但是最漂亮
                steps = 2
            elif not steps or rng.random() < (0, .8, .5, 0)[steps]:                         # 三步的最難找，時間多留給它
                continue
            key = only_move(board, steps)
            if key is None:
                continue
            row = describe(trim(board, steps, key, rng), steps, key)
            count[steps] += 1
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(dict(count))


def worth(row: dict) -> float:
    """越大越有意思：棄子、不將軍的妙手、別的將軍都不行、黑方也快贏了；一開始就吃子的比較無聊。"""
    return (2.5 * (row["gives"] > 0) + 2.0 * row["quiet"] + 1.2 * row["threat"] + .6 * min(row["checks"], 4) + 1.5 * (row["way"] in puzzles.WAYS)
            - 2.0 * row["takes"] - .25 * max(0, row["pieces"] - 11) - .8 * max(0, 7 - row["pieces"]))


def hard(row: dict) -> float:
    return 1.5 * row["quiet"] + .5 * (row["gives"] > 0) + .3 * min(row["checks"], 5) + .1 * row["wide"] + .1 * row["pieces"]


def pick(paths: list[Path]) -> None:
    rows = {row["board"]: row for path in paths for row in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if row["length"] == row["steps"] and row["way"] != "困斃"}
    print("候選", Counter(row["steps"] for row in rows.values()))
    chosen: dict[int, list[dict]] = {}
    for steps in (1, 2, 3):
        need, taken = WEEKS * puzzles.STEPS.count(steps), []
        ways, alike = Counter(), Counter()
        for row in sorted((r for r in rows.values() if r["steps"] == steps), key=lambda r: (-worth(r), r["board"])):
            look = row["way"], row["key"][1] - row["key"][0], row["moved"][0]
            if ways[row["way"]] < need * (.2 if row["way"] in puzzles.WAYS else .11) and alike[look] < 4:
                ways[row["way"]] += 1
                alike[look] += 1
                taken.append(row)
            if len(taken) == need:
                break
        if len(taken) < need:
            raise SystemExit(f"{steps} 步殺只有 {len(taken)} 題，要 {need} 題，再多找一些")
        print(steps, "步", dict(ways), "棄子", sum(r["gives"] > 0 for r in taken), "不將軍的第一步", sum(r["quiet"] for r in taken), "黑方也有殺", sum(r["threat"] for r in taken))
        chosen[steps] = sorted(taken, key=lambda r: (hard(r), r["board"]))
    lines = ['"""象棋每日殘局的題目，由 tools/xiangqi_puzzles/build.py 產生，不要手改。', "",
             "一行一題：盤面（大寫紅方，由上到下）、第一步的起點和終點、黑方最頑強的應法。每一串是一個星期幾。", '"""', "WEEK = ("]
    rng = random.Random(1)
    days = [day for steps in (1, 2, 3) for day in range(7) if puzzles.STEPS[day] == steps]
    days.sort(key=lambda day: (puzzles.STEPS[day], day == 5, day))                       # 兩步殺：星期二最簡單，星期四、六比較難
    share: dict[int, list[dict]] = {}
    for day in days:
        share[day], chosen[puzzles.STEPS[day]] = chosen[puzzles.STEPS[day]][:WEEKS], chosen[puzzles.STEPS[day]][WEEKS:]
    for day in range(7):
        rng.shuffle(share[day])
        lines.append("    (")
        for row in share[day]:
            lines.append(f'     "{" ".join([row["board"], *map(str, row["key"]), *map(str, row["reply"] or ())])}",')
        lines.append("    ),")
    OUT.write_text("\n".join([*lines, ")", ""]), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if sys.argv[1] == "find":
        find(int(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4]))
    else:
        pick([Path(name) for name in sys.argv[2:]])
