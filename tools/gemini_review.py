#!/usr/bin/env python3
"""Read-only PR review and second opinions with Gemini 4 Neon high (Antigravity CLI).

使用者 2026-12-19 定案(2026-12-23 因額度由 xhigh 改 high):所有 diff review、PR review(首審、續審、反駁續審、quota-pending
補審)與諮詢第二意見,一律 Gemini 4 Neon / high(`agy` 的 `gemini-4-neon-high`),取代
2026-12-12 的 gpt-6.3-astra / medium;不得 fallback 到其他模型或 effort。

Same command-line contract as the old tools/codex_review.sh, so tools/pr_review.py only
swaps the wrapper:

    python tools/gemini_review.py <diff|targeted|deep> <base-ref> [task-context-file]
    python tools/gemini_review.py resume <conversation-id>
    python tools/gemini_review.py ask <question-file>      # second opinion, not a review

Environment (set by tools/pr_review.py): CODEX_REVIEW_BASE, CODEX_REVIEW_TIP,
CODEX_REVIEW_TARGET, CODEX_REVIEW_PREV_TIP, CODEX_REVIEW_REBUTTAL_FILE,
CODEX_REVIEW_VERIFICATION. State files stay in .codex-review/ (last_message.txt,
last_raw.log, last_session_id, last_pass, usage.tsv) because pr_review.py reads them.

`agy` has no read-only sandbox, so this wrapper enforces read-only itself and fails
closed (2026-12-19 實測):
  * agent `ro-reviewer` exposes only read_file / run_command / manage_task (no web search,
    browser, subagents or MCP); its definition is checked byte for byte before each run;
  * tools/gemini_review_settings.json denies every write and URL, and allows only plain
    read-only git subcommands (a command outside the allow list aborts the turn);
  * after the run every executed tool step is audited, and HEAD plus the working-tree
    status must be unchanged — any write or non-git command makes the round an ERROR;
  * the served model must be proven from the local conversation record: every
    generation must be `gemini-4-neon` with the high model enum of the pinned CLI.

Exit codes: 0 APPROVE, 2 REQUEST_CHANGES, 4 quota/rate limit, 5 no explicit verdict
(or an aborted turn), 6 model/read-only not proven (not a round), 64 usage error.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
MODEL_SLUG = "gemini-4-neon-high"
MODEL = "gemini-4-neon"
EFFORT = "high"
#: CLI version the model enum below was observed with (2026-12-19). The enum is an opaque
#: placeholder that can change between releases, so another version fails closed.
CLI_VERSION = "1.6.1"
MODEL_ENUM = b"MODEL_PLACEHOLDER_M532"
AGENT = "ro-reviewer"
SETTINGS = ROOT / "tools" / "gemini_review_settings.json"
STATE = ROOT / ".codex-review"
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
SHA = re.compile(r"^[0-9a-f]{40}$")
DIFF_MARKER = re.compile(r"^[ \t]*(diff --git[ \t]|@@|index [0-9a-f]+\.\.|(---|\+\+\+)[ \t]+\S)", re.M)
MODES = {"diff": (3, 3), "targeted": (12, 5), "deep": (30, 8)}
READ_TOOLS = {"read_file", "run_command", "manage_task"}

PLUGIN_JSON = ('{"name": "ro-reviewer", "displayName": "Read-only reviewer", '
               '"description": "Read-only code reviewer agent (no edit, no web)."}\n')
AGENT_MD = """---
name: ro-reviewer
description: Read-only code reviewer. Inspects git state and source files; never edits, never uses the web.
mainAgent: true
subagent: false
tools: [read_file, run_command]
---
You are a read-only code reviewer. You may only read files and run read-only git commands.
"""

TOOLS_NOTE = """TOOL CONSTRAINTS (this environment):
Your only tools are read_file and run_command. run_command accepts only these
git subcommands, each as one plain command line: git status, git diff, git log,
git show, git merge-base, git rev-parse, git ls-files, git grep, git blame.
Arguments must not contain quotes, commas, pipes, redirection, semicolons,
ampersands, dollar signs, parentheses, braces, the token --%, or newlines (so no
`git blame -L 1,20`: read line ranges with read_file instead). Any other command
is rejected and aborts the whole review, so never try one. Read source files
with read_file.
"""

PROMPT = """You are an independent senior software engineer performing a read-only code
review of an implementation written by another coding model.

