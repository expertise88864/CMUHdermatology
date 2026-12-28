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


def _locked(monkeypatch, *names):
    real = merged_json.atomic_write_json

    def write(path, data, **k):
        if os.path.basename(path) in names:
            raise PermissionError(13, "被鎖住")
        real(path, data, **k)
    monkeypatch.setattr(merged_json, "atomic_write_json", write)


def test_what_could_not_be_written_is_there_next_time(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(threading.Timer, "start", lambda self: None)
    monkeypatch.setattr(merged_json, "_files", {})
    path = str(tmp_path / "a.json")
    file = merged_json.merged(path, dict)
    file.put({"有": 1})
    assert merged_json.flush_all() == []
    file.put({"有": 2})
    with monkeypatch.context() as one:
        _locked(one, "a.json")
        assert merged_json.flush_all(0) == [] and "a.json" in caplog.text
    assert _on_disk(tmp_path / "a.json") == {"有": 1}
    again = MergedJson(path, dict)                      # 下次開啟
    assert again.read() == {"有": 2} and again.flush() and _on_disk(tmp_path / "a.json") == {"有": 2} and not os.path.exists(path + ".late")
    assert MergedJson(path, dict).read() == {"有": 2}


def test_a_file_changed_after_closing_wins(tmp_path, monkeypatch):
    monkeypatch.setattr(threading.Timer, "start", lambda self: None)
    path = tmp_path / "a.json"
    (tmp_path / "a.json.late").write_text('{"舊": 1}', encoding="utf-8")
    os.utime(tmp_path / "a.json.late", (1000, 1000))
    path.write_text('{"還原": 1}', encoding="utf-8")
    assert MergedJson(str(path), dict).read() == {"還原": 1} and not (tmp_path / "a.json.late").exists()


def test_a_kept_file_that_cannot_be_read_now_is_not_lost(tmp_path, monkeypatch):
    """拿舊的原檔去改再存，會把另存的那一份蓋掉：寧可先說讀不到。"""
    monkeypatch.setattr(threading.Timer, "start", lambda self: None)
    path, real = tmp_path / "a.json", merged_json.safe_load_json_ex
    path.write_text('{"舊": 1}', encoding="utf-8")
    (tmp_path / "a.json.late").write_text('{"新": 1}', encoding="utf-8")
    file = MergedJson(str(path), dict)
    with monkeypatch.context() as one:
        one.setattr(merged_json, "safe_load_json_ex", lambda name, **k: (None, "error") if name.endswith(".late") else real(name, **k))
        for _again in range(2):
            with pytest.raises(OSError, match="late"):
                file.read()
    assert file.read() == {"新": 1} and file.flush() and _on_disk(path) == {"新": 1} and not (tmp_path / "a.json.late").exists()


def test_the_lights_of_today_come_back_from_the_kept_file(tmp_path, monkeypatch):
    from main_window import clinic_tab
    monkeypatch.setattr(merged_json, "_files", {})
    monkeypatch.setattr(clinic_tab, "get_conf_path", lambda name: str(tmp_path / name))
    name = clinic_tab.CLINIC_DYNAMIC_STATE_FILENAME
    today = clinic_tab.clinic_dynamic_today_str()
    (tmp_path / f"{name}.late").write_text(json.dumps({"date": today, "states": {"101_1": {"now": 7}}}), encoding="utf-8")
    page = clinic_tab.ClinicTabMixin.__new__(clinic_tab.ClinicTabMixin)
    assert page._load_clinic_dynamic_state_cache() == {"101_1": {"now": 7}}


def test_the_lights_of_this_morning_are_not_overwritten_when_they_could_not_be_read(tmp_path, monkeypatch):
    from main_window import clinic_tab
    monkeypatch.setattr(threading.Timer, "start", lambda self: None)
    monkeypatch.setattr(merged_json, "_files", {})
    monkeypatch.setattr(clinic_tab, "get_conf_path", lambda name: str(tmp_path / name))
    name, real = clinic_tab.CLINIC_DYNAMIC_STATE_FILENAME, merged_json.safe_load_json_ex
    late = tmp_path / f"{name}.late"
    late.write_text(json.dumps({"date": clinic_tab.clinic_dynamic_today_str(), "states": {"101_1": {"now": 7}, "102_1": {"now": 3}, "103_1": {"now": 5, "room": "103"}}}), encoding="utf-8")
    monkeypatch.setattr(clinic_tab, "matching_state_keys", lambda states, room, *_more: [key for key in states if key.startswith(room)])
    page = clinic_tab.ClinicTabMixin.__new__(clinic_tab.ClinicTabMixin)
    page._clinic_dynamic_state_lock = threading.Lock()
    with monkeypatch.context() as one:
        one.setattr(merged_json, "safe_load_json_ex", lambda path, **k: (None, "error") if path.endswith(".late") else real(path, **k))
        page._clinic_dynamic_state_cache = page._load_clinic_dynamic_state_cache()
        page._clinic_dynamic_state_cache["101_1"] = {"now": 9}
        page._write_clinic_dynamic_state_cache()
        page._clear_clinic_dynamic_state("103")             # 還沒讀到的時候清掉的：接回來以後也不要
        assert merged_json.flush_all(0) == [] and late.exists() and not (tmp_path / name).exists()
    page._finish_clinic_lights()                            # 關閉以前沒有別的更新
    assert merged_json.flush_all(0) == [] and not late.exists()
    assert _on_disk(tmp_path / name)["states"] == {"101_1": {"now": 9}, "102_1": {"now": 3}} == page._clinic_dynamic_state_cache


def test_a_room_cleared_while_the_lights_stay_unreadable_does_not_come_back(tmp_path, monkeypatch):
    from main_window import clinic_tab
    monkeypatch.setattr(threading.Timer, "start", lambda self: None)
    monkeypatch.setattr(clinic_tab, "get_conf_path", lambda name: str(tmp_path / name))
    monkeypatch.setattr(clinic_tab, "matching_state_keys", lambda states, room, *_more: [key for key in states if key.startswith(room)])
    name, today, real = clinic_tab.CLINIC_DYNAMIC_STATE_FILENAME, clinic_tab.clinic_dynamic_today_str(), merged_json.safe_load_json_ex
    (tmp_path / name).write_text(json.dumps({"date": today, "states": {"101_1": {"now": 7}, "102_1": {"now": 3}}}), encoding="utf-8")

    def opened():
        monkeypatch.setattr(merged_json, "_files", {})
        page = clinic_tab.ClinicTabMixin.__new__(clinic_tab.ClinicTabMixin)
        page._clinic_dynamic_state_lock = threading.Lock()
        page._clinic_dynamic_state_cache = page._load_clinic_dynamic_state_cache()
        return page
    for cleared, light in (("101", {"103_1": {"now": 1}}), ("103", {"104_1": {"now": 2}})):        # 連續兩次開啟都讀不到
        with monkeypatch.context() as one:
            one.setattr(merged_json, "safe_load_json_ex", lambda path, **k: (None, "error") if path.endswith(name) else real(path, **k))
            page = opened()
            page._clear_clinic_dynamic_state(cleared)
            page._clinic_dynamic_state_cache.update(light)
            page._finish_clinic_lights()
            assert merged_json.flush_all(0) == []
    assert len(list(tmp_path.glob("*.since-*"))) == 2
    page = opened()
    assert page._clinic_dynamic_state_cache == {"102_1": {"now": 3}, "104_1": {"now": 2}}
    page._clinic_dynamic_state_cache["104_1"] = {"now": 5}
    page._write_clinic_dynamic_state_cache()                # 還沒寫進磁碟就當掉：另外存的都還在
    assert opened()._clinic_dynamic_state_cache == {"102_1": {"now": 3}, "104_1": {"now": 2}}
    page = opened()
    page._clinic_dynamic_state_cache["104_1"] = {"now": 5}
    page._write_clinic_dynamic_state_cache()
    assert merged_json.flush_all(0) == []
    assert opened()._clinic_dynamic_state_cache == {"102_1": {"now": 3}, "104_1": {"now": 5}} and not list(tmp_path.glob("*.since-*"))


@pytest.mark.parametrize("wrong", ["[]", "壞掉", '{"date": "TODAY", "cleared": [], "states": {}}', '{"date": "TODAY", "at": 9, "cleared": [1], "states": {}}'])
def test_a_strange_file_beside_the_lights_does_not_stop_the_start(tmp_path, monkeypatch, wrong):
    from main_window import clinic_tab
    monkeypatch.setattr(merged_json, "_files", {})
    monkeypatch.setattr(clinic_tab, "get_conf_path", lambda name: str(tmp_path / name))
    name, today = clinic_tab.CLINIC_DYNAMIC_STATE_FILENAME, clinic_tab.clinic_dynamic_today_str()
    (tmp_path / name).write_text(json.dumps({"date": today, "states": {"102_1": {"now": 3}}}), encoding="utf-8")
    (tmp_path / f"{name}.since-1").write_text(wrong.replace("TODAY", today), encoding="utf-8")
    page = clinic_tab.ClinicTabMixin.__new__(clinic_tab.ClinicTabMixin)
    assert page._load_clinic_dynamic_state_cache() == {"102_1": {"now": 3}}


def test_a_full_disk_does_not_stop_the_program_from_closing(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(threading.Timer, "start", lambda self: None)
    monkeypatch.setattr(merged_json, "_files", {})
    _locked(monkeypatch, "a.json", "a.json.late")
    merged_json.merged(str(tmp_path / "a.json"), dict).put({"有": 1})
    assert merged_json.flush_all(0) == ["a.json"] and "沒有存到" in caplog.text


def test_closing_the_program_writes_everything(tmp_path, writes):
    for name in "ab":
        merged_json.merged(str(tmp_path / name), dict).put({name: 1})
    merged_json.flush_all()
    assert _on_disk(tmp_path / "a") == {"a": 1} and _on_disk(tmp_path / "b") == {"b": 1}
    assert merged_json.merged(str(tmp_path / "a"), dict) is merged_json.merged(str(tmp_path / "a"), dict)
