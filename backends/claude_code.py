"""Claude Code adapter (headless). The only place that knows claude CLI flags and output shape."""
import json, subprocess, tempfile

CONTEXT_FLOOR = 32000

def logged_in():
    """Inspect CLI authentication without exposing account details."""
    result = subprocess.run(["claude", "auth", "status", "--json"], capture_output=True,
                            text=True, timeout=15)
    if result.returncode:
        return False
    try:
        status = json.loads(result.stdout)
    except ValueError:
        return False
    return isinstance(status, dict) and status.get("loggedIn") is True


def run(prompt, *, tools="", timeout, log=print):
    """One fresh, non-persisted session. Returns dict(text, session_id, context_window).
    tools: "" disables all tools; otherwise a comma list (e.g. "Skill")."""
    cmd = ["claude", "-p", "--output-format", "json", "--no-session-persistence", "--tools", tools]
    if not tools:
        cmd.append("--disable-slash-commands")
    with tempfile.TemporaryDirectory() as cwd:  # neutral cwd: no project files visible
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError(f"Claude generation failed (exit {r.returncode}). Check Claude login and provider availability.")
    d = json.loads(r.stdout)
    if d.get("is_error"):
        raise RuntimeError("Claude reported a generation error. Check provider availability.")
    windows = [m.get("contextWindow") for m in d.get("modelUsage", {}).values() if m.get("contextWindow")]
    window = max(windows) if windows else None
    if window is None:
        log(f"WARNING: backend did not report context window; using floor {CONTEXT_FLOOR}")
        window = CONTEXT_FLOOR
    return {"text": d["result"], "session_id": d["session_id"], "context_window": window}
