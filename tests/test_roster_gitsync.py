# -*- coding: utf-8 -*-
"""GitSyncStorage：以本地 git（bare remote + clone）驗證 pull/commit/push 與退化。"""
import os
import subprocess
import sys
import threading

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from cmuh_common.roster.gitsync_storage import GitSyncStorage  # noqa: E402


def _has_git() -> bool:
    try:
        subprocess.run(["git", "--version"], capture_output=True, check=True)
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _has_git(), reason="git 未安裝")


@pytest.fixture(autouse=True)
def manual_push_timers(monkeypatch):
    """本檔手動驅動同步；不要讓建構時的 3 秒 timer 搶先改掉測試前提。

    pull_interval_sec=0 只停週期 pull，不停 startup/debounce push。
    真實背景 timer 的整合覆蓋另在 test_roster_p2_batch_2026_08_19.py
    與 test_roster_gitsync_uncommitted_2026_08_22.py，這裡不改其行為。
    """
    timers = []

    class ManualTimer:
        def __init__(self, interval, function, args=None, kwargs=None):
            self.interval = interval
            self.function = function
            self.args = args or ()
            self.kwargs = kwargs or {}
            self.daemon = False
            self.started = False
            self.cancelled = False
            self.fired = False
            timers.append(self)

        def start(self):
            self.started = True

        def cancel(self):
            self.cancelled = True

        def fire(self):
            if self.started and not self.cancelled and not self.fired:
                self.fired = True
                self.function(*self.args, **self.kwargs)

    monkeypatch.setattr(threading, "Timer", ManualTimer)
    # [2026-12-22] 週期 pull 執行緒要跟著測試結束:留著的話,之後每隔一段時間會在
    #   別的測試裡跑 git(PR #80 的 CI:test_process_launch 錄到這裡的 git 呼叫)。
    stores = []
    real_init = GitSyncStorage.__init__

    def tracked_init(self, *args, **kwargs):
        stores.append(self)
        real_init(self, *args, **kwargs)

    monkeypatch.setattr(GitSyncStorage, "__init__", tracked_init)
    yield timers
    for timer in timers:
        timer.cancel()
    for store in stores:
        thread = getattr(store, "_pull_thread", None)
        if thread is not None:
            store._stop_background_sync()
            thread.join(timeout=60)
            assert not thread.is_alive(), "週期 pull 執行緒沒有停下來"


def _git(d, *args):
    return subprocess.run(["git", "-C", str(d), *args],
                          capture_output=True, text=True, check=True)


def _init_repo_with_remote(tmp_path):
    remote = tmp_path / "remote.git"
    work = tmp_path / "work"
    subprocess.run(["git", "init", "--bare", str(remote)],
                   capture_output=True, check=True)
    subprocess.run(["git", "clone", str(remote), str(work)],
                   capture_output=True, check=True)
    _git(work, "config", "user.email", "t@t")
    _git(work, "config", "user.name", "tester")
    (work / "README").write_text("roster", encoding="utf-8")
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "init")
    _git(work, "push", "-u", "origin", "HEAD")
    return remote, work


def test_non_git_dir_degrades_to_plain(tmp_path):
    st = GitSyncStorage(str(tmp_path / "roster"))
    st.save_config({"r_members": [{"id": "A"}]})
    assert st.load_config()["r_members"] == [{"id": "A"}]
    assert st._git_ok is False                      # 沒有 .git → 純 storage


def test_save_commits_and_flush_pushes(tmp_path):
    remote, work = _init_repo_with_remote(tmp_path)
    st = GitSyncStorage(str(work))
    st.save_config({"r_members": [{"id": "A"}]})
    log = _git(work, "log", "--oneline").stdout
    assert "roster sync" in log                     # 存檔即本地 commit
    st.flush()                                       # 立即 push
    check = tmp_path / "check"
    subprocess.run(["git", "clone", str(remote), str(check)],
                   capture_output=True, check=True)
    assert (check / "config.json").exists()          # 遠端已有推上去的 config


def test_pull_on_init_gets_remote_changes(tmp_path):
    remote, work = _init_repo_with_remote(tmp_path)
    other = tmp_path / "other"
    subprocess.run(["git", "clone", str(remote), str(other)],
                   capture_output=True, check=True)
    _git(other, "config", "user.email", "o@o")
    _git(other, "config", "user.name", "other")
    (other / "config.json").write_text(
        '{"r_members":[{"id":"Z"}],"schema_version":1}', encoding="utf-8")
    _git(other, "add", "-A")
    _git(other, "commit", "-m", "from other")
    _git(other, "push")
    # 開檔即 pull → 應拿到另一台推的 config
    st = GitSyncStorage(str(work))
    assert st.load_config()["r_members"] == [{"id": "Z"}]


