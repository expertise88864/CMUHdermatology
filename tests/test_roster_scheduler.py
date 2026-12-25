# -*- coding: utf-8 -*-
"""RF-12：自動更新重啟（SystemExit 穿出 mainloop）時 storage.flush() 必須執行。"""
import os
import subprocess
import sys
import types

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import scheduler  # noqa: E402
from cmuh_common.roster.gitsync_storage import GitSyncStorage  # noqa: E402


class _FakeRoot:
    def mainloop(self):
        raise SystemExit(0)          # 模擬 restart_self 的 sys.exit(0)


class _FakeStorage:
    def __init__(self):
        self.flushed = False

    def flush(self):
        self.flushed = True


class _FakeApp:
    def __init__(self, storage):
        self.storage = storage


def test_run_app_flushes_and_releases_on_systemexit(monkeypatch):
    released = []
    monkeypatch.setattr(scheduler, "release_single_instance",
                        lambda: released.append(1))
    st = _FakeStorage()
    app = _FakeApp(st)
    with pytest.raises(SystemExit):
        scheduler._run_app(_FakeRoot(), app)
    assert st.flushed is True                 # SystemExit 路徑仍 flush
    assert released == [1]                     # 且先釋放單例 mutex


def _has_git():
    try:
        subprocess.run(["git", "--version"], capture_output=True, check=True)
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _has_git(), reason="git 未安裝")
def test_run_app_pushes_pending_commit_on_systemexit(tmp_path, monkeypatch):
    """整合：存檔產生 pending push → SystemExit 收尾 flush → 遠端已收到 commit。"""
    remote = tmp_path / "remote.git"
    work = tmp_path / "work"
    subprocess.run(["git", "init", "--bare", str(remote)],
                   capture_output=True, check=True)
    subprocess.run(["git", "clone", str(remote), str(work)],
                   capture_output=True, check=True)
    subprocess.run(["git", "-C", str(work), "config", "user.email", "t@t"],
                   capture_output=True, check=True)
    subprocess.run(["git", "-C", str(work), "config", "user.name", "tester"],
                   capture_output=True, check=True)
    (work / "README").write_text("x", encoding="utf-8")
    subprocess.run(["git", "-C", str(work), "add", "-A"], capture_output=True, check=True)
    subprocess.run(["git", "-C", str(work), "commit", "-m", "init"],
                   capture_output=True, check=True)
    subprocess.run(["git", "-C", str(work), "push", "-u", "origin", "HEAD"],
                   capture_output=True, check=True)

    st = GitSyncStorage(str(work), pull_interval_sec=0)
    st.save_config({"r_members": [{"id": "A"}]})   # 本地 commit + 3s 去抖 timer
    monkeypatch.setattr(scheduler, "release_single_instance", lambda: None)
    app = _FakeApp(st)
    with pytest.raises(SystemExit):
        scheduler._run_app(_FakeRoot(), app)       # 收尾 flush 應立即推送
    check = tmp_path / "check"
    subprocess.run(["git", "clone", str(remote), str(check)],
                   capture_output=True, check=True)
    assert (check / "config.json").exists()


def test_default_ym_is_next_month():
    """[2026-07-13 使用者] 打開排班程式預設顯示【下個月】(7月→8月；12月→隔年1月)。"""
    import inspect
    src = inspect.getsource(scheduler.ScheduleApp.__init__)
    assert "today.month + 1" in src and "today.year + 1" in src, \
        "預設月份應為下個月(而非當月)"

    def nxt(y, m):
        return (y + 1, 1) if m == 12 else (y, m + 1)
    assert nxt(2026, 7) == (2026, 8)
    assert nxt(2026, 12) == (2027, 1)


def test_scheduler_opens_maximized():
    """[2026-07-24 使用者] 排班程式開啟直接全螢幕（最大化）。"""
    import inspect
    src = inspect.getsource(scheduler.ScheduleApp.__init__)
    assert 'state("zoomed")' in src


def _tabs(builders, idle, monkeypatch):
    app = scheduler.ScheduleApp.__new__(scheduler.ScheduleApp)
    waits = []
    app.root = types.SimpleNamespace(after=lambda _ms, call: waits.append(call))
    app._builders, app._built = builders, {"首頁": object()}
    app._containers = dict.fromkeys(builders)
    monkeypatch.setattr(scheduler, "get_idle_duration", lambda: idle[0])
    return app, waits


def test_the_other_tabs_are_built_one_by_one_while_nobody_uses_the_computer(monkeypatch):
    built, idle = [], [0.0]
    app, waits = _tabs({name: lambda _c, name=name: built.append(name) or name for name in ("首頁", "日排班", "設定")}, idle, monkeypatch)
    app._prepare_tabs()
    assert built == [] and len(waits) == 1          # 有人在用：等下一次
    idle[0] = 60.0
    waits.pop()()
    assert built == ["日排班"]
    waits.pop()()
    assert built == ["日排班", "設定"]
    waits.pop()()
    assert built == ["日排班", "設定"] and not waits     # 都建好就不再看


def test_a_tab_that_could_not_be_prepared_is_built_again_when_opened(monkeypatch):
    tries = []

    def build(_container):
        tries.append(1)
        if len(tries) == 1:
            raise OSError("讀不到")
        return "建好了"

    app, waits = _tabs({"首頁": None, "設定": build}, [60.0], monkeypatch)
    app._prepare_tabs()
    assert not waits and "設定" not in app._built
    app._ensure_built("設定")
    assert app._built["設定"] == "建好了"
