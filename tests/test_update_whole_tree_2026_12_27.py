# -*- coding: utf-8 -*-
"""更新裝出來的版本要逐檔等於清單,不論是哪一支程式、從哪一版裝的;別支程式正在用的版本不可以被清掉。"""
import hashlib
import importlib
import os
import subprocess
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
up = importlib.import_module("cmuh_common.updater")


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _tree(version, main, **more):
    return {"src/cmuh_common/version.py": f'CURRENT_VERSION = "{version}"\n', "src/main.py": main,
            "src/cmuh_common/a.py": "A = 1\n", **{f"src/cmuh_common/{k}.py": v for k, v in more.items()}}


V1, V2, V3 = "9026.01.01.1", "9026.01.01.2", "9026.01.01.3"
TREES = {V1: _tree(V1, "import cmuh_common.a\n"),
         V2: _tree(V2, "import cmuh_common.helper\n", helper="def f(): return 2\n"),
         V3: _tree(V3, "import cmuh_common.helper\nprint(3)\n", helper="def f(): return 2\n")}


@pytest.fixture()
def app(tmp_path, monkeypatch):
    root = tmp_path / "app"
    (root / "settings").mkdir(parents=True)
    for name, text in TREES[V1].items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8", newline="\n")
    with open(os.path.join(ROOT, "version_pointer.py"), encoding="utf-8") as fh:
        (root / "version_pointer.py").write_text(fh.read(), encoding="utf-8")
    monkeypatch.setenv("CMUH_APP_DIR", str(root))
    monkeypatch.setattr(up, "get_app_dir", lambda: str(root))
    monkeypatch.setattr(up, "is_frozen", lambda: False)
    monkeypatch.setattr(up, "get_auto_update_suspend_until", lambda: 0.0)
    monkeypatch.setattr(up, "_keep_game_pictures", lambda: None)
    monkeypatch.setattr(up, "_sha_mismatch_until", {})
    monkeypatch.setattr(up, "_held_versions", {})
    yield root
    for held in up._held_versions.values():
        held.close()


def _check(app, monkeypatch, release, running, current, files=None):
    files = files or TREES[release]
    monkeypatch.setattr(up, "_fetch_manifest", lambda *_a, **_k: {"app_version": release, "files": [
        {"key": k, "remote_path": k, "local_filename": k, "version": release, "sha256": _sha(v)}
        for k, v in files.items()]})
    monkeypatch.setattr(up, "_download_verified", lambda key, _url, _sha_: files[key])
    monkeypatch.setattr(up, "_running_src_dir", lambda: str(running))
    monkeypatch.setattr(up, "CURRENT_VERSION", current)
    result = up.check_and_update()
    return result, up._installed_src_dir(str(app))


def _wrong(src, files):
    top = os.path.dirname(src)
    return [k for k, v in files.items() if up._sha256_local_file(os.path.join(top, k)) != _sha(v)]


def test_a_program_still_on_an_older_version_installs_the_whole_new_one(app, monkeypatch):
    _r, src = _check(app, monkeypatch, V2, app / "src", V1)
    assert not _wrong(src, TREES[V2])
    # 這一支沒有重開,還跑著 V1;它來裝 V3
    result, src = _check(app, monkeypatch, V3, app / "src", V1)
    assert result.has_update and not result.errors
    assert V3 in src and not _wrong(src, TREES[V3])


def test_a_tree_that_does_not_match_the_list_is_never_switched_to(app, monkeypatch):
    _r, before = _check(app, monkeypatch, V2, app / "src", V1)
    real = up._download_one
    # 下載階段誤判 helper.py 不必更新
    monkeypatch.setattr(up, "_download_one",
                        lambda fe, d: None if fe["key"].endswith("helper.py") else real(fe, d))
    changed = {**TREES[V3], "src/cmuh_common/helper.py": "def f(): return 3\n"}
    result, after = _check(app, monkeypatch, V3, app / "src", V1, changed)
    assert result.errors and not result.has_update
    assert after == before and not _wrong(after, TREES[V2])
    assert not (app / "versions" / V3).exists()


def test_a_damaged_version_file_of_the_same_version_is_repaired(app, monkeypatch):
    _r, src = _check(app, monkeypatch, V2, app / "src", V1)
    for name in ("version.py", "a.py"):
        with open(os.path.join(src, "cmuh_common", name), "a", encoding="utf-8") as fh:
            fh.write("# damaged\n")
    result, src = _check(app, monkeypatch, V2, src, V2)
    assert not result.errors and not _wrong(src, TREES[V2])


HOLD = """
import sys
sys.path.insert(0, sys.argv[1])
import cmuh_common.updater as up
up._running_src_dir = lambda: sys.argv[2]
up._hold_running_version()
print("held", flush=True)
sys.stdin.read()
"""


@pytest.mark.skipif(not sys.platform.startswith("win"), reason="開著的檔刪不掉是 Windows 的行為")
def test_a_version_another_program_still_uses_is_kept_until_it_closes(app):
    versions = app / "versions"
    for i in range(6):
        (versions / f"2026.08.1{i}.1" / "src").mkdir(parents=True)
        os.utime(versions / f"2026.08.1{i}.1", (1000 + i, 1000 + i))
    used, idle = versions / "2026.08.10.1", versions / "2026.08.11.1"
    vp = up._load_version_pointer(str(app))
    other = subprocess.Popen([sys.executable, "-c", HOLD, os.path.join(ROOT, "src"), str(used / "src")],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert other.stdout.readline().strip() == "held"
        (used / f"{up._IN_USE_PREFIX}0").write_text("", encoding="ascii")           # 另一支已經結束的程式留下的登記,排在還開著的前面
        os.utime(used, (1000, 1000))
        up._prune_old_versions(str(app), "2026.08.15.1", vp)
        assert (used / "src").is_dir() and not idle.exists()
        assert os.path.getmtime(used) == 1000           # 清掉別人的登記,不可以讓舊版變成「最新」
        other.kill()                                    # 當掉也算結束:不可以留下假的登記
        other.communicate()
        up._prune_old_versions(str(app), "2026.08.15.1", vp)
        assert not used.exists()
    finally:
        if other.poll() is None:
            other.kill()
            other.communicate()
