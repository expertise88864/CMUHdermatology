# -*- coding: utf-8 -*-
"""HIS 熱鍵的共用狀態搬出主程式後，每個模組看到的必須是同一份。

最怕的情形：主程式按 F12 設定的是一份，操作紀錄或熱鍵流程檢查的是另一份，
看起來有搬好，實際上停不下來。
"""
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
main = pytest.importorskip("main")
from cmuh_common import his_audit, hotkey_state  # noqa: E402


@pytest.fixture(autouse=True)
def _clean():
    hotkey_state.stop_event_automation.clear()
    hotkey_state._hotkey_cancelled_threads.clear()
    yield
    hotkey_state.stop_event_automation.clear()
    hotkey_state._hotkey_cancelled_threads.clear()


def test_f12_from_the_main_program_stops_every_module():
    main.stop_event_automation.set()
    for module in (main, his_audit, hotkey_state):
        with pytest.raises(hotkey_state.SubsystemInterrupted):
            module.check_stop()
    assert main.SubsystemInterrupted is his_audit.SubsystemInterrupted, \
        "類別不同份的話，主程式的 except 接不到"


def test_cancelling_one_hotkey_thread_leaves_the_others_running():
    main._hotkey_cancelled_threads.add(threading.get_ident())
    with pytest.raises(hotkey_state.SubsystemInterrupted):
        hotkey_state._sleep_interruptible(5)
    other = []
    worker = threading.Thread(target=lambda: other.append(his_audit.check_stop()))
    worker.start()
    worker.join(5)
    assert other == [None]


def test_waiting_for_the_doctor_is_visible_and_always_cleared():
    assert hotkey_state._hotkey_awaiting_user is False
    with pytest.raises(RuntimeError), main._hotkey_awaiting_user_scope():
        with main._hotkey_awaiting_user_scope():
            pass
        assert hotkey_state._hotkey_awaiting_user is True, "內層離開不可以提早解除外層"
        raise RuntimeError
    assert hotkey_state._hotkey_awaiting_user is False
