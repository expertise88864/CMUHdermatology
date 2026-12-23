"""分層的相依方向（README「分層與相依方向」）：函式庫不匯入進入點，領域邏輯不碰畫面、Win32 與網路。"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"
ENTRY_POINTS = {path.stem for path in SRC.glob("*.py")} - {"bootstrap_recovery"}         # 復原程式只用標準庫，誰都可以用
LIBRARIES = [path for path in SRC.rglob("*.py") if path.parent != SRC]
OUTSIDE = {"tkinter", "ctypes", "win32api", "win32con", "win32gui", "win32process", "win32ui", "pyautogui", "keyboard",
           "requests", "urllib3", "selenium", "smtplib", "imaplib", "socket"}
SCREENS = {"window.py", "result_list.py", "details.py", "side.py", "body_map.py"}          # 診斷碼快查的畫面
DOMAIN = [
    *(SRC / "cmuh_common" / name for name in ("uvb_dose.py", "threshold_policy.py", "clinic_state.py", "reg52_parse.py", "shuttle.py")),
    *(SRC / "cmuh_common" / "roster").glob("*.py"),
    *(path for path in (SRC / "dxcodes").glob("*.py") if path.name not in SCREENS),
]


def _imported(path: Path) -> set[str]:
    """這個檔案匯入的最上層套件，寫在函式裡的也算。"""
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    return names


def test_libraries_never_import_an_entry_point():
    assert "main" in ENTRY_POINTS and len(LIBRARIES) > 200
    assert {str(path.relative_to(SRC)): sorted(found) for path in LIBRARIES if (found := _imported(path) & ENTRY_POINTS)} == {}


@pytest.mark.parametrize("path", DOMAIN, ids=lambda path: path.name)
def test_domain_logic_stays_away_from_screens_windows_and_the_network(path):
    assert _imported(path) & OUTSIDE == set()
