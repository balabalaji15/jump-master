"""OpenCode delegation: run a coding agent CLI for complex tasks.

The desktop app decides on this PC whether a task is delegated
(DelegationRules.cs) and sends it as the `delegate` request field of a worker
that shares no app, screen or model key. This feature starts one trusted coding
agent CLI already installed on this PC (OpenCode, Codex or Aider), streams its
output as delegation_status and delegation_log events for the overlay HUD, and
stops on delegate_stop or stop. Nothing is installed or downloaded, and no
executable path comes from the request.
"""
import asyncio
import os
import re
import time
from pathlib import Path

from freefall_pc import hooks
from freefall_pc.events import log

FIELD = "delegate"
AGENTS = ("opencode", "codex", "aider")
NAMES = {"opencode": "OpenCode", "codex": "Codex", "aider": "Aider"}
RETRY_MAX = 3
DEADLINE_S = 600.0
TASK_MAX = 4000
LINE_MAX = 500
STEP_MAX = 160
LOG_KEEP = 600
ACTIVE = ("THINKING", "SEARCHING", "DELEGATING", "WORKING", "VERIFYING")
STATES = ACTIVE + ("DONE", "ERROR")


NEUTRAL = frozenset({"vendor", "model", "key", "task", "context", "instructions", "desktop",
                     "mode", "app", "identity", "approved", "delegate"})


def check_delegate(value, req):
    """Validate the `delegate` request field: task, optional agent and folder.

    A delegated task is a worker of its own: it carries no model key, app,
    screen, identity, display or Live session, and no feature fields that are
    not part of the neutral request shape."""
    if not isinstance(value, dict) or not set(value) <= {"task", "agent", "cwd"} or "task" not in value:
        raise ValueError("The delegated task could not be read.")
    task = value.get("task")
    if not isinstance(task, str) or not task.strip() or len(task) > TASK_MAX or "\0" in task:
        raise ValueError("Enter a task to delegate.")
    if value.get("agent", "auto") not in ("auto",) + AGENTS:
        raise ValueError("Choose OpenCode, Codex, Aider or the first one found.")
    cwd = value.get("cwd", "")
    if not isinstance(cwd, str) or len(cwd) > 1024 or "\0" in cwd:
        raise ValueError("Choose the folder for the delegated task.")
    if cwd and (not os.path.isabs(cwd) or not os.path.isdir(cwd)):
        raise ValueError("Choose a folder that exists for the delegated task.")
    extra = set(req) - NEUTRAL
    if (extra or req.get("vendor") != "fake" or req.get("mode") != "dry-run" or req.get("model") != "demo"
            or req.get("key") != "" or req.get("context") != "" or req.get("instructions") != ""
            or req.get("desktop") is not True or req.get("app") != "" or req.get("identity") != ""
            or req.get("approved") is not True):
        raise ValueError("A delegated task carries no app, screen, display or model key.")


hooks.request_field(FIELD, validate=check_delegate)


def stamp(now=None):
    """The time part of the telemetry line, HH:MM:SS."""
    return time.strftime("%H:%M:%S", time.localtime(time.time() if now is None else now))


def telemetry(agent, status, step="", hint="", now=None):
    """The internal telemetry object each delegation_status event carries."""
    return {"overlay_state": "VISIBLE", "agent": agent, "status": status,
            "step": shorten(step, LINE_MAX), "progress_hint": shorten(hint, LINE_MAX), "timestamp": stamp(now)}


def shorten(text, limit):
    """One line of text, without runs of spaces, cut to `limit` characters."""
    line = re.sub(r"\s+", " ", str(text or "")).strip()
    return line[:limit]


def emit(ctx, agent, status, step="", hint="", retry=0, **extra):
    """Send one delegation_status event with the telemetry fields and any extra data."""
    data = telemetry(agent, status, step, hint)
    data.update({"retry": retry, "retry_max": RETRY_MAX})
    data.update(extra)
    ctx.emit("delegation_status", text=data["step"] or data["progress_hint"], **data)


def emit_log(ctx, agent, status, line):
    ctx.emit("delegation_log", text=shorten(line, LINE_MAX), agent=agent, status=status, timestamp=stamp())


_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_SEARCH = re.compile(r"\b(?:rg|ripgrep|grep|find|glob|search|web_search|webfetch|web search|browsing|lookup|look up)\b", re.I)
_VERIFY = re.compile(r"\b(?:pytest|npm test|cargo test|go test|unittest|unit tests?|tests? passed|typecheck|lint|build|compile|verify|checking|review|diff)\b", re.I)
_WORK = re.compile(r"\b(?:edit|write|create|apply_patch|patch|bash|shell|command|run|exec|read|cat|ls|mkdir|install|git|commit|rename|move|copy)\b", re.I)
_HINTS = {"THINKING": "Planning the next step.", "SEARCHING": "Looking through the project.",
          "DELEGATING": "Starting the coding agent.", "WORKING": "Working on the task.",
          "VERIFYING": "Checking the result."}