def test_push_without_upstream(tmp_path):
    """git init + add remote 但未 set-upstream → 仍能 push（origin HEAD）。"""
    remote = tmp_path / "remote.git"
    work = tmp_path / "work"
    subprocess.run(["git", "init", "--bare", str(remote)],
                   capture_output=True, check=True)
    subprocess.run(["git", "init", str(work)], capture_output=True, check=True)
    _git(work, "config", "user.email", "t@t")
    _git(work, "config", "user.name", "tester")
    _git(work, "remote", "add", "origin", str(remote))    # 未 push -u
    st = GitSyncStorage(str(work))
    st.save_config({"r_members": [{"id": "A"}]})
    st.flush()
    check = tmp_path / "check"
    subprocess.run(["git", "clone", str(remote), str(check)],
                   capture_output=True, check=True)
    assert (check / "config.json").exists()


def test_commit_failure_prevents_push(tmp_path, monkeypatch):
    """commit 真失敗（如未設 identity）→ 不排 push、且被記錄，不靜默略過。"""
    _remote, work = _init_repo_with_remote(tmp_path)
    st = GitSyncStorage(str(work))
    real_git = st._git

    def fake_git(*args, **kw):
        if args and args[0] == "commit":
            return subprocess.CompletedProcess(
                args, 128, "", "Please tell me who you are")
        if args and args[0] == "push":
            pytest.fail("commit 失敗後不應 push")
        return real_git(*args, **kw)
    monkeypatch.setattr(st, "_git", fake_git)
    st.save_config({"r_members": [{"id": "X"}]})           # commit 假裝失敗
    assert st.load_config()["r_members"] == [{"id": "X"}]   # 本機存檔仍成功


def test_offline_push_failure_is_non_fatal(tmp_path):
    """遠端不存在（離線）→ push 失敗只警告，存檔/讀取仍正常。"""
    work = tmp_path / "work"
    subprocess.run(["git", "init", str(work)], capture_output=True, check=True)
    _git(work, "config", "user.email", "t@t")
    _git(work, "config", "user.name", "tester")
    st = GitSyncStorage(str(work))                   # 無 remote
    st.save_config({"r_members": [{"id": "A"}]})     # commit ok
    st.flush()                                        # push 失敗但不拋
    assert st.load_config()["r_members"] == [{"id": "A"}]


# ── RF-01/06/07/13 回歸測試 ───────────────────────────────────────────────
def _two_clones(tmp_path):
    """建 bare remote + 兩個設好 identity 的工作 clone（含一個初始 commit）。"""
    remote = tmp_path / "remote.git"
    a = tmp_path / "work_a"
    b = tmp_path / "work_b"
    subprocess.run(["git", "init", "--bare", str(remote)],
                   capture_output=True, check=True)
    subprocess.run(["git", "clone", str(remote), str(a)],
                   capture_output=True, check=True)
    _git(a, "config", "user.email", "a@a")
    _git(a, "config", "user.name", "aaa")
    (a / "README").write_text("roster", encoding="utf-8")
    # 已初始化的共享 repo：.gitignore 早已被 commit（後續 clone 皆取得追蹤版本，
    # _ensure_gitignore 補缺行後不變，不會各機留未追蹤檔撞 ff-only merge）。
    (a / ".gitignore").write_text(
        "*.bak-*\n*.corrupt-*\n*.tmp\nfinalized/\n", encoding="utf-8")
    _git(a, "add", "-A")
    _git(a, "commit", "-m", "init")
    _git(a, "push", "-u", "origin", "HEAD")
    subprocess.run(["git", "clone", str(remote), str(b)],
                   capture_output=True, check=True)
    _git(b, "config", "user.email", "b@b")
    _git(b, "config", "user.name", "bbb")
    return remote, a, b


def test_rf01_periodic_pull_gets_other_machine_change(tmp_path):
    """長駐 B：A 中途改班並 flush → B 週期 pull 一輪即拿到 A 的資料並通知。"""
    _remote, a, b = _two_clones(tmp_path)
    st_a = GitSyncStorage(str(a), pull_interval_sec=0)      # 關背景執行緒，手動觸發
    notified = []
    st_b = GitSyncStorage(str(b), pull_interval_sec=0,
                          on_remote_change=lambda: notified.append(1))
    st_a.save_month("2026-08", {"r_duty": {"2026-08-01": {"person": "A"}}})
    st_a.flush()
    assert st_b.load_month("2026-08").get("r_duty") == {}   # 尚未 pull
    st_b._periodic_pull()                                    # 模擬一輪週期 pull
    assert st_b.load_month("2026-08")["r_duty"] == {"2026-08-01": {"person": "A"}}
    assert notified == [1]                                   # on_remote_change 有被呼叫
    assert st_b.sync_state == "ok"


