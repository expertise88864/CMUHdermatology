# -*- coding: utf-8 -*-
"""[2026-12-02 使用者] 門診醫師代號設定:預設多 105015 張育瑞,並直接覆蓋到全部電腦
(每台一次;止掛提醒勾選依代號保留;原檔另存備查)。匿名測試列、暫存資料夾。"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common import app_settings as aps  # noqa: E402

OLD = [{"name": "測試甲", "doc_no": "D00001", "notifications": True},
       {"name": "吳伯元", "doc_no": "D15645", "notifications": True}]


def _load(tmp_path, rows=None):
    p = tmp_path / "doctors.json"
    if rows is not None:
        p.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return aps.load_doctors_settings(str(p)), p


def _codes(rows):
    return [r["doc_no"] for r in rows]


def test_default_has_the_new_doctor():
    assert {"name": "張育瑞", "doc_no": "105015", "notifications": False} \
        in aps.DEFAULT_DOCTOR_SETTINGS


def test_every_computer_is_overwritten_once(tmp_path):
    rows, p = _load(tmp_path, OLD)
    assert _codes(rows) == _codes(aps.DEFAULT_DOCTOR_SETTINGS)
    assert "D00001" not in _codes(rows) and "105015" in _codes(rows)
    assert json.loads(p.read_text(encoding="utf-8")) == rows
    # 止掛提醒依代號保留(吳伯元原本有勾)
    assert next(r for r in rows if r["doc_no"] == "D15645")["notifications"] is True
    backup = tmp_path / aps._DOCTORS_OVERWRITE_BACKUP
    assert json.loads(backup.read_text(encoding="utf-8")) == OLD
    assert (tmp_path / aps._DOCTORS_OVERWRITE_MARK).exists()


def test_later_edits_are_kept(tmp_path):
    _load(tmp_path, OLD)
    mine = [{"name": "張育瑞", "doc_no": "105015", "notifications": True}]
    rows, _p = _load(tmp_path, mine)
    assert rows == mine


def test_unreadable_file_is_not_overwritten(tmp_path, monkeypatch):
    p = tmp_path / "doctors.json"
    p.write_text(json.dumps(OLD), encoding="utf-8")
    monkeypatch.setattr(aps, "load_json_list_ex",
                        lambda *a: (list(aps.DEFAULT_DOCTOR_SETTINGS), "error"))
    aps.load_doctors_settings(str(p))
    assert json.loads(p.read_text(encoding="utf-8")) == OLD
    assert not (tmp_path / aps._DOCTORS_OVERWRITE_MARK).exists()


def test_a_denied_write_retries_next_start(tmp_path, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(aps, "atomic_write_json",
                  lambda *a, **k: (_ for _ in ()).throw(PermissionError("鎖住")))
        rows, p = _load(tmp_path, OLD)
    assert "105015" in _codes(rows)                       # 這次照樣用新清單
    assert json.loads(p.read_text(encoding="utf-8")) == OLD
    assert not (tmp_path / aps._DOCTORS_OVERWRITE_MARK).exists()
    rows, p = _load(tmp_path)
    assert json.loads(p.read_text(encoding="utf-8")) == rows and "105015" in _codes(rows)


def test_fresh_install_gets_the_defaults_without_a_mark(tmp_path):
    rows, _p = _load(tmp_path)
    assert _codes(rows) == _codes(aps.DEFAULT_DOCTOR_SETTINGS)
    assert not (tmp_path / aps._DOCTORS_OVERWRITE_MARK).exists()


def test_a_pre_transaction_backup_is_left_alone(tmp_path):
    p = tmp_path / "doctors.json.rollback.bak"
    raw = json.dumps(OLD)
    p.write_text(raw, encoding="utf-8")
    assert _codes(aps.load_doctors_settings(str(p))) == ["D00001", "D15645"]
    assert p.read_text(encoding="utf-8") == raw