def classify(line):
    """One output line -> (state, step text, progress hint)."""
    text = shorten(_ANSI.sub("", str(line or "")), STEP_MAX)
    low = text.lower()
    if _SEARCH.search(low):
        state = "SEARCHING"
    elif _VERIFY.search(low):
        state = "VERIFYING"
    elif _WORK.search(low) or text.startswith(("$ ", "> ", "# ")):
        state = "WORKING"
    else:
        state = "THINKING"
    return state, text, _HINTS[state]


def build_command(agent, exe, task, cwd):
    """The non-interactive command line of one agent. `exe` is a trusted path found here."""
    prompt = ("Work in this folder: " + cwd + ". Complete the task, verify the result, and finish with a short "
              "summary of what changed.\n\n" + task)
    if agent == "opencode":
        return [exe, "run", prompt]
    if agent == "codex":
        return [exe, "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "-C", cwd, prompt]
    return [exe, "--yes-always", "--no-auto-commits", "--message", prompt]


def _exe(name):
    return name + ".exe" if os.name == "nt" else name


def _agent_dirs(name, home):
    """Usual install folders of an agent, before PATH."""
    if os.name == "nt":
        local = home / "AppData" / "Local"
        if name == "opencode":
            return [str(local / "Programs" / "opencode" / "bin"), str(home / ".opencode" / "bin"),
                    str(local / "Programs" / "opencode"), str(local / "opencode" / "bin")]
        return [str(home / ".local" / "bin"), str(local / "Programs" / "Python" / "Scripts"),
                str(local / "Programs" / "aider"), str(home / ".local" / "pipx" / "venvs" / "aider" / "bin")]
    return [str(home / ".opencode" / "bin"), str(home / ".local" / "bin"), "/opt/homebrew/bin", "/usr/local/bin",
            str(home / ".npm-global" / "bin"), str(home / ".bun" / "bin"),
            str(home / ".local" / "pipx" / "venvs" / "aider" / "bin")]


def clean_env(env=None):
    """A copy of `env` (or this process's environment) with no FREEFALL_* settings."""
    source = os.environ if env is None else env
    return {k: v for k, v in source.items() if not k.startswith("FREEFALL_")}


def find_agent(name, env=None, home=None):
    """Absolute path to a trusted agent executable, or None. Looks only; never installs."""
    from freefall.providers import chatgpt
    if name not in AGENTS or chatgpt.ownership_issue():
        return None
    env = clean_env(env)
    home = Path.home() if home is None else home
    if name == "codex":
        return chatgpt.find_codex(None, env, home)
    seen = set()
    for folder in [*_agent_dirs(name, home), *chatgpt._path_dirs(env)]:
        if folder in seen or not chatgpt._safe_owner(Path(folder)):
            continue
        seen.add(folder)
        found = chatgpt.trusted_executable(os.path.join(folder, _exe(name)))
        if found:
            return found
    return None


def find_for(want):
    """(path, agent key) of the wanted agent, or the first installed one; (None, None) when none is."""
    order = [want] if want in AGENTS else []
    order += [a for a in AGENTS if a not in order]
    for name in order:
        exe = find_agent(name)
        if exe:
            return exe, name
    return None, None


def agent_env(exe, env=None):
    """A trimmed environment for an agent: no Skyfall keys, trusted folders only on PATH."""
    from freefall.providers import chatgpt
    source = clean_env(env)
    out = chatgpt.child_env(exe, source)
    folders = out.get("PATH", "").split(os.pathsep)
    for folder in chatgpt._path_dirs(source):
        if folder not in folders and os.path.isdir(folder) and chatgpt._safe_owner(Path(folder)):
            folders.append(folder)
    out["PATH"] = os.pathsep.join(f for f in folders if f)
    return out


async def _kill(proc):
    if proc.returncode is not None:
        return
    try:
        proc.kill()
    except ProcessLookupError:
        pass
    try:
        await asyncio.wait_for(proc.wait(), 5)
    except (asyncio.TimeoutError, ProcessLookupError):
        pass


async def run_agent(argv, cwd, env, on_line, cancel, timeout=DEADLINE_S):
    """Run one agent process and read its output lines. Returns (exit code, cancelled, timed_out)."""
    kwargs = {"creationflags": 0x08000000} if os.name == "nt" else {}
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv, cwd=cwd, env=env, stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, limit=1 << 20, **kwargs)
    except OSError:
        return 127, False, False

    async def read():
        try:
            while True:
                raw = await proc.stdout.readline()
                if not raw:
                    break
                line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
                if line.strip():
                    on_line(line)
        except (ValueError, OSError):
            pass

    reader = asyncio.ensure_future(read())
    stopped = asyncio.ensure_future(cancel.wait())
    waiter = asyncio.ensure_future(proc.wait())
    timed_out = False
    try:
        deadline = time.monotonic() + timeout
        while True:
            if cancel.is_set():
                await _kill(proc)
                break
            if proc.returncode is not None:
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                await _kill(proc)
                break
            done, _ = await asyncio.wait({waiter, stopped}, timeout=remaining,
                                         return_when=asyncio.FIRST_COMPLETED)
            if waiter in done:
                break
            if not done:
                timed_out = True
                await _kill(proc)
                break
        if not waiter.done():
            try:
                await asyncio.wait_for(waiter, 5)
            except Exception:  # noqa: BLE001 - only the exit code is wanted
                pass
        # A coding agent that closed its output early or a killed process: stop reading shortly.
        done, _ = await asyncio.wait({reader}, timeout=2)
        if reader not in done:
            reader.cancel()
        await asyncio.gather(reader, return_exceptions=True)
        cancelled = cancel.is_set()
        code = proc.returncode
        return (code if code is not None else -1), cancelled, timed_out and not cancelled
    finally:
        stopped.cancel()
        waiter.cancel()
        if proc.returncode is None:
            await _kill(proc)
        if not reader.done():
            reader.cancel()
            await asyncio.gather(reader, return_exceptions=True)


