"""常常更新的檔案先放記憶體、合併寫（使用者 2026-12-28「速度」）。"""
import json
import os
import threading

import pytest

from cmuh_common import merged_json
from cmuh_common.merged_json import MergedJson


@pytest.fixture
def writes(monkeypatch):
    """數真正寫了幾次；計時器不自己跑，由測試決定什麼時候到。"""
    done, real = [], merged_json.atomic_write_json
    monkeypatch.setattr(merged_json, "atomic_write_json", lambda path, data, **k: (done.append(path), real(path, data, **k)))
    monkeypatch.setattr(threading.Timer, "start", lambda self: None)
    return done


def _on_disk(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_many_changes_become_one_write(tmp_path, writes):
    file = MergedJson(str(tmp_path / "a.json"), dict)
    for number in range(50):
        file.put({"次": number})
        assert file.read() == {"次": number} and not writes
    file._due()
    assert len(writes) == 1 and _on_disk(tmp_path / "a.json") == {"次": 49}
    file.flush()
    assert len(writes) == 1                                         # 沒有改就不寫


def test_a_file_changed_by_someone_else_is_read_again(tmp_path, writes):
    path = tmp_path / "a.json"
    file = MergedJson(str(path), list)
    assert file.read() == []
    path.write_text("[1, 2]", encoding="utf-8")                     # 例如從備份還原
    assert file.read() == [1, 2]
    path.write_text("[1, 2, ", encoding="utf-8")
    os.utime(path, (1, 1))
    assert file.read() == []


def test_unreadable_is_not_the_same_as_missing(tmp_path, writes, monkeypatch):
    file = MergedJson(str(tmp_path / "a.json"), dict)
    monkeypatch.setattr(merged_json, "safe_load_json_ex", lambda *a, **k: (None, "error"))
    with pytest.raises(OSError):
        file.read()


def test_a_failed_write_is_kept_and_tried_again(tmp_path, writes, monkeypatch):
    file = MergedJson(str(tmp_path / "a.json"), dict)

    def full(*_a, **_k):
        raise OSError(28, "磁碟滿了")
    with monkeypatch.context() as m:
        m.setattr(merged_json, "atomic_write_json", full)
        file.put({"有": 1})
        assert file.flush() is False and file.failing and file._timer is not None
        with pytest.raises(OSError):
            file.put({"有": 2}, now=True)                          # 使用者正在等的：恢復原狀，讓他知道
        assert file.read() == {"有": 1}
    assert file.flush() and not file.failing and _on_disk(tmp_path / "a.json") == {"有": 1}


def test_a_change_during_the_write_is_not_lost(tmp_path, monkeypatch):
    monkeypatch.setattr(threading.Timer, "start", lambda self: None)
    file, real = MergedJson(str(tmp_path / "a.json"), dict), merged_json.atomic_write_json

    def slow(path, data, **k):
        if data == {"第": 1}:
            file.put({"第": 2})
        real(path, data, **k)
    monkeypatch.setattr(merged_json, "atomic_write_json", slow)
    file.put({"第": 1})
    file.flush()
    assert file.read() == {"第": 2}
    file.flush()
    assert _on_disk(tmp_path / "a.json") == {"第": 2}


def test_closing_waits_for_a_file_that_is_locked_for_a_moment(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(threading.Timer, "start", lambda self: None)
    monkeypatch.setattr(merged_json, "_files", {})
    real, tries = merged_json.atomic_write_json, []

    def locked(path, data, **k):
        tries.append(path)
        if len(tries) < 3:
            raise PermissionError(13, "防毒正在掃描")
        real(path, data, **k)
    monkeypatch.setattr(merged_json, "atomic_write_json", locked)
    file = merged_json.merged(str(tmp_path / "a.json"), dict)
    file.put({"有": 1})
    assert merged_json.flush_all() == [] and _on_disk(tmp_path / "a.json") == {"有": 1}
    tries[:] = []
    file.put({"有": 2})
    assert merged_json.flush_all(0) == ["a.json"] and "a.json" in caplog.text       # 等不到：留下紀錄，不能關不掉


def test_closing_the_program_writes_everything(tmp_path, writes):
    for name in "ab":
        merged_json.merged(str(tmp_path / name), dict).put({name: 1})
    merged_json.flush_all()
    assert _on_disk(tmp_path / "a") == {"a": 1} and _on_disk(tmp_path / "b") == {"b": 1}
    assert merged_json.merged(str(tmp_path / "a"), dict) is merged_json.merged(str(tmp_path / "a"), dict)
