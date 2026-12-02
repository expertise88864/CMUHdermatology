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


def test_fresh_install_keeps_its_first_save(tmp_path):
    """[外審 PR #39 第 1 輪] 新電腦:拿到新預設就算做過;之後第一次存的自訂清單不被蓋掉。"""
    rows, p = _load(tmp_path)
    assert _codes(rows) == _codes(aps.DEFAULT_DOCTOR_SETTINGS)
    assert (tmp_path / aps._DOCTORS_OVERWRITE_MARK).exists()
    mine = [{"name": "測試乙", "doc_no": "D00002", "notifications": False}]
    p.write_text(json.dumps(mine, ensure_ascii=False), encoding="utf-8")   # 使用者存檔
    rows = aps.load_doctors_settings(str(p))
    # 11/24 的「補兩位」照舊(新電腦那時不留記號),但不會整份蓋回預設
    assert rows[0] == mine[0] and "105015" not in _codes(rows)


def test_a_failed_marker_write_does_not_overwrite_later_edits(tmp_path, monkeypatch):
    """[外審 PR #39 第 1 輪] 清單寫好、記號沒寫成 → 使用者再改 → 下次啟動不可再蓋。"""
    real = aps.atomic_write_json

    def no_marker(path, data, **kw):
        if str(path).endswith(aps._DOCTORS_OVERWRITE_MARK):
            raise PermissionError("鎖住")
        return real(path, data, **kw)
    with monkeypatch.context() as m:
        m.setattr(aps, "atomic_write_json", no_marker)
        rows, p = _load(tmp_path, OLD)
    assert "105015" in _codes(rows)
    assert not (tmp_path / aps._DOCTORS_OVERWRITE_MARK).exists()
    mine = [{"name": "測試乙", "doc_no": "D00002", "notifications": False}]
    p.write_text(json.dumps(mine, ensure_ascii=False), encoding="utf-8")
    assert aps.load_doctors_settings(str(p)) == mine
    assert (tmp_path / aps._DOCTORS_OVERWRITE_MARK).exists()


def test_an_interrupted_backup_leaves_no_partial_file(tmp_path, monkeypatch):
    """[外審 PR #39 第 1 輪] 備份複製到一半失敗 → 不留半份備份、這次不覆蓋,下次重來。"""
    import shutil

    def broken_copy(src, dst, **kw):
        with open(dst, "w", encoding="utf-8") as f:
            f.write("[{")                                   # 寫了一半
        raise OSError("磁碟滿")
    with monkeypatch.context() as m:
        m.setattr(shutil, "copy2", broken_copy)
        rows, p = _load(tmp_path, OLD)
    assert rows == OLD and json.loads(p.read_text(encoding="utf-8")) == OLD
    assert not (tmp_path / aps._DOCTORS_OVERWRITE_BACKUP).exists()
    assert [f.name for f in tmp_path.glob("doctors*")] == ["doctors.json"]
    rows, _p = _load(tmp_path)
    assert "105015" in _codes(rows)
    backup = tmp_path / aps._DOCTORS_OVERWRITE_BACKUP
    assert json.loads(backup.read_text(encoding="utf-8")) == OLD


def test_a_pre_transaction_backup_is_left_alone(tmp_path):
    p = tmp_path / "doctors.json.rollback.bak"
    raw = json.dumps(OLD)
    p.write_text(raw, encoding="utf-8")
    assert _codes(aps.load_doctors_settings(str(p))) == ["D00001", "D15645"]
    assert p.read_text(encoding="utf-8") == raw


def test_backup_unreadable_defers_the_overwrite(tmp_path, monkeypatch):
    """[外審 PR #39 第 2 輪] 有備份但這次讀不到 → 不確定做過沒,不動清單也不留記號。"""
    p = tmp_path / "doctors.json"
    p.write_text(json.dumps(OLD), encoding="utf-8")
    (tmp_path / aps._DOCTORS_OVERWRITE_BACKUP).write_text(json.dumps(OLD), encoding="utf-8")
    real = aps.load_json_list_ex

    def flaky(path, *a, **k):
        if str(path).endswith(aps._DOCTORS_OVERWRITE_BACKUP):
            return [], "error"
        return real(path, *a, **k)
    monkeypatch.setattr(aps, "load_json_list_ex", flaky)
    rows = aps.load_doctors_settings(str(p))
    assert rows[:2] == OLD and "105015" not in _codes(rows)     # 11/24 補兩位照舊
    assert not (tmp_path / aps._DOCTORS_OVERWRITE_MARK).exists()


def test_the_settings_save_carries_the_marker(tmp_path, monkeypatch):
    """[外審 PR #39 第 2 輪] 設定頁存檔把記號跟清單同一筆交易寫 → 存過的清單不會再被蓋。"""
    monkeypatch.setattr(aps, "get_conf_path", lambda name: str(tmp_path / name))
    path, payload = aps.doctors_overwrite_done_write()
    assert path == str(tmp_path / aps._DOCTORS_OVERWRITE_MARK)
    mine = [{"name": "測試乙", "doc_no": "D00002", "notifications": False}]
    from cmuh_common.atomic_io import atomic_write_json_multi
    atomic_write_json_multi([(str(tmp_path / "doctors.json"), mine), (path, payload)])
    rows = aps.load_doctors_settings(str(tmp_path / "doctors.json"))
    assert rows[0] == mine[0] and "105015" not in _codes(rows)


def test_main_save_includes_the_marker():
    src = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"),
               encoding="utf-8").read()
    body = src[src.index("    def save_all_settings(self):"):]
    body = body[:body.index("_atomic_write_json_multi(_pending_writes)")]
    assert "_pending_writes.append(_doctors_overwrite_done_write())" in body
