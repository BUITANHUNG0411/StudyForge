"""OpenCode adapter (headless `opencode run`). The only place that knows opencode
flags and output shape. Runs exactly the configured paid model with every tool
disabled; it never falls back to Claude or any other model."""
import json, os, signal, subprocess, tempfile, time, uuid
from pathlib import Path
from pipeline import cancellation

CONTEXT_FLOOR = 32000
_MODELS_CACHE = Path.home() / ".cache" / "opencode" / "models.json"

# Lesson content is untrusted data: Stage 2 must run with no tools/shell. We pin a
# primary agent with all tools off and deny every permission, written into a neutral
# temp project dir so opencode loads it for the run.
_TOOLS_OFF = {t: False for t in ("write", "edit", "bash", "read", "grep", "glob",
                                 "list", "patch", "webfetch", "task", "todowrite", "todoread")}
_SANDBOX_CONFIG = {
    "$schema": "https://opencode.ai/config.json",
    "permission": {"edit": "deny", "bash": "deny", "webfetch": "deny"},
    "agent": {"studyforge": {"mode": "primary", "tools": _TOOLS_OFF}},
}

_requests = 0  # AI generation requests issued this process, for usage metadata.


def request_count():
    """Number of live generation requests issued so far (no secrets)."""
    return _requests


def _model_entry(model):
    """Look up a model's metadata in the opencode cache. provider/id[#variant]."""
    base = model.split("#", 1)[0]
    provider, _, mid = base.partition("/")
    try:
        data = json.loads(_MODELS_CACHE.read_text(encoding="utf-8"))
        return data.get(provider, {}).get("models", {}).get(mid, {})
    except (OSError, ValueError):
        return {}


def context_window(model, log=print):
    """Report the model's context window in tokens; fall back to a safe floor."""
    ctx = _model_entry(model).get("limit", {}).get("context")
    if not ctx:
        log(f"WARNING: could not determine context window for {model}; using floor {CONTEXT_FLOOR}")
        return CONTEXT_FLOOR
    return int(ctx)


def logged_in():
    """Confirm an OpenCode credential is stored, without reading its value."""
    result = subprocess.run(["opencode", "auth", "list"], capture_output=True,
                            text=True, timeout=15)
    if result.returncode:
        return False
    return "stored" in result.stdout  # credential presence only; values never shown


def _reap(proc):
    """Kill the provider's whole process group and collect it."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        proc.kill()
    proc.communicate()


def _extract_text(raw):
    """Pull the assistant's text out of `opencode run --format json` output,
    tolerating shape differences across versions; fall back to raw stdout."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    seen = []

    def take_event(ev):
        if not isinstance(ev, dict):
            return
        # Streaming event: the assistant text is at .part.text of a "text" part.
        part = ev.get("part")
        if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
            seen.append(part["text"])
            return
        # Single-object shapes: {"parts": [{type:text, text:..}]} or {"text": ..}.
        parts = ev.get("parts")
        if isinstance(parts, list):
            for p in parts:
                if isinstance(p, dict) and p.get("type") == "text" and isinstance(p.get("text"), str):
                    seen.append(p["text"])
        elif ev.get("type") in (None, "text", "assistant") and isinstance(ev.get("text"), str):
            seen.append(ev["text"])

    # Primary path: newline-delimited JSON, one event object per line, in order.
    # Malformed/incomplete lines are skipped, not fatal (a truncated final line
    # still leaves the earlier text events intact).
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            take_event(json.loads(line))
        except ValueError:
            continue
    if not seen:
        # Fallback: a single JSON object rather than a stream.
        try:
            take_event(json.loads(raw))
        except ValueError:
            pass
    # Text events are ordered deltas of one message: join without a separator.
    text = "".join(seen).strip()
    return text or raw


def run(prompt, *, model, tools="", timeout, log=print):
    """One fresh, archived session running the configured model with no tools.
    Returns dict(text, session_id, context_window, model). `tools` is accepted for
    interface compatibility but ignored: this adapter is always tool-free."""
    global _requests
    cmd = ["opencode", "run", "--model", model, "--agent", "studyforge",
           "--archived", "--format", "json"]
    env = {**os.environ, "NO_COLOR": "1", "OPENCODE_PRINT_LOGS": "0"}
    with tempfile.TemporaryDirectory() as cwd:  # neutral project dir, no real files
        (Path(cwd) / "opencode.json").write_text(json.dumps(_SANDBOX_CONFIG), encoding="utf-8")
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, cwd=cwd, env=env,
                                start_new_session=True)
        try:
            deadline = time.monotonic() + timeout
            pending = prompt
            while True:
                cancellation.check()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(cmd, timeout)
                try:
                    out, _err = proc.communicate(pending, timeout=min(0.2, remaining))
                    break
                except subprocess.TimeoutExpired:
                    pending = None
                    if time.monotonic() >= deadline:
                        raise
        except subprocess.TimeoutExpired:
            _reap(proc)
            raise RuntimeError(f"OpenCode generation timed out after {timeout}s.") from None
        except BaseException:
            _reap(proc)
            raise
    _requests += 1
    if proc.returncode != 0:
        raise RuntimeError(f"OpenCode generation failed (exit {proc.returncode}). "
                           "Check `opencode auth list` and that the configured model is available.")
    text = _extract_text(out)
    if not text:
        raise RuntimeError("OpenCode returned no text. Check provider availability.")
    return {"text": text, "session_id": "oc-" + uuid.uuid4().hex,
            "context_window": context_window(model, log), "model": model}
