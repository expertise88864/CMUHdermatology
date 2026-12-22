# -*- coding: utf-8 -*-
"""主視窗拆成幾個檔之後，兩邊的約定要對得上。

`main_window/` 的每個類別由主程式的 `AutomationApp` 繼承；它向主視窗借用的方法只留
`...` 宣告給類型檢查看。宣告的東西若不存在，要等醫師用到那個畫面才會出錯。
"""
import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import main  # noqa: E402
from _main_sources import main_files  # noqa: E402

MIXIN_FILES = [p for p in main_files() if p.parent.name == "main_window"
               and "Mixin:" in p.read_text(encoding="utf-8")]      # 其餘是單獨的畫面元件


def _parts(path):
    """(類別名, 自己實作的方法, 只宣告、向主視窗借用的方法)"""
    cls = next(n for n in ast.parse(path.read_text(encoding="utf-8")).body
               if isinstance(n, ast.ClassDef) and n.name.endswith("Mixin"))
    own = {n.name for n in cls.body if isinstance(n, ast.FunctionDef)}
    borrowed = {n.name for block in cls.body if isinstance(block, ast.If)
                for n in block.body if isinstance(n, ast.FunctionDef)}
    return cls.name, own, borrowed


@pytest.mark.parametrize("path", MIXIN_FILES, ids=lambda p: p.stem)
def test_everything_borrowed_from_the_window_really_exists(path):
    _name, own, borrowed = _parts(path)
    assert own, "這個檔案沒有任何方法"
    missing = sorted(n for n in borrowed if not callable(getattr(main.AutomationApp, n, None)))
    assert not missing, f"主視窗沒有這些方法：{missing}"
    assert not own & borrowed, "同一個方法又宣告又實作"


def test_the_window_uses_every_mixin_and_no_method_has_two_versions():
    owner = {}
    bases = {c.__name__ for c in main.AutomationApp.__mro__}
    for path in MIXIN_FILES:
        name, own, _borrowed = _parts(path)
        assert name in bases, f"主視窗沒有繼承 {name}"
        for method in own:
            assert method not in owner, f"{method} 在 {owner[method]} 和 {name} 各有一份"
            owner[method] = name
    both = sorted(set(owner) & set(vars(main.AutomationApp)))
    assert not both, f"主程式還留著已搬走的方法，會蓋掉新檔的版本：{both}"