REVIEW MODE:
{mode}

REVIEW BASE:
{base}

TASK CONTEXT:
{ctx}

LOCAL VERIFICATION:
{verification}

{tools}
Operate strictly in read-only mode.

Do not modify, create, delete, rename, format, stage, commit, revert, or patch
any file.

Do not install dependencies.

Do not run tests, builds, linters, formatters, package managers, migrations,
application code, or ad hoc Python/Node probes.

Do not use web search, browser, computer use, apps, connectors, plugins, or
external MCP tools.

Start from the repository's actual Git state:

1. Inspect `git status --short`.
2. Inspect staged and unstaged changes.
3. When a valid base ref is supplied, calculate the merge base and inspect the
   branch diff against it.
4. Include relevant untracked source files explicitly.
5. Identify the exact runtime behavior changed by the implementation.

Start from the diff, but do not limit the review to changed lines when directly
related repository context is required.

Repository exploration must be driven by a concrete concern raised by the
diff.

Prioritize:

1. Direct callers and downstream consumers.
2. Referenced interfaces, schemas, shared types, and contracts.
3. Tests directly related to the changed behavior.
4. One analogous implementation when required.

Do not perform a whole-repository audit.

Unless a concrete P0 or P1 risk requires expansion:

- inspect no more than {extra} additional files outside the diff
- report no more than {limit} findings
- do not inspect unrelated directories
- do not inspect generated files, vendored code, build output, caches, or
  dependency directories
- stop when no high-confidence actionable failure path remains

Report only concrete defects involving:

- incorrect behavior
- regression
- security or authorization
- data integrity
- compatibility
- concurrency or idempotency
- resource leaks
- material error-handling failures
- realistic performance pathologies

Do not report:

- style preferences
- naming preferences
- formatting
- optional refactors
- generic best practices
- speculative concerns
- pre-existing unrelated problems
- missing comments
- duplicated findings
- issues already prevented by existing validation or contracts

Every finding must include:

- severity: P0, P1, P2, or P3
- confidence: high, medium, or low
- exact file and smallest useful line range
- concrete trigger
- observable failure
- repository evidence
- why existing tests do not detect it
- minimal correction direction

If no qualifying defect is found, output:

NO_ACTIONABLE_FINDINGS

End with exactly one of:

APPROVE
REQUEST_CHANGES
"""

ASK_PROMPT = """You are giving an independent second opinion to another coding model.
Answer the question below on the merits; disagree where the evidence supports it.
You may inspect this repository read-only (read_file and plain read-only git
commands only); never modify anything and never use the web.