def test_rf01_divergent_different_files_auto_rebase(tmp_path):
    """A 改 config、B 改 ledger（不同檔）→ rebase 自動復原，兩邊收斂、狀態 ok。"""
    _remote, a, b = _two_clones(tmp_path)
    st_a = GitSyncStorage(str(a), pull_interval_sec=0)
    st_b = GitSyncStorage(str(b), pull_interval_sec=0)
    st_a.save_config({"r_members": [{"id": "A"}]})
    st_a.flush()
    st_b.save_ledger({"r": {"bal": {"X": 1.5}}})           # 不同檔
    st_b.flush()                                            # 分歧 → rebase 自動復原
    assert st_b.sync_state == "ok"
    st_a._periodic_pull()                                   # A 補拉 B 的 ledger
    assert st_a.load_ledger()["r"] == {"bal": {"X": 1.5}}
    assert st_b.load_config()["r_members"] == [{"id": "A"}]


def test_rf01_divergent_same_file_flags_diverged(tmp_path):
    """A、B 改同一檔 → rebase 衝突 → abort、狀態 diverged、工作樹乾淨。"""
    _remote, a, b = _two_clones(tmp_path)
    st_a = GitSyncStorage(str(a), pull_interval_sec=0)
    states = []
    st_b = GitSyncStorage(str(b), pull_interval_sec=0,
                          on_sync_state=lambda s, d: states.append(s))
    st_a.save_config({"r_members": [{"id": "AAA"}]})
    st_a.flush()
    st_b.save_config({"r_members": [{"id": "BBB"}]})       # 同一檔、不同內容
    st_b.flush()
    assert st_b.sync_state == "diverged"
    assert "diverged" in states
    porcelain = _git(b, "status", "--porcelain").stdout
    assert "rebase" not in porcelain.lower()              # rebase --abort 後無殘留
    assert not (b / ".git" / "rebase-merge").exists()
    assert not (b / ".git" / "rebase-apply").exists()


def test_rf06_push_is_serialized_by_git_lock(tmp_path):
    """RF-06：flush() 與 _push() 並發時，任一時刻最多一個 git 操作在跑。"""
    _remote, work = _init_repo_with_remote(tmp_path)
    st = GitSyncStorage(str(work), pull_interval_sec=0)
    st.save_config({"r_members": [{"id": "A"}]})
    import threading as _t
    active = [0]
    peak = [0]
    mlock = _t.Lock()
    real = st._git

    def traced(*a, **k):
        with mlock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        try:
            if a and a[0] == "push":
                import time as _time
                _time.sleep(0.3)
            return real(*a, **k)
        finally:
            with mlock:
                active[0] -= 1
    st._git = traced
    t1 = _t.Thread(target=st.flush)
    t2 = _t.Thread(target=st._push)
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    assert peak[0] == 1                                    # 全程序列化，無併發 git


def test_rf07_snapshots_excluded_by_gitignore(tmp_path):
    """RF-07：.gitignore 排除 *.bak-* → 快照不進 repo、不無界膨脹。"""
    remote, work = _init_repo_with_remote(tmp_path)
    st = GitSyncStorage(str(work))
    assert (work / ".gitignore").exists()
    for i in range(3):                                     # 3 次 → 產生 2 個 .bak-*
        st.save_month("2026-08", {"r_duty": {"2026-08-01": {"person": str(i)}}})
    assert list((work / "months").glob("*.bak-*"))         # 本地確實有快照
    st.flush()
    tracked = _git(work, "ls-files").stdout
    assert "bak-" not in tracked                           # 但沒被 git 追蹤
    assert ".gitignore" in tracked
    check = tmp_path / "check"
    subprocess.run(["git", "clone", str(remote), str(check)],
                   capture_output=True, check=True)
    assert not list((check / "months").glob("*.bak-*"))    # 遠端也沒有


