"""按鈕的小圖算過就存著，下次啟動直接用（使用者 2026-12-28「速度」）。"""
import json

import pytest

from cmuh_common import ui_widgets
from cmuh_common.ui_widgets import _Drawn


@pytest.fixture
def file(tmp_path, monkeypatch):
    monkeypatch.setattr(ui_widgets, "get_conf_path", lambda name: str(tmp_path / name))
    return tmp_path / _Drawn.FILE


def _draw(factor=1.0, pictures=(b"one", b"two")):
    """畫這幾張，回傳（拿到的, 真的算了幾張）。"""
    drawn, painted = _Drawn(factor), []
    got = [drawn.next(lambda one=one: painted.append(one) or one) for one in pictures]
    drawn.save()
    return got, len(painted)


def test_the_second_start_paints_nothing(file):
    assert _draw() == ([b"one", b"two"], 2)
    assert _draw() == ([b"one", b"two"], 0)
    assert _draw(1.25) == ([b"one", b"two"], 2)                     # 換了縮放：重算


@pytest.mark.parametrize("broken", ["", "[1]", '{"mark": 1}', None])
def test_a_damaged_file_is_painted_again(file, broken):
    _draw()
    if broken is None:                                              # 內容被改過一點
        saved = json.loads(file.read_text(encoding="utf-8"))
        saved["pictures"][0] = "eHh4"
        broken = json.dumps(saved)
    file.write_text(broken, encoding="utf-8")
    assert _draw() == ([b"one", b"two"], 2)
    assert _draw() == ([b"one", b"two"], 0)


def test_a_file_that_cannot_be_saved_changes_nothing(file, monkeypatch):
    def locked(*_a, **_k):
        raise PermissionError("被鎖住")
    monkeypatch.setattr(ui_widgets, "atomic_write_json", locked)
    assert _draw() == ([b"one", b"two"], 2) and not file.exists()