{tools}
QUESTION:
{question}
"""


class Fail(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def say(message: str) -> None:
    print(f"[gemini-review] {message}", file=sys.stderr, flush=True)


def git(cwd: Path, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        raise Fail(64, f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


# ---------------------------------------------------------------- environment checks
def agy_env() -> dict[str, str]:
    """A review must not upgrade the pinned CLI behind our back."""
    return {**os.environ, "AGY_CLI_DISABLE_AUTO_UPDATE": "true"}


def agy_binary() -> str:
    """The installed Antigravity CLI that is exactly CLI_VERSION; no other version is accepted.

    The CLI replaces its own file when it updates itself (2026-12-22: the WinGet link became
    1.6.2 while the package folder still held 1.6.1), so every installed copy is checked."""
    candidates = [os.environ.get("GEMINI_REVIEW_AGY", ""), shutil.which("agy") or ""]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(str(Path(local) / "Microsoft" / "WinGet" / "Packages"
                              / "Google.AntigravityCLI_Microsoft.Winget.Source_8wekyb3d8bbwe" / "agy.exe"))
    other: list[str] = []
    for candidate in filter(None, candidates):
        if not Path(candidate).is_file():
            continue
        r = subprocess.run([candidate, "--version"], capture_output=True, text=True, timeout=60,
                           env=agy_env())
        if r.stdout.strip() == CLI_VERSION:
            return candidate
        other.append(f"{r.stdout.strip() or '?'} at {candidate}")
    if other:
        raise Fail(6, f"Antigravity CLI {'; '.join(other)}; this wrapper was verified only with "
                      f"{CLI_VERSION}. Re-verify the model enum before upgrading.")
    raise Fail(64, "Antigravity CLI (agy) not found; install Google.AntigravityCLI "
                   f"{CLI_VERSION} with winget and sign in once with `agy login`.")


def gemini_home() -> Path:
    return Path(os.environ.get("GEMINI_REVIEW_HOME") or Path.home() / ".gemini")


def ensure_agent() -> None:
    """The read-only agent lives outside the repo; write it if missing, refuse if altered."""
    plugin = gemini_home() / "config" / "plugins" / AGENT
    files = {plugin / "plugin.json": PLUGIN_JSON, plugin / "agents" / f"{AGENT}.md": AGENT_MD}
    for path, text in files.items():
        if path.is_file():
            if path.read_text(encoding="utf-8") != text:
                raise Fail(6, f"{path} differs from the read-only definition in "
                              "tools/gemini_review.py; restore it (or delete it to reinstall).")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    others = [p.name for p in (plugin / "agents").iterdir() if p.name != f"{AGENT}.md"]
    if others:
        raise Fail(6, f"unexpected agent files beside {AGENT}: {others}")


def allow_patterns() -> tuple[list[re.Pattern], list[re.Pattern]]:
    perms = json.loads(SETTINGS.read_text(encoding="utf-8"))["permissions"]

    def rx(rules: list[str]) -> list[re.Pattern]:
        out = []
        for rule in rules:
            m = re.fullmatch(r"command\(regex:(.*)\)", rule, re.S)
            if m:
                out.append(re.compile(m.group(1), re.S))
        return out
    return rx(perms["allow"]), rx(perms["deny"])


# ---------------------------------------------------------------- run and audit
def run_agy(agy: str, prompt: str, cwd: Path, conversation: str | None) -> tuple[list[dict], str, str]:
    """(stream events, raw log, the CLI's own stderr)."""
    cmd = [agy, "-p", prompt, "--model", MODEL_SLUG, "--agent", AGENT, "--mode", "accept-edits",
           "--settings", str(SETTINGS), "--output-format", "stream-json",
           "--disable-slash-commands", "--print-timeout", "40m"]
    if conversation:
        cmd += ["--conversation", conversation]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", stdin=subprocess.DEVNULL, env=agy_env())
    events = []
    for line in r.stdout.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    raw = r.stdout + ("\n[stderr]\n" + r.stderr if r.stderr.strip() else "") + f"\n[exit {r.returncode}]\n"
    return events, raw, r.stderr


def audit(events: list[dict], resumed: str | None = None) -> tuple[str, str, dict]:
    """(conversation_id, response, usage) of a clean run; Fail otherwise.
    `resumed`: the conversation this turn has to continue."""
    allow, deny = allow_patterns()
    init = [e for e in events if e.get("event") == "init"]
    results = [e["result"] for e in events if e.get("event") == "result"]
    # Everything that makes the session untrustworthy (code 6) is checked first, on whatever
    # events exist: an incomplete run (code 5) may later be recorded as quota-pending.
    if len(init) > 1 or (len(events) > 0 and not init):
        raise Fail(6, "the session does not start with exactly one init event")
    for e in init:
        if e["init"].get("model") != MODEL_SLUG:
            raise Fail(6, f"session started with model {e['init'].get('model')!r}")
    cid = str(init[0].get("conversation_id", "")).lower() if init else ""
    if init and (not UUID.fullmatch(cid)
                 or any(str(r.get("conversation_id", "")).lower() != cid for r in results)):
        raise Fail(6, "conversation id missing or inconsistent")
    if init and resumed and cid != resumed:
        raise Fail(6, f"resumed conversation {cid} is not {resumed}")
    cli_error = False
    for e in events:
        step = e.get("step_update") or {}
        if step.get("conversation_id") and str(step["conversation_id"]).lower() != cid:
            raise Fail(6, "a step ran in another conversation (subagent)")
        # system_message: a CLI-internal note added when a conversation is resumed (no tool,
        # runs nothing; 2026-12-19 實測). Anything that names a tool is checked below.
        if step.get("step_type") == "system_message" and not step.get("tool_name"):
            continue
        # error_message: the CLI's own note that the turn failed (quota, 2026-12-22 實測); no tool ran.
        # The remaining steps are still checked, and the round can never count as a review (below).
        if step.get("step_type") == "error_message" and not step.get("tool_name"):
            cli_error = True
            continue
        if step.get("step_type") not in (None, "user_input", "agent_response") and step.get("state") != "ACTIVE":
            tool = step.get("tool_name")
            if step.get("step_type") != "tool" or tool not in READ_TOOLS:
                raise Fail(6, f"disallowed step {step.get('step_type')}/{tool}")
            if tool == "run_command" and step.get("state") == "DONE":
                line = str((step.get("tool_info") or {}).get("parameters", {}).get("CommandLine", ""))
                if not any(p.fullmatch(line) for p in allow) or any(p.fullmatch(line) for p in deny):
                    raise Fail(6, f"a command outside the read-only allow list ran: {line!r}")
    if len(init) != 1 or len(results) != 1:
        raise Fail(5, "the CLI did not produce exactly one init and one result event")
    result = results[0]
    if result.get("denied_actions"):
        raise Fail(5, f"the turn was aborted by a denied action: {result['denied_actions']}")
    if result.get("status") != "SUCCESS" or not str(result.get("response", "")).strip():
        raise Fail(5, f"no response (status {result.get('status')})")
    if cli_error:
        raise Fail(6, "the CLI reported an error during the turn")
    return cid, str(result["response"]), result.get("usage") or {}


def prove_model(cid: str, started: float) -> None:
    """Every generation of this conversation must be gemini-4-neon at the high enum."""
    db = gemini_home() / "antigravity-cli" / "conversations" / f"{cid}.db"
    if not db.is_file() or db.stat().st_mtime < started - 1:
        raise Fail(6, "no conversation record written by this run")
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        rows = [bytes(r[0]) for r in con.execute("select data from gen_metadata")]
    finally:
        con.close()
    if not rows:
        raise Fail(6, "the conversation record has no generations")
    requested_all: set[bytes] = set()
    for data in rows:
        # Layout observed with CLI 1.6.1: each generation record carries the served model
        # family right after the hex response hash (field 0x9a01; leading zeros of the hash
        # are dropped, so 1-16 digits) and the model enum, which encodes family + effort.
        # The turn's first record also carries the requested slug (field 0xe201) next to a
        # catalogue listing every model, so only these exact fields are read.
        served = re.findall(rb"\"[\x01-\x10][0-9a-f]{1,16}\x9a\x01[\x01-\x7f](gemini-[0-9a-z.-]+)", data)
        requested_all.update(re.findall(rb"\xe2\x01[\x01-\x7f](gemini-[0-9a-z.-]+)", data))
        enums = re.findall(rb"model_enum\x12[\x01-\x7f](MODEL_[A-Z0-9_]+)", data)
        if served != [MODEL.encode()] or set(enums) != {MODEL_ENUM} \
                or not re.search(rb"used_non_gemini_model\x12\x05false", data):
            raise Fail(6, f"a generation is not proven {MODEL}/{EFFORT} (served {served}, enum {enums})")
    if requested_all != {MODEL_SLUG.encode()}:
        raise Fail(6, f"the turn did not request {MODEL_SLUG} (requested {sorted(requested_all)})")


def verdict(response: str) -> str:
    lines = [line.strip() for line in response.splitlines() if line.strip()]
    last = lines[-1] if lines else ""
    for word in ("APPROVE", "REQUEST_CHANGES"):
        if last in (word, f"**{word}**", f"`{word}`"):
            return word
    return "NONE"


#: The CLI's own terminal quota error (its stderr, never reviewed content or agent output).
_QUOTA = re.compile(r"\bRESOURCE_EXHAUSTED\b|\bquota (?:exceeded|exhausted)\b|"
                    r"\b(?:usage|rate|weekly|five[- ]hour) limit (?:reached|exceeded)\b|"
                    r"\b(?:HTTP|status(?: code)?)[ :]*429\b", re.I)
_RETRYING = re.compile(r"retry|retrying|will try again|backing off", re.I)


def quota_error(events: list[dict], stderr: str) -> bool:
    """Quota-pending needs affirmative evidence from the CLI itself, in one of two shapes:
    no result event at all and a last stderr line that is a terminal quota error; or (CLI
    1.6.1, 2026-12-22 實測) the CLI's own error step, one empty ERROR result naming the quota and a last stderr line
    `AGY_ERROR: {...}` with RESOURCE_EXHAUSTED and 429. Reviewed content, agent messages,
    IDs or a retried rate limit never qualify (fail closed)."""
    results = [e.get("result") or {} for e in events if e.get("event") == "result"]
    lines = [line.strip() for line in stderr.splitlines() if line.strip()]
    if not lines:
        return False
    if not results:
        return bool(_QUOTA.search(lines[-1])) and not _RETRYING.search(lines[-1])
    result = results[0]
    steps = [e.get("step_update") or {} for e in events if e.get("event") == "step_update"]
    if (not any(s.get("step_type") == "error_message" and not s.get("tool_name") for s in steps)
            or len(results) != 1 or result.get("status") != "ERROR" or result.get("denied_actions")
            or str(result.get("response") or "").strip()
            or not re.search(r"\bquota\b", str(result.get("error") or ""), re.I)
            or not lines[-1].startswith("AGY_ERROR:")):
        return False
    try:
        # "retryable" here only says a later run may work; the turn itself has ended.
        error = json.loads(lines[-1].removeprefix("AGY_ERROR:"))
    except ValueError:
        return False
    return (isinstance(error, dict) and error.get("status") == "RESOURCE_EXHAUSTED"
            and error.get("error_code") == 429)


def audit_or_quota(events: list[dict], stderr: str, resumed: str | None = None) -> tuple[str, str, dict]:
    """`audit`, with a turn that ended on the CLI's own quota error reported as code 4.
    A disallowed step or an unproven session (code 6) is never turned into quota-pending."""
    try:
        return audit(events, resumed)
    except Fail as exc:
        if exc.code == 5 and quota_error(events, stderr):
            raise Fail(4, "Gemini quota or rate limit; result not usable") from exc
        raise


# ---------------------------------------------------------------- commands
def prompt_for(mode: str, base: str, ctx: str | None, tip: str) -> str:
    extra, limit = MODES[mode]
    base_text = base
    if os.environ.get("CODEX_REVIEW_BASE"):
        base_text += (f"\n\nREVIEW RANGE:\nCommitted range {os.environ['CODEX_REVIEW_BASE']}..{tip} "
                      "(one whole pull request: merge-base of main .. exact PR head).")
    if ctx:
        text = Path(ctx).read_text(encoding="utf-8")
        if DIFF_MARKER.search(text):
            raise Fail(64, "the task-context file looks like a diff; give a summary, never a diff")
    else:
        text = "(no task context supplied)"
    ver = os.environ.get("CODEX_REVIEW_VERIFICATION") or "(not supplied by caller)"
    if DIFF_MARKER.search(ver):
        raise Fail(64, "CODEX_REVIEW_VERIFICATION looks like a diff")
    return PROMPT.format(mode=mode, base=base_text, ctx=text, verification=ver, tools=TOOLS_NOTE,
                         extra=extra, limit=limit)


def resume_prompt(passno: int, tip: str) -> str:
    text = (f"Follow-up review pass #{passno}. Inspect only the corrections made for CONFIRMED\n"
            "findings from the previous review. Verify that those defects are resolved and\n"
            "that the corrections introduced no concrete regression. Do not repeat the\n"
            "original full repository exploration. Remain strictly read-only: do not modify\n"
            "files, run tests, builds, linters, package managers, application code, or ad hoc\n"
            "probes, and do not use web search, browser, apps, connectors, or external MCP\n"
            "tools. End with exactly APPROVE or REQUEST_CHANGES.\n\n" + TOOLS_NOTE)
    base, prev = os.environ.get("CODEX_REVIEW_BASE"), os.environ.get("CODEX_REVIEW_PREV_TIP")
    if base and tip != "HEAD":
        text += (f"\nThe pull request range is now {base}..{tip}; inspect the corrections with "
                 "git diff/log inside that range.")
    if prev:
        text += (f"\n\nScope override: your previous verdict covered {prev}. Review EVERY change in "
                 f"{prev}..{tip} (git log/diff {prev}..{tip}), not only corrections: any other commit "
                 "pushed since then gets the same full review contract, severities and limits as the "
                 "first pass. Also confirm the previous CONFIRMED findings are resolved.")
    rebuttal = os.environ.get("CODEX_REVIEW_REBUTTAL_FILE")
    if rebuttal:
        body = Path(rebuttal).read_text(encoding="utf-8")
        if DIFF_MARKER.search(body):
            raise Fail(64, "the rebuttal file looks like a diff; give evidence only")
        text += ("\n\nImplementer rebuttal: the implementer validated your previous findings against "
                 "the code and REJECTED the ones below with evidence; no code was changed for them. "
                 "Re-examine each rejected finding in the repository yourself (read-only). Withdraw it "
                 "only if the evidence holds; otherwise keep it and state the concrete reason. Never "
                 "withdraw a finding on assertion alone. Rebuttal text:\n" + body)
    return text


def target_root() -> Path:
    target = os.environ.get("CODEX_REVIEW_TARGET")
    if not target:
        return ROOT
    root = Path(git(Path(target), "rev-parse", "--show-toplevel"))
    common = lambda p: Path(git(p, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()  # noqa: E731
    if common(root) != common(ROOT):
        raise Fail(64, "CODEX_REVIEW_TARGET is not a worktree of this repository")
    return root


def check_range(cwd: Path) -> str:
    tip = os.environ.get("CODEX_REVIEW_TIP") or "HEAD"
    base = os.environ.get("CODEX_REVIEW_BASE")
    if base and not SHA.fullmatch(base):
        raise Fail(64, "CODEX_REVIEW_BASE must be a full 40-character SHA")
    if tip != "HEAD":
        if not SHA.fullmatch(tip):
            raise Fail(64, "CODEX_REVIEW_TIP must be a full 40-character SHA")
        if git(cwd, "rev-parse", "HEAD") != tip:
            raise Fail(64, "CODEX_REVIEW_TIP is not the checked-out HEAD; review the exact PR head")
    prev = os.environ.get("CODEX_REVIEW_PREV_TIP")
    if prev:
        if not SHA.fullmatch(prev) or tip == "HEAD" or not base:
            raise Fail(64, "CODEX_REVIEW_PREV_TIP needs full SHAs and a PR range")
        if subprocess.run(["git", "merge-base", "--is-ancestor", prev, tip], cwd=cwd).returncode:
            raise Fail(64, "CODEX_REVIEW_PREV_TIP is not an ancestor of CODEX_REVIEW_TIP; run a first round")
    return tip


def snapshot(cwd: Path) -> tuple[str, str]:
    return git(cwd, "rev-parse", "HEAD"), git(cwd, "status", "--porcelain", "--untracked-files=all")


def review(argv: list[str]) -> int:
    STATE.mkdir(exist_ok=True)
    usage_tsv = STATE / "usage.tsv"
    if not usage_tsv.is_file() or not usage_tsv.stat().st_size:
        usage_tsv.write_text("timestamp\trepository\tmode\tmodel\teffort\tbase_ref\tsession_id\t"
                             "tokens_used\tresult\tfindings\tpass\n", encoding="utf-8")
    session_file, pass_file = STATE / "last_session_id", STATE / "last_pass"
    last_msg, raw_log = STATE / "last_message.txt", STATE / "last_raw.log"
    for stale in (last_msg, raw_log):
        stale.unlink(missing_ok=True)
    if not argv or argv[0] not in (*MODES, "resume"):
        raise Fail(64, "usage: gemini_review.py <diff|targeted|deep> <base-ref> [ctx] | resume <id>")
    cwd = target_root()
    tip = check_range(cwd)
    mode = argv[0]
    if mode == "resume":
        recorded = session_file.read_text(encoding="utf-8").strip().lower() if session_file.is_file() else ""
        sid = (argv[1] if len(argv) > 1 else recorded).lower()
        if not recorded or sid != recorded:
            raise Fail(64, "resume needs this repository's recorded first-round conversation id")
        if not UUID.fullmatch(sid):
            raise Fail(64, f"conversation id {sid!r} is not a UUID")
        prev_pass = int(pass_file.read_text().strip()) if pass_file.is_file() and pass_file.read_text().strip().isdigit() else 0
        if prev_pass < 1:
            raise Fail(64, "resume only after a completed first round")
        passno, prompt, conversation, base_ref = prev_pass + 1, resume_prompt(prev_pass + 1, tip), sid, "resume"
    else:
        # 新的第一輪:先清掉上一次審查的續審狀態,沒有結論時不可讓 resume 接到別的對話(外審 PR #89)
        session_file.unlink(missing_ok=True)
        pass_file.unlink(missing_ok=True)
        if len(argv) < 2:
            raise Fail(64, "missing base-ref")
        base_ref = argv[1]
        git(cwd, "rev-parse", "--verify", f"{base_ref}^{{commit}}")
        passno, prompt, conversation = 1, prompt_for(mode, base_ref, argv[2] if len(argv) > 2 else None, tip), None
    agy = agy_binary()
    ensure_agent()
    say(f"mode={mode} model={MODEL_SLUG} (pass {passno}, read-only agent {AGENT})")
    before = snapshot(cwd)
    started = time.time()
    events, raw, stderr = run_agy(agy, prompt, cwd, conversation)
    raw_log.write_text(raw, encoding="utf-8")
    after = snapshot(cwd)
    if after != before:
        raise Fail(6, "the reviewer changed HEAD or the working tree; the round does not count")
    cid, response, usage = audit_or_quota(events, stderr, conversation)
    result = verdict(response)
    prove_model(cid, started)   # every generation, verdict or not (外審:結論缺失也不能跳過模型證明)
    last_msg.write_text(response, encoding="utf-8")
    if result != "NONE":   # 沒有結論的一輪不算完成:不可讓下一次 resume 當成已審過的第 N 輪
        session_file.write_text(cid, encoding="utf-8")
        pass_file.write_text(str(passno), encoding="utf-8")
    findings = "0" if "NO_ACTIONABLE_FINDINGS" in response else str(len(re.findall(r"\bP[0-3]\b", response)) or "unavailable")
    with usage_tsv.open("a", encoding="utf-8") as fh:
        fh.write("\t".join([time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), ROOT.name, mode, MODEL,
                            EFFORT, base_ref, cid, str(usage.get("total_tokens", "unavailable")),
                            result, findings, str(passno)]) + "\n")
    print(response)
    say(f"result={result} (pass {passno}, conversation {cid})")
    return {"APPROVE": 0, "REQUEST_CHANGES": 2}.get(result, 5)


def ask(argv: list[str]) -> int:
    """Second opinion (not a review gate): same model, same read-only agent."""
    if len(argv) != 2:
        raise Fail(64, "usage: gemini_review.py ask <question-file>")
    question = Path(argv[1]).read_text(encoding="utf-8")
    agy = agy_binary()
    ensure_agent()
    before, started = snapshot(ROOT), time.time()
    events, _raw, stderr = run_agy(agy, ASK_PROMPT.format(tools=TOOLS_NOTE, question=question), ROOT, None)
    if snapshot(ROOT) != before:
        raise Fail(6, "the second-opinion run changed the repository")
    cid, response, _ = audit_or_quota(events, stderr)
    prove_model(cid, started)
    STATE.mkdir(exist_ok=True)
    (STATE / "last_ask.txt").write_text(response, encoding="utf-8")   # kept even if the console fails
    print(response)
    say(f"second opinion from {MODEL}/{EFFORT} (conversation {cid})")
    return 0


def main(argv: list[str]) -> int:
    # A response is often outside the Windows codepage (cp950); never lose it to the console.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        return ask(argv) if argv[:1] == ["ask"] else review(argv)
    except Fail as exc:
        say(f"ERROR: {exc}")
        return exc.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
