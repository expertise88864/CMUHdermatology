"""Anonymous real pytest children; phase failures and termination are not success."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import psutil
import pytest


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "scripts" / "run_ci_pytest.py"
spec = importlib.util.spec_from_file_location("ci_runner_under_test", RUNNER)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def _env():
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    return env


def _command(output):
    return [sys.executable, "-X", "utf8", str(RUNNER), "--output", str(output),
            "--", "-q", "-p", "no:cacheprovider", "--junitxml=junit.xml"]


def _run(tmp_path, source):
    (tmp_path / "test_anonymous.py").write_text(source, encoding="utf-8")
    output = tmp_path / "evidence"
    cp = subprocess.run(_command(output), cwd=tmp_path, env=_env(),
                        capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    events, parsed = runner.read_events(output / "events.jsonl")
    assert parsed
    return cp, output, events


def _stamp_provenance(output):
    metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
    metadata.update(sha="a" * 40, dirty=False)
    runner._write(output / "metadata.json", metadata)


@pytest.mark.parametrize("utf8_mode", ["0", "1"])
@pytest.mark.parametrize("python_path", [None, "existing-path"])
def test_wrapper_preserves_plain_child_interpreter_mode(tmp_path, utf8_mode, python_path):
    env = _env()
    env["PYTHONUTF8"] = utf8_mode
    if python_path is None:
        env.pop("PYTHONPATH", None)
    else:
        env["PYTHONPATH"] = python_path
    plain = subprocess.run([sys.executable, "-c", "import sys; print(sys.flags.utf8_mode)"],
                           env=env, capture_output=True, encoding="ascii", check=True, timeout=120)
    expected = int(plain.stdout.strip())
    scripts = str(RUNNER.parent)
    expected_path = scripts + (os.pathsep + python_path if python_path else "")
    (tmp_path / "test_anonymous.py").write_text(
        "import os, sys\ndef test_interpreter():\n"
        f"    assert sys.flags.utf8_mode == {expected}\n"
        "    assert sys.orig_argv[1:5] == ['-m', 'pytest', '-p', 'ci_pytest_progress']\n"
        f"    assert os.environ['PYTHONPATH'] == {expected_path!r}\n", encoding="utf-8")
    cp = subprocess.run(_command(tmp_path / "evidence"), cwd=tmp_path, env=env,
                        capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    assert cp.returncode == 0, cp.stdout + cp.stderr


def test_normal_phase_counts_and_no_parameter_or_environment_values(tmp_path, monkeypatch):
    monkeypatch.setenv("PRIVATE_TOKEN", "do-not-record-this")
    cp, output, events = _run(tmp_path, '''import pytest
@pytest.mark.parametrize("value", ["do-not-record-this"])
def test_example(value):
    assert value
''')
    assert cp.returncode == 0, cp.stdout + cp.stderr
    assert [e["phase"] for e in events if e["event"] == "phase_started"] == [
        "setup", "call", "teardown"]
    assert events[-1]["selected"] == events[-1]["finished"] == 1
    assert all(e["test"] == "test_anonymous.py::test_example" for e in events if "phase" in e)
    assert "do-not-record-this" not in (output / "events.jsonl").read_text()
    assert "do-not-record-this" not in (output / "metadata.json").read_text()
    assert "do-not-record-this" not in cp.stdout
    assert json.loads((output / "result.json").read_text())["exit_code"] == 0


@pytest.mark.parametrize("phase", ["setup", "call", "teardown"])
def test_failure_preserves_exit_code_and_identifies_phase(tmp_path, phase):
    source = f'''import pytest
@pytest.fixture
def prepared():
    if {phase!r} == "setup": assert False
    yield
    if {phase!r} == "teardown": assert False
def test_example(prepared):
    if {phase!r} == "call": assert False
'''
    cp, output, events = _run(tmp_path, source)
    assert cp.returncode == 1, cp.stdout + cp.stderr
    assert any(e.get("phase") == phase and e.get("outcome") == "failed" for e in events)
    result = json.loads((output / "result.json").read_text())
    assert result["exit_code"] == 1 and result["status"] == "finished"
    _stamp_provenance(output)
    assert runner.check(output, "a" * 40) == 1


def test_collection_error_is_not_a_completed_passing_run(tmp_path):
    cp, output, events = _run(tmp_path, "raise ValueError('anonymous collection error')\n")
    assert cp.returncode == 2
    assert any(e["event"] == "collection_started" for e in events)
    assert events[-1]["exit_code"] == 2
    _stamp_provenance(output)
    assert runner.check(output, "a" * 40) == 1


def _cleanup_owned_pytest_children(proc, tmp_path):
    """A failed checkpoint read must not leave our child's inherited pipes open."""
    try:
        children = psutil.Process(proc.pid).children()
    except psutil.NoSuchProcess:
        return
    for child in children:
        try:
            if Path(child.cwd()).resolve() != tmp_path.resolve() or "pytest" not in child.cmdline():
                continue
            child.kill()
            child.wait(timeout=10)
        except psutil.NoSuchProcess:
            pass


