# -*- coding: utf-8 -*-
"""大檔行數只能變小(2026-12-22 使用者定案:主程式要拆小)。

2026-08 拆過一輪之後,主程式四個多月又長回約 3,000 行。上限在
tools/ci/size_ceilings.json。
"""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "tools/ci/size_ceilings.json").read_text(encoding="utf-8"))


def _problems(sizes: dict, config: dict) -> list:
    out = []
    for path, lines in sorted(sizes.items()):
        limit = config["files"].get(path, config["default"])
        if lines > limit:
            out.append(f"{path} 有 {lines} 行,超過上限 {limit}:請把新程式放進 "
                       "cmuh_common 的模組(見 docs/architecture_map.md),不要調高上限")
        elif path in config["files"] and limit - lines > config["max_slack"]:
            out.append(f"{path} 已降到 {lines} 行,請把上限 {limit} 調低到 "
                       f"{lines + config['max_slack']} 以下")
    for path in sorted(set(config["files"]) - set(sizes)):
        out.append(f"{path} 已不存在,請從 size_ceilings.json 移除")
    return out


def _sizes() -> dict:
    return {p.relative_to(ROOT).as_posix():
            len(p.read_text(encoding="utf-8-sig").splitlines())
            for p in (ROOT / "src").rglob("*.py")}


def test_source_files_stay_within_their_ceilings():
    assert not _problems(_sizes(), CONFIG)


@pytest.mark.parametrize("lines, ok", [
    (1001, False), (1000, True), (900, True), (899, False)])
def test_a_listed_file_may_neither_grow_nor_shrink_unnoticed(lines, ok):
    config = {"files": {"a.py": 1000}, "default": 500, "max_slack": 100}
    assert (not _problems({"a.py": lines}, config)) is ok


def test_other_files_use_the_default_and_removed_files_are_reported():
    config = {"files": {"gone.py": 1000}, "default": 500, "max_slack": 100}
    found = _problems({"small.py": 3, "new.py": 501}, config)
    assert len(found) == 2 and "new.py" in found[0] and "gone.py" in found[1]
