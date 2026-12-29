"""手寫的診斷碼還對不對：換官方年度清單、加病名之後都要看。

    python tools/diagnosis_codes/check.py

一次列出三種問題，不必開程式才知道（少一個代碼，判讀就整個開不起來，而且一次只說一個）：
1. 官方清單裡已經沒有的代碼，或被分得更細、不能再直接用的。
2. 同一個病名在不同的表寫了對不上的代碼。先寫的那張表算數，後面那張改了也沒有作用。
3. 寫了卻不會有作用的說法（在不認的清單裡）。
`tests/test_diagnosis_lookup_2026_12_28.py` 每次都會跑：第 1 種一個都不能有，第 2 種不能比 `agreed.txt` 多。
"""
from __future__ import annotations

import ast
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "src"
AGREED = HERE / "agreed.txt"                    # 已經知道、還沒逐條確認的不一致
_CODE = re.compile(r"(?<![A-Za-z0-9.])[A-Z]\d[0-9A-Z](?:\.[0-9A-Z]{1,4})?(?![A-Za-z0-9])")
_NOT_CODES = frozenset(("B12", "E0Z", "T2D", "C3G"))   # 維生素 B12、程式裡比大小用的字、第二型糖尿病、C3 腎絲球病變


class Written(NamedTuple):
    table: str
    name: str
    codes: tuple[str, ...]


def _texts(tree: ast.Module) -> Iterator[ast.Constant]:
    """程式裡的字串，不含說明文字。"""
    notes = {id(node.body[0].value) for node in ast.walk(tree)
             if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body and isinstance(node.body[0], ast.Expr)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in notes:
            yield node


def tables() -> list[Written]:
    """每張手寫的表：說法和代碼。"""
    from dxcodes import catalog, general, names, notes, shorthand
    found = [Written("names.NAMES", name, (code,)) for code, said in names.rows() for name in said]
    found += [Written("names.MANY", name, tuple(codes.split())) for name, codes in names.many().items()]
    found += [Written("catalog.SHORT", name, tuple(codes)) for name, codes in catalog.SHORT.items()]
    found += [Written("catalog.SURE", name, (code,)) for name, code in catalog.SURE.items()]
    found += [Written("notes._IN_NOTES", name, (code,)) for name, code in notes._IN_NOTES.items()]
    for table, rows in (("catalog.ALIASES", catalog.ALIASES), ("general.ALIASES", general.ALIASES), ("general.MEANS", general.MEANS)):
        found += [Written(table, name, tuple(prefixes.split())) for prefixes, said in rows.items() for name in said.split("、")]
    return found + [Written(f"shorthand.{which}", name, tuple(codes)) for which, rows in shorthand.BY_SPECIALTY.items() for name, codes in rows.items()]


def missing(codes: list[str]) -> list[str]:
    """官方清單（`codes`）裡沒有的，和要直接用卻已經分得更細的。"""
    whole = set(codes)
    starts = {code[:size] for code in codes for size in range(3, len(code))}
    wrong = []
    for file in sorted((SOURCE / "dxcodes").glob("*.py")):
        if file.name.startswith("packed"):
            continue
        for text in _texts(ast.parse(file.read_text(encoding="utf-8"))):
            wrong += [f"{file.name}:{text.lineno} {one[0]} 官方清單沒有" for one in _CODE.finditer(text.value) if one[0] not in whole and one[0] not in starts and one[0] not in _NOT_CODES]
    exact = ("names.NAMES", "names.MANY", "catalog.SHORT", "catalog.SURE", "notes._IN_NOTES", "shorthand")
    return wrong + [f"{one.table}「{one.name}」{code} 已經分得更細，要改成其中一個" for one in tables() if one.table.startswith(exact) for code in one.codes if code not in whole and code in starts]


def disagreeing() -> list[str]:
    """同一個說法，兩張表的代碼對不上。縮寫本來就照科別有不同意思，不比。"""
    from dxcodes import words
    together: dict[str, list[Written]] = {}
    for one in tables():
        if one.table.startswith("shorthand"):
            continue
        together.setdefault(words.clean(one.name) if not one.name.isascii() else words.latin(one.name).strip(), []).append(one)

    def fits(first: Written, second: Written) -> bool:
        return any(a.startswith(b) or b.startswith(a) for a in first.codes for b in second.codes)
    return sorted(f"{name}: " + "、".join(f"{one.table}={'/'.join(one.codes)}" for one in rows) for name, rows in together.items()
                  if any(not fits(one, other) for n, one in enumerate(rows) for other in rows[n + 1:]))


def useless() -> list[str]:
    """寫在表裡、讀病歷和快查卻都不會認的說法。"""
    from dxcodes import notes, words
    return sorted({f"{one.table}「{one.name}」" for one in tables() if one.table in ("names.NAMES", "names.MANY") and words.latin(one.name).strip() in notes._NEVER})


def main() -> int:
    sys.path.insert(0, str(SOURCE))
    from dxcodes import packed, tables as reading
    gone = missing(list(reading.unpack(packed.DATA)[0][0]))
    apart = disagreeing()
    agreed = set(AGREED.read_text(encoding="utf-8").splitlines())
    print(f"官方清單沒有或分得更細：{len(gone)}", *gone, sep="\n  ")
    print(f"兩張表對不上：{len(apart)}，其中新的：", *(one for one in apart if one not in agreed), sep="\n  ")
    print("寫了不會有作用：", *useless(), sep="\n  ")
    if "--agree" in sys.argv:
        AGREED.write_text("\n".join(apart) + "\n", encoding="utf-8", newline="\n")
    return bool(gone or set(apart) - agreed)


if __name__ == "__main__":
    raise SystemExit(main())