def _exercise_termination(tmp_path, phase):
    source = f'''import os, threading, pathlib, pytest
def stop_here():
    pathlib.Path("owned.pid.tmp").write_text(str(os.getpid()))
    os.replace("owned.pid.tmp", "owned.pid")
    threading.Event().wait(60)
if {phase!r} == "collection": stop_here()
@pytest.fixture
def prepared():
    if {phase!r} == "setup": stop_here()
    yield
    if {phase!r} == "teardown": stop_here()
def test_example(prepared):
    if {phase!r} == "call": stop_here()
'''
    (tmp_path / "test_anonymous.py").write_text(source, encoding="utf-8")
    output = tmp_path / "evidence"
    proc = subprocess.Popen(_command(output), cwd=tmp_path, env=_env(), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    child_pid = None
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            marker = tmp_path / "owned.pid"
            try:
                child_pid = int(marker.read_text(encoding="ascii"))
            except (FileNotFoundError, PermissionError):
                pass
            else:
                break
            assert proc.poll() is None, "wrapper exited before anonymous checkpoint"
            time.sleep(0.01)
        assert child_pid is not None, "anonymous child did not reach synchronized checkpoint"
        events, parsed = runner.read_events(output / "events.jsonl")
        assert parsed
        if phase == "collection":
            assert events[-1]["event"] == "collector_started"
            assert events[-1]["test"] == "test_anonymous.py"
        else:
            assert events[-1]["phase"] == phase
        os.kill(child_pid, signal.SIGTERM)
        child_pid = None
        stdout, stderr = proc.communicate(timeout=10)
        assert proc.returncode != 0, stdout + stderr
        result = json.loads((output / "result.json").read_text())
        assert result["status"] == "incomplete" and result["exit_code"] == proc.returncode
        assert result["last_event"] == events[-1]
        expected = "collect test_anonymous.py" if phase == "collection" else f"{phase} test_anonymous.py::test_example"
        assert f"[cmuh-pytest] {expected}" in stdout
        assert not (output / "junit.xml").exists()
        _stamp_provenance(output)
        assert runner.check(output, "a" * 40) == 1
    finally:
        _cleanup_owned_pytest_children(proc, tmp_path)
        if proc.poll() is None:
            proc.kill()
            proc.communicate(timeout=10)


@pytest.mark.parametrize("phase", ["collection", "setup", "call", "teardown"])
def test_owned_child_terminated_mid_phase_keeps_last_phase_and_partial_state(tmp_path, phase):
    _exercise_termination(tmp_path, phase)


def test_checkpoint_read_denial_is_retried_within_original_deadline(tmp_path, monkeypatch):
    read_text = Path.read_text
    denied = False

    def read_once_denied(path, *args, **kwargs):
        nonlocal denied
        if path == tmp_path / "owned.pid" and path.exists() and not denied:
            denied = True
            raise PermissionError("anonymous transient checkpoint sharing denial")
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_once_denied)
    _exercise_termination(tmp_path, "setup")
    assert denied


def test_corrupt_checkpoint_fails_and_stops_only_owned_children(tmp_path, monkeypatch):
    read_text = Path.read_text
    children = []
    wrappers = []
    popen = subprocess.Popen

    def record_wrapper(*args, **kwargs):
        proc = popen(*args, **kwargs)
        wrappers.append(proc)
        return proc

    def corrupt_pid(path, *args, **kwargs):
        if path == tmp_path / "owned.pid" and path.exists():
            children.extend(psutil.Process(wrappers[0].pid).children())
            return "invalid-anonymous-pid"
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", record_wrapper)
    monkeypatch.setattr(Path, "read_text", corrupt_pid)
    try:
        with pytest.raises(ValueError, match="invalid-anonymous-pid"):
            _exercise_termination(tmp_path, "setup")
        assert len(wrappers) == 1 and wrappers[0].poll() is not None
        assert children and all(not child.is_running() for child in children)
    finally:
        # Retain handles acquired from our live wrapper for cleanup if the assertion fails.
        for child in children:
            try:
                if Path(child.cwd()).resolve() == tmp_path.resolve() and "pytest" in child.cmdline():
                    child.kill()
                    child.wait(timeout=10)
            except psutil.NoSuchProcess:
                pass
        for proc in wrappers:
            _cleanup_owned_pytest_children(proc, tmp_path)
            if proc.poll() is None:
                proc.kill()
                proc.communicate(timeout=10)


def test_stale_reports_are_removed_and_old_evidence_is_never_reused(tmp_path):
    for name in runner.REPORTS:
        (tmp_path / name).write_text("stale evidence", encoding="utf-8")
    cp, output, _events = _run(tmp_path, "def test_example(): assert True\n")
    assert cp.returncode == 0
    assert "stale evidence" not in (output / "junit.xml").read_text(encoding="utf-8")
    assert not (tmp_path / "cov.json").exists()
    original = (output / "result.json").read_bytes()
    cp2 = subprocess.run(_command(output), cwd=tmp_path, env=_env(), capture_output=True, timeout=120)
    assert cp2.returncode == 125
    assert (output / "result.json").read_bytes() == original


