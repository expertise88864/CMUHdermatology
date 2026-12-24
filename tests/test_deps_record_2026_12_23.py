# -*- coding: utf-8 -*-
"""每支程式各有一筆「套件已核對過」的紀錄;沒動過才走捷徑,動過就重新比對。"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common import deps_record, deps_runtime as dr  # noqa: E402

LIBS = [("packaging", "packaging"), ("demo", "demo_pkg")]


def _install(site, name, version, module):
    info = site / f"{name}-{version}.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n", encoding="utf-8")
    package = site / module
    package.mkdir(exist_ok=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    return info


@pytest.fixture
def env(tmp_path, monkeypatch):
    """一個只有兩個假套件的安裝環境,和兩支假程式。"""
    site = tmp_path / "site"
    site.mkdir()
    _install(site, "demo", "1.5", "demo_pkg")
    app = tmp_path / "app"
    app.mkdir()
    scripts = {}
    for name in ("main", "consult"):
        scripts[name] = app / f"{name}.py"
        scripts[name].write_text("", encoding="utf-8")
    monkeypatch.setattr(sys, "path", [str(app), str(site), *sys.path])      # 真的程式：第一個就是程式自己的資料夾
    monkeypatch.setattr(dr, "is_frozen", lambda: False)
    monkeypatch.setattr(dr, "get_app_dir", lambda: str(app))
    monkeypatch.setattr(dr, "_repair_lock_path", lambda: str(tmp_path / "repair.lock"))
    monkeypatch.setattr(dr, "_resolve_requirement_spec",
                        lambda pkg: {"demo": "demo>=1,<2"}.get(pkg, pkg))
    full, versions = [], []
    real_full, real_version = dr._find_missing_libs, dr._distribution_satisfies
    monkeypatch.setattr(dr, "_find_missing_libs",
                        lambda libs: full.append(1) or real_full(libs))
    monkeypatch.setattr(dr, "_distribution_satisfies",
                        lambda pkg: versions.append(pkg) or real_version(pkg))

    class Env:
        def start(self, program, libs=LIBS):
            """啟動一次 → (完整核對幾次, 讀了幾次版本)。"""
            full.clear()
            versions.clear()
            monkeypatch.setattr(sys, "argv", [str(scripts[program])])
            dr.ensure_dependencies(libs)
            return len(full), len(versions)
    e = Env()
    e.site, e.scripts, e.cache = site, scripts, app / ".deps_cache"
    return e


def test_programs_do_not_overwrite_each_other(env):
    other = [*LIBS, ("pytest", "pytest")]
    assert env.start("main")[0] == 1
    assert env.start("consult", other)[0] == 1
    for _ in range(2):
        assert env.start("main") == (0, 0)
        assert env.start("consult", other) == (0, 0)


def test_an_updated_program_is_checked_again(env):
    env.start("main")
    env.start("consult")
    stamp = os.stat(env.scripts["main"]).st_mtime + 5
    os.utime(env.scripts["main"], (stamp, stamp))
    assert env.start("main")[0] == 1
    assert env.start("consult") == (0, 0)


def test_a_change_in_the_package_folder_reads_versions_once(env):
    env.start("main")
    _install(env.site, "unrelated", "9.0", "unrelated_pkg")
    full, versions = env.start("main")
    assert full == 0 and versions == len(LIBS)
    assert env.start("main") == (0, 0)            # 紀錄已更新


def test_a_package_that_became_too_new_is_caught(env, monkeypatch):
    env.start("main")
    (env.site / "demo-1.5.dist-info").rename(env.site / "demo-2.0.dist-info")
    (env.site / "demo-2.0.dist-info" / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: demo\nVersion: 2.0\n", encoding="utf-8")
    checked = []
    monkeypatch.setattr(dr, "_ensure_dependencies_locked", lambda *a, **k: checked.append(1))
    env.start("main")
    assert checked == [1]


def test_metadata_edited_in_place_is_noticed(env, monkeypatch):
    env.start("main")
    (env.site / "demo-1.5.dist-info" / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: demo\nVersion: 2.0.0\n", encoding="utf-8")
    checked = []
    monkeypatch.setattr(dr, "_ensure_dependencies_locked", lambda *a, **k: checked.append(1))
    env.start("main")
    assert checked == [1]


def test_a_missing_module_is_caught_even_when_nothing_else_changed(env, monkeypatch):
    env.start("main")
    monkeypatch.setattr(deps_record, "unchanged", lambda _record: True)
    real = dr.importlib.util.find_spec
    monkeypatch.setattr(dr.importlib.util, "find_spec",
                        lambda name: None if name == "demo_pkg" else real(name))
    assert env.start("main")[0] == 1


def test_another_folder_in_front_is_noticed(env, tmp_path, monkeypatch):
    env.start("main")
    front = tmp_path / "front"
    front.mkdir()
    monkeypatch.setattr(sys, "path", [str(front), *sys.path])
    assert env.start("main") == (0, len(LIBS))


@pytest.mark.parametrize("content", [
    "", "{", "[]", "null", '{"records": 3}', '{"records": [1, null]}',
    "py3.13|exe:c:\\python\\pythonw.exe|packaging>=23.2:packaging\n",      # 舊版的單行格式
])
def test_an_unreadable_record_means_a_full_check(env, content):
    env.cache.write_text(content, encoding="utf-8")
    assert env.start("main")[0] == 1
    assert env.start("main") == (0, 0)


def test_a_record_with_damaged_contents_is_not_trusted(env):
    env.start("main")
    for bad in (None, [], "x", [None], [["only-a-path"]]):
        data = json.loads(env.cache.read_text(encoding="utf-8"))
        data["records"][0]["installed"] = bad
        env.cache.write_text(json.dumps(data), encoding="utf-8")
        assert env.start("main") == (0, len(LIBS))


def test_refreshing_never_waits_for_another_repair(env, monkeypatch):
    env.start("main")
    _install(env.site, "unrelated", "9.0", "unrelated_pkg")
    lock = dr._acquire_repair_lock(dr._repair_lock_path())
    monkeypatch.setattr(dr.time, "sleep", lambda _s: pytest.fail("不該等待"))
    before = env.cache.read_text(encoding="utf-8")
    try:
        assert env.start("main") == (0, len(LIBS))
    finally:
        dr._release_repair_lock(lock, dr._repair_lock_path())
    assert env.cache.read_text(encoding="utf-8") == before


def test_old_records_do_not_pile_up(tmp_path):
    script = tmp_path / "main.py"
    script.write_text("", encoding="utf-8")
    path = str(tmp_path / ".deps_cache")
    for i in range(deps_record.MAX_RECORDS + 5):
        assert deps_record.save(path, f"list-{i}", str(script), None)
    assert deps_record.find(path, "list-0", str(script)) is None
    assert deps_record.find(path, f"list-{deps_record.MAX_RECORDS + 4}", str(script))