def test_gitignore_includes_finalized(tmp_path):
    """codex(794124e)：定案 PDF 目錄 finalized/ 應被 gitignore（純本機、不進 git）。"""
    _remote, work = _init_repo_with_remote(tmp_path)
    st = GitSyncStorage(str(work))
    assert st._git_ok
    lines = (work / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "finalized/" in lines and "*.bak-*" in lines


def test_push_catches_up_uncommitted_change(tmp_path):
    """codex(7657f7a)：_save 因鎖逾時只寫盤未 commit 時，背景 _push 會先補 commit 再推。"""
    import json
    remote, work = _init_repo_with_remote(tmp_path)
    st = GitSyncStorage(str(work), pull_interval_sec=0)
    # 模擬「已寫盤但未 commit」（跳過 _commit 的狀態）
    (work / "config.json").write_text(
        '{"r_members":[{"id":"Z"}],"schema_version":1}', encoding="utf-8")
    st._push()                                     # 背景推送應先補 commit 再推
    check = tmp_path / "check"
    subprocess.run(["git", "clone", str(remote), str(check)],
                   capture_output=True, check=True)
    got = json.loads((check / "config.json").read_text(encoding="utf-8"))
    assert got["r_members"] == [{"id": "Z"}]        # 遠端已收到補收的變更


def test_rf13_git_uses_create_no_window(tmp_path, monkeypatch):
    """RF-13：_git 帶 creationflags=CREATE_NO_WINDOW（Windows 下不閃黑窗）。"""
    if os.name != "nt":
        pytest.skip("僅 Windows 有 CREATE_NO_WINDOW")
    work = tmp_path / "work"
    subprocess.run(["git", "init", str(work)], capture_output=True, check=True)
    st = GitSyncStorage(str(work))
    seen = {}
    real_run = subprocess.run

    def spy_run(*a, **k):
        seen["creationflags"] = k.get("creationflags")
        return real_run(*a, **k)
    monkeypatch.setattr(subprocess, "run", spy_run)
    st._git("status")
    assert seen["creationflags"] & 0x08000000              # CREATE_NO_WINDOW


# ─── RP3-02 / RP3-13 ────────────────────────────────────────────────────────
def test_rp3_02_is_git_repo_accepts_gitfile(tmp_path):
    """[RP3-02] worktree/submodule 的 .git 是「檔案」(gitdir 指標) → 仍應認得是
    repo，不因用 isdir 而誤判成非 repo、靜默停用同步。"""
    base = tmp_path / "wt"
    base.mkdir()
    (base / ".git").write_text("gitdir: /somewhere/.git/worktrees/wt\n",
                               encoding="utf-8")
    st = GitSyncStorage(str(base), remote_sync=False)
    assert st._git_ok is True


def test_rp3_13_pull_timeout_degrades_offline(tmp_path, monkeypatch):
    """[RP3-13] pull 逾時 → 以本機資料開啟（offline），不卡 UI、不炸背景緒。"""
    st = GitSyncStorage(str(tmp_path / "roster"), remote_sync=False)

    def boom(*_a, **_k):
        raise subprocess.TimeoutExpired(cmd="git pull", timeout=8.0)
    monkeypatch.setattr(st, "_git", boom)
    st._pull()
    assert st.sync_state == "offline"


# ─── [2026-08-02 review] 推前同步拉進他機變更也必須通知 UI ──────────────────
def test_push_time_sync_notifies_remote_change(tmp_path):
    """★核心★ B 存檔 → 去抖 push 前會先同步,若因此拉進 A 的修改,
    B 的畫面必須被通知重繪。

    RF-01 的修法只在【週期性 pull】那條路徑呼叫 on_remote_change。漏掉這裡的後果
    不是「晚一點才更新」而是【永久看不到】—— 週期 pull 是比對 HEAD 前後有沒有變,
    而推前同步已經合併過了 → 下一輪週期 pull 是 no-op → 通知永遠不會發出。
    """
    _remote, a, b = _two_clones(tmp_path)
    st_a = GitSyncStorage(str(a), pull_interval_sec=0)
    notified = []
    st_b = GitSyncStorage(str(b), pull_interval_sec=0,
                          on_remote_change=lambda: notified.append(1))
    # A 先改並推上去
    st_a.save_month("2026-08", {"r_duty": {"2026-08-01": {"person": "A"}}})
    st_a.flush()
    assert notified == [], "B 還沒動作,不該有通知"
    # B 改【別的檔】並推 → 推前同步會 ff-only 或 rebase 把 A 的變更拉進來
    st_b.save_config({"r_members": [{"id": "B"}]})
    st_b._push()
    assert st_b.load_month("2026-08")["r_duty"] == {"2026-08-01": {"person": "A"}}, \
        "B 的盤上確實已經有 A 的資料"
    assert notified == [1], "★盤上變了就必須通知 UI,否則使用者對著舊資料繼續編輯★"


def test_push_without_remote_change_does_not_notify(tmp_path):
    """★不可矯枉過正★ 只有自己的變更被推出去時,不該叫 UI 重繪。"""
    _remote, a, b = _two_clones(tmp_path)
    notified = []
    st_b = GitSyncStorage(str(b), pull_interval_sec=0,
                          on_remote_change=lambda: notified.append(1))
    st_b.save_config({"r_members": [{"id": "B"}]})
    st_b._push()
    assert notified == [], "本機自己的 commit 不是『他機變更』"


def test_flush_does_not_notify(tmp_path):
    """只驗 flush：背景 timer 由夾具控制，不可在 flush 前先合法通知。"""
    _remote, a, b = _two_clones(tmp_path)
    st_a = GitSyncStorage(str(a), pull_interval_sec=0)
    notified = []
    st_b = GitSyncStorage(str(b), pull_interval_sec=0,
                          on_remote_change=lambda: notified.append(1))
    st_a.save_month("2026-08", {"r_duty": {"2026-08-01": {"person": "A"}}})
    st_a.flush()
    st_b.save_config({"r_members": [{"id": "B"}]})
    st_b.flush()
    assert notified == [], "flush 路徑不通知"
    assert st_b.load_month("2026-08")["r_duty"] == {"2026-08-01": {"person": "A"}}, \
        "但資料仍要正確合併進來"


def test_startup_push_before_flush_keeps_its_notification(tmp_path, manual_push_timers):
    """慢 CI 的實際交錯：B startup push 先於 B.flush，通知本來就應存在。"""
    _remote, a, b = _two_clones(tmp_path)
    st_a = GitSyncStorage(str(a), pull_interval_sec=0)
    notified = []
    st_b = GitSyncStorage(str(b), pull_interval_sec=0,
                          on_remote_change=lambda: notified.append(1))
    startup = manual_push_timers[-1]
    assert startup.function.__self__ is st_b
    st_a.save_month("2026-08", {"r_duty": {"2026-08-01": {"person": "A"}}})
    st_a.flush()
    startup.fire()  # 模擬 A 的操作耗時超過 B 的 debounce，不靠 sleep 猜時序
    assert notified == [1], "flush 之前的正常背景通知不可被禁止"
    st_b.save_config({"r_members": [{"id": "B"}]})
    st_b.flush()
    assert notified == [1], "flush 不增加通知，也不撤回先前的合法通知"
    assert st_b.load_month("2026-08")["r_duty"] == {"2026-08-01": {"person": "A"}}


def test_notification_happens_outside_the_git_lock():
    """callback 會 marshal 回 UI 緒;持著 git 鎖呼叫會讓主緒存檔白等 3 秒。
    持鎖的本體抽成 _push_locked_body(),通知放在 _push 的 finally 裡。"""
    import inspect
    src = inspect.getsource(GitSyncStorage._push)
    assert "with self._git_lock" not in src, "持鎖本體已抽出去"
    assert "self._push_locked_body()" in src
    assert "self._on_remote_change()" in src
    assert "finally:" in src, "通知要在 finally,才不會被早退的 return 跳過"


def test_notification_survives_a_push_failure(tmp_path, monkeypatch):
    """★[2026-08-02 補審] 同一機制深一層★ 合併成功但接著 push 失敗(離線)時,
    他機的資料【已經在盤上】而早退的 return 會跳過通知;週期 pull 之後也是 no-op
    → 永遠不通知 → 使用者繼續對著舊畫面編輯並覆蓋掉剛拉進來的變更。"""
    _remote, a, b = _two_clones(tmp_path)
    st_a = GitSyncStorage(str(a), pull_interval_sec=0)
    notified = []
    st_b = GitSyncStorage(str(b), pull_interval_sec=0,
                          on_remote_change=lambda: notified.append(1))
    st_a.save_month("2026-08", {"r_duty": {"2026-08-01": {"person": "A"}}})
    st_a.flush()
    st_b.save_config({"r_members": [{"id": "B"}]})

    real_git = st_b._git

    def _fail_push(*args, **kw):
        if args and args[0] == "push":
            raise OSError("模擬:fetch/merge 之後才斷線")
        return real_git(*args, **kw)

    monkeypatch.setattr(st_b, "_git", _fail_push)
    st_b._push()
    assert st_b.load_month("2026-08")["r_duty"] == {"2026-08-01": {"person": "A"}}, \
        "前提:合併確實已經發生,資料在盤上"
    assert notified == [1], "★push 失敗不影響『盤上變了要通知』★"