def _passing_checker_evidence(tmp_path):
    cp, output, events = _run(tmp_path, "def test_example(): assert True\n")
    assert cp.returncode == 0
    # Complete the synthetic provenance and second report for checker negatives.
    _stamp_provenance(output)
    (tmp_path / "cov.json").write_text('{"synthetic": true}')
    monkey_start = time.perf_counter()
    old_cwd = Path.cwd()
    try:
        os.chdir(tmp_path)
        runner.finish(output, 0, monkey_start)
    finally:
        os.chdir(old_cwd)
    assert runner.check(output, "a" * 40) == 0
    return output, events


def test_checker_requires_fresh_sha_complete_counts_and_matching_reports(tmp_path):
    output, events = _passing_checker_evidence(tmp_path)
    assert runner.check(output, "b" * 40) == 1
    assert runner.check(output, "a" * 40, run_id="98765") == 1
    assert runner.check(output, "a" * 40, attempt="99") == 1
    # A forged terminal count cannot replace the actual completed-test events.
    last = events[-1]
    last["selected"] = last["finished"] = 2
    runner._write(output / "result.json", {**json.loads((output / "result.json").read_text()),
                                         "last_event": last})
    (output / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
    assert runner.check(output, "a" * 40) == 1
    last["selected"] = last["finished"] = 1
    (output / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    runner._write(output / "result.json", {**json.loads((output / "result.json").read_text()),
                                         "last_event": last})
    assert runner.check(output, "a" * 40) == 0
    (output / "cov.json").write_text('{"changed": true}')
    assert runner.check(output, "a" * 40) == 1
    assert events[-1]["selected"] == 1


@pytest.mark.parametrize("damage", [
    "dirty", "status", "exit_code", "diagnostic_errors", "terminal_kind",
    "terminal_errors", "zero_selected", "report_hash", "selected_finished_mismatch",
    "terminal_exit_code", "last_event_mismatch",
])
def test_each_checker_rejection_starts_from_valid_evidence(tmp_path, damage):
    output, events = _passing_checker_evidence(tmp_path)
    # No unrelated SHA, count or report failure can make these negatives pass.
    assert runner.check(output, "a" * 40) == 0
    result = json.loads((output / "result.json").read_text(encoding="utf-8"))
    if damage == "dirty":
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        runner._write(output / "metadata.json", {**metadata, "dirty": True})
    elif damage in ("status", "exit_code", "diagnostic_errors"):
        result[damage] = {"status": "incomplete", "exit_code": 1,
                          "diagnostic_errors": ["anonymous diagnostic failure"]}[damage]
        runner._write(output / "result.json", result)
    elif damage == "report_hash":
        (output / "cov.json").write_text('{"changed": true}', encoding="utf-8")
    elif damage == "last_event_mismatch":
        runner._write(output / "result.json", {**result, "last_event": {**events[-1], "selected": 2}})
    else:
        if damage == "terminal_kind":
            events[-1]["event"] = "not_session_finished"
        elif damage == "terminal_errors":
            events[-1]["diagnostic_errors"] = ["anonymous diagnostic failure"]
        elif damage == "selected_finished_mismatch":
            events[-1]["selected"] = 2
        elif damage == "terminal_exit_code":
            events[-1]["exit_code"] = 1
        else:
            events = [e for e in events if e["event"] != "test_finished"]
            for seq, event in enumerate(events, 1):
                event["seq"] = seq
            events[-1]["selected"] = events[-1]["finished"] = 0
        (output / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
        runner._write(output / "result.json", {**result, "last_event": events[-1]})
    assert runner.check(output, "a" * 40) == 1


def test_absolute_and_parent_paths_are_not_disclosed():
    spec = importlib.util.spec_from_file_location("progress_for_privacy", ROOT / "scripts/ci_pytest_progress.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for node in ["C:/Users/private/test_case.py::test_x", "../private/test_case.py::test_x",
                 "/home/private/test_case.py::test_x"]:
        assert module.Progress.identity(node)["test"] == "test"


def test_truncated_or_out_of_sequence_events_are_not_complete(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text('{"seq":1,"event":"phase_started"}\n{"seq":2', encoding="utf-8")
    events, valid = runner.read_events(path)
    assert len(events) == 1 and not valid
    path.write_text('{"seq":2,"event":"session_finished"}\n')
    assert runner.read_events(path) == ([], False)


def test_finalization_io_error_cannot_change_original_pytest_failure(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    class Result:
        returncode = 1
    monkeypatch.setattr(runner.subprocess, "run", lambda *_args, **_kwargs: Result())
    monkeypatch.setattr(runner, "metadata", lambda: {})
    monkeypatch.setattr(runner, "finish", lambda *_args: (_ for _ in ()).throw(OSError()))
    assert runner.run(tmp_path / "evidence", []) == 1