def _last_line(lines):
    for line in reversed(lines):
        if line.strip():
            return shorten(_ANSI.sub("", line), 200)
    return ""


async def delegate(ctx, spec, cancel):
    """Run the delegated task to its end and emit status events. Returns the final state."""
    task = spec["task"].strip()
    want = spec.get("agent", "auto")
    cwd = spec.get("cwd", "") or str(Path.home())
    exe, agent = find_for(want)
    if exe is None:
        name = NAMES.get(want, "Coding agent")
        emit(ctx, name, "ERROR", "No coding agent found.",
             "Install OpenCode, Codex or Aider on this PC, then ask again.", code="missing", summary="No coding agent found.")
        return "ERROR"
    label = NAMES[agent]
    env = agent_env(exe)
    lines = []
    logged = [0]
    for attempt in range(1, RETRY_MAX + 1):
        if cancel.is_set():
            break
        lines.clear()
        argv = build_command(agent, exe, task, cwd)
        if attempt == 1:
            emit(ctx, label, "DELEGATING", "Starting " + label, "Working in " + cwd + ".", retry=0)

        def on_line(raw):
            state, step, hint = classify(raw)
            lines.append(raw)
            if logged[0] < LOG_KEEP:
                emit_log(ctx, label, state, raw)
                logged[0] += 1
                if logged[0] == LOG_KEEP:
                    emit_log(ctx, label, state, "More output is not shown here.")
            emit(ctx, label, state, step, hint, retry=attempt - 1)

        code, cancelled, timed_out = await run_agent(argv, cwd, env, on_line, cancel)
        if cancelled or cancel.is_set():
            emit(ctx, label, "ERROR", "Stopped.", "You stopped the delegated task.",
                 retry=attempt - 1, code="cancelled", summary="Stopped.")
            return "ERROR"
        if timed_out:
            emit(ctx, label, "ERROR", "The coding agent took too long.",
                 "It did not finish in time and was stopped.", retry=attempt - 1,
                 code="timeout", summary="The coding agent took too long.")
            return "ERROR"
        if code == 0:
            summary = _last_line(lines) or "Finished."
            emit(ctx, label, "DONE", "Done.", summary, retry=attempt - 1, code="done", summary=summary)
            return "DONE"
        if code == 127:
            emit(ctx, label, "ERROR", "The coding agent could not start.",
                 "Check that " + label + " runs on this PC, then ask again.", retry=attempt - 1,
                 code="start", summary="The coding agent could not start.")
            return "ERROR"
        if attempt < RETRY_MAX:
            emit(ctx, label, "VERIFYING", "Retry " + str(attempt) + "/" + str(RETRY_MAX),
                 label + " ended with an error. Trying again.", retry=attempt, code="retry")
            continue
        summary = label + " ended with an error (exit code " + str(code) + ")."
        emit(ctx, label, "ERROR", "The coding agent ended with an error.", summary,
             retry=attempt - 1, code="exit", summary=summary)
        return "ERROR"
    emit(ctx, label, "ERROR", "Stopped.", "You stopped the delegated task.", code="cancelled", summary="Stopped.")
    return "ERROR"


@hooks.on_start
async def start(ctx):
    spec = ctx.request.get(FIELD)
    if not isinstance(spec, dict):
        return
    ctx.client_seconds = None
    cancel = asyncio.Event()
    ctx.state["delegate_cancel"] = cancel
    ctx.on_stop(cancel.set)
    try:
        await delegate(ctx, spec, cancel)
    except Exception as exc:  # noqa: BLE001 - a delegated task always ends with a state
        log("delegate failed: " + repr(exc)[:300])
        emit(ctx, NAMES.get(spec.get("agent"), "Coding agent"), "ERROR", "The delegated task could not finish.",
             "The coding agent stopped early.", code="worker", summary="The delegated task could not finish.")
    finally:
        ctx.state.pop("delegate_cancel", None)
        ctx.stop()


@hooks.on_op("delegate_stop")
async def stop(ctx, msg):
    event = ctx.state.get("delegate_cancel")
    if event is not None:
        event.set()
