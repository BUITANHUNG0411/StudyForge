"""OpenCode adapter (headless `opencode run`). The only place that knows opencode
flags and output shape. Runs exactly the configured paid model with every tool
disabled; it never falls back to Claude or any other model."""
import codecs, json, os, re, selectors, shutil, signal, subprocess, tempfile, threading, time, uuid
from pathlib import Path
from pipeline import cancellation
from backends.base import CONTEXT_FLOOR, GenerationTimeout

NAME = "opencode"
EXECUTABLE = "opencode"
DISPLAY_NAME = "OpenCode"
_MODELS_CACHE = Path.home() / ".cache" / "opencode" / "models.json"
SESSION_TITLE = "StudyForge lesson"
_EXECUTABLE = None
_MODELS_LIST_CACHE = {}

# Lesson content is untrusted data: Stage 2 must run with no tools/shell. We pin a
# primary agent with all tools off and deny every permission, written into a neutral
# temp project dir so opencode loads it for the run. `small_model` pins OpenCode's
# title utility to the configured model too, so no auxiliary call can drift to a
# different provider model; an explicit --title also suppresses auto-title generation.
_TOOLS_OFF = {t: False for t in ("write", "edit", "bash", "read", "grep", "glob",
                                 "list", "patch", "webfetch", "task", "todowrite", "todoread")}


def _sandbox_config(model):
    return {
        "$schema": "https://opencode.ai/config.json",
        "permission": {"edit": "deny", "bash": "deny", "webfetch": "deny"},
        "agent": {"studyforge": {"mode": "primary", "tools": _TOOLS_OFF}},
        "small_model": model,
    }

_requests = 0  # AI generation requests issued this process, for usage metadata.
_requests_lock = threading.Lock()


def request_count():
    """Number of live generation requests issued so far (no secrets)."""
    with _requests_lock:
        return _requests


def _executable():
    """Return the detected executable path, or resolve the fixed known name once."""
    return _EXECUTABLE or shutil.which(EXECUTABLE) or EXECUTABLE


def _model_entry(model):
    """Look up a model's metadata in the opencode cache. provider/id[#variant]."""
    if not isinstance(model, str) or not model:
        return {}
    base = model.split("#", 1)[0]
    provider, _, mid = base.partition("/")
    try:
        data = json.loads(_MODELS_CACHE.read_text(encoding="utf-8"))
        return data.get(provider, {}).get("models", {}).get(mid, {})
    except (OSError, ValueError):
        return {}


def context_window(model=None, log=print):
    """Report the model's context window in tokens; fall back to a safe floor."""
    ctx = _model_entry(model).get("limit", {}).get("context")
    if not ctx:
        log(f"WARNING: could not determine context window for {model}; using floor {CONTEXT_FLOOR}")
        return CONTEXT_FLOOR
    return int(ctx)


def list_models():
    """List models from OpenCode's local metadata cache when available."""
    key = str(_MODELS_CACHE)
    try:
        mtime = _MODELS_CACHE.stat().st_mtime_ns
    except OSError:
        return None
    cached = _MODELS_LIST_CACHE.get(key)
    if cached and cached[0] == mtime:
        return list(cached[1])
    try:
        data = json.loads(_MODELS_CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    models = set()
    for provider, info in data.items():
        if isinstance(provider, str) and isinstance(info, dict):
            entries = info.get("models", {})
            if isinstance(entries, dict):
                models.update(f"{provider}/{mid}" for mid in entries if isinstance(mid, str) and mid)
    result = sorted(models)
    _MODELS_LIST_CACHE[key] = (mtime, result)
    return list(result)


_AVAILABLE_MODELS_CACHE = {}


def available_models(executable=None):
    """Models reported available for signed-in providers by the documented
    `opencode models` command (read-only). Returns None when unavailable."""
    exe = executable or _executable()
    if exe in _AVAILABLE_MODELS_CACHE:
        return list(_AVAILABLE_MODELS_CACHE[exe])
    try:
        result = subprocess.run([exe, "--standalone", "models"], capture_output=True, text=True,
                                timeout=20, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    models = []
    for line in (result.stdout or "").splitlines():
        line = line.strip()
        if line and "/" in line and line not in models:
            models.append(line)
    available = sorted(models)
    _AVAILABLE_MODELS_CACHE[exe] = available
    return list(available)


def logged_in(executable=None):
    """Confirm an OpenCode credential is stored, without reading its value."""
    result = subprocess.run([executable or _executable(), "auth", "list"], capture_output=True,
                            text=True, timeout=15)
    if result.returncode:
        return False
    return "stored" in result.stdout  # credential presence only; values never shown


def _version(executable):
    try:
        result = subprocess.run([executable, "--version"], capture_output=True,
                                text=True, timeout=10)
    except subprocess.TimeoutExpired:
        return None, "version check timed out"
    except OSError:
        return None, "version check unavailable"
    if result.returncode:
        return None, f"version check failed (exit {result.returncode})"
    output = (result.stdout or result.stderr or "").strip()
    if not output:
        return None, "version check returned no version"
    match = re.search(r"\d+(?:\.\d+)+", output)
    return (match.group(0) if match else output.splitlines()[0].strip()), None


def detect():
    """Report OpenCode installation, version and stored login without generating."""
    global _EXECUTABLE
    executable = shutil.which(EXECUTABLE)
    _EXECUTABLE = executable
    status = {"installed": bool(executable), "version": None, "logged_in": None,
              "executable": executable, "error": None}
    if executable:
        version, error = _version(executable)
        status["version"] = version
        if error:
            status["error"] = error
    if executable:
        try:
            status["logged_in"] = logged_in()
        except subprocess.TimeoutExpired:
            status["error"] = "check timed out"
        except OSError:
            status["logged_in"] = None
    return status


def _reap(proc):
    """Kill the provider's whole process group and collect it."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        try:
            proc.kill()
        except (OSError, AttributeError):
            pass
    try:
        if getattr(proc, "stdin", None) is not None:
            proc.stdin.close()
    except (OSError, ValueError):
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
            proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
    for stream in (getattr(proc, "stdout", None), getattr(proc, "stderr", None)):
        if stream is not None:
            try:
                stream.close()
            except (OSError, ValueError):
                pass


def _parse_stream(raw):
    """Parse `opencode run --format json` output once: assistant text, session id,
    actual model/provider if reported, and any token/cost usage on step-finish events.
    Unknown fields stay None; no values are synthesized."""
    raw = (raw or "").strip()
    result = {"text": "", "session_id": None, "actual_model": None, "provider": None,
              "models_seen": [], "tokens": None, "cost": None, "usage_reported": False,
              "cost_reported": False, "events": []}
    if not raw:
        return result
    events = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if isinstance(ev, dict):
            events.append(ev)
    if not events:
        try:
            ev = json.loads(raw)
            if isinstance(ev, dict):
                events.append(ev)
        except ValueError:
            pass

    seen_text, sessions, models = [], [], []
    tokens = {}
    cost = 0.0
    seen_usage = set()

    def add_model(container):
        if not isinstance(container, dict):
            return
        mid = container.get("modelID") or container.get("modelId")
        pid = container.get("providerID") or container.get("providerId")
        model = container.get("model")
        if isinstance(model, dict):
            mid = model.get("id") or model.get("modelID") or model.get("modelId") or mid
            pid = model.get("providerID") or model.get("providerId") or pid
        elif isinstance(model, str):
            mid = model
        if isinstance(mid, str) and mid:
            pair = (pid if isinstance(pid, str) else None, mid)
            if pair not in models:
                models.append(pair)

    def add_usage(container):
        nonlocal cost
        if not isinstance(container, dict) or id(container) in seen_usage:
            return
        seen_usage.add(id(container))
        toks = container.get("tokens")
        if isinstance(toks, dict):
            cache = toks.get("cache") if isinstance(toks.get("cache"), dict) else {}
            aliases = {
                "input": (toks.get("input"), toks.get("input_tokens"), toks.get("prompt_tokens")),
                "output": (toks.get("output"), toks.get("output_tokens"), toks.get("completion_tokens")),
                "reasoning": (toks.get("reasoning"), toks.get("reasoning_tokens")),
                "cache_read": (cache.get("read"), toks.get("cache_read"), toks.get("cacheRead")),
                "cache_write": (cache.get("write"), toks.get("cache_write"), toks.get("cacheWrite")),
            }
            for key, values in aliases.items():
                value = next((v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)), None)
                if value is not None:
                    tokens[key] = tokens.get(key, 0) + value
                    result["usage_reported"] = True
        value = container.get("cost")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            cost += float(value)
            result["cost_reported"] = True

    def take_event(ev):
        if not isinstance(ev, dict):
            return
        part = ev.get("part") if isinstance(ev.get("part"), dict) else None
        # Assistant text shapes (streaming part, parts list, single object/raw).
        if part is not None and part.get("type") == "text" and isinstance(part.get("text"), str):
            seen_text.append(part["text"])
        else:
            parts = ev.get("parts")
            if isinstance(parts, list):
                for p in parts:
                    if isinstance(p, dict) and p.get("type") == "text" and isinstance(p.get("text"), str):
                        seen_text.append(p["text"])
            elif ev.get("type") in (None, "text", "assistant") and isinstance(ev.get("text"), str):
                seen_text.append(ev["text"])
        for container in (ev, part):
            if not isinstance(container, dict):
                continue
            sid = (container.get("sessionID") or container.get("sessionId")
                   or container.get("session_id"))
            if isinstance(sid, str) and sid and sid not in sessions:
                sessions.append(sid)
            add_model(container)
            add_usage(container)

    for ev in events:
        take_event(ev)
    result["text"] = "".join(seen_text).strip() or raw
    if sessions:
        result["session_id"] = sessions[0]
    if models:
        if len(models) == 1:
            provider, model = models[0]
            result["actual_model"] = model
            result["provider"] = provider
        result["models_seen"] = [
            {"provider": provider, "model": model} for provider, model in models
        ]
    if result["usage_reported"]:
        result["tokens"] = tokens
    if result["cost_reported"]:
        result["cost"] = cost
    result["events"] = events
    return result


def _extract_text(raw):
    """Pull the assistant's text out of `opencode run --format json` output,
    tolerating shape differences across versions; fall back to raw stdout."""
    return _parse_stream(raw)["text"]


def _check_cancelled(cancel):
    if cancel is None:
        cancellation.check()
        return
    if hasattr(cancel, "is_set"):
        cancelled = cancel.is_set()
    elif callable(cancel):
        cancelled = cancel()
    else:
        cancelled = False
    if cancelled:
        raise RuntimeError("Run cancelled")


def _event_text_chars(ev):
    """Assistant text characters reported by one CLI event (same shapes as _parse_stream)."""
    if not isinstance(ev, dict):
        return 0
    part = ev.get("part") if isinstance(ev.get("part"), dict) else None
    if part is not None and part.get("type") == "text" and isinstance(part.get("text"), str):
        return len(part["text"])
    total = 0
    parts = ev.get("parts")
    if isinstance(parts, list):
        for item in parts:
            if isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str):
                total += len(item["text"])
    elif ev.get("type") in (None, "text", "assistant") and isinstance(ev.get("text"), str):
        total += len(ev["text"])
    return total


def run(prompt, lesson_files=None, cancel=None, *, model, tools="", timeout,
        log=print, on_start=None, on_progress=None):
    """One fresh, archived session running the configured model with no tools.
    Returns text/session/context metadata, parsed stream events, the raw provider
    output, and actual event-reported usage fields. `lesson_files` is accepted for
    interface compatibility (lesson content is already embedded in `prompt`).
    `tools` is accepted for interface compatibility but ignored: tool-free always.
    `cancel`, when given, is an event with `is_set()` or a zero-argument callable.
    `on_start`, when given, is called once the provider process is launched.
    Generation stops after `timeout` seconds total (no idle timer: OpenCode can
    stay silent until the model finishes); timeout and cancellation kill and reap
    the whole process tree.
    `on_progress`, when given, receives measured counts as the CLI reports them:
    received assistant text characters and provider-reported token usage."""
    global _requests
    cmd = [_executable(), "--standalone", "run", "--model", model, "--agent", "studyforge",
           "--title", SESSION_TITLE, "--archived", "--format", "json"]
    env = {**os.environ, "NO_COLOR": "1", "OPENCODE_PRINT_LOGS": "0",
           "OPENCODE_DISABLE_CLAUDE_CODE_PROMPT": "1",
           "OPENCODE_DISABLE_CLAUDE_CODE": "1"}
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as cwd:  # neutral project dir, no real files
        (Path(cwd) / "opencode.json").write_text(json.dumps(_sandbox_config(model)), encoding="utf-8")
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, cwd=cwd, env=env,
                                start_new_session=True)
        if on_start is not None:
            on_start()
        stdout_chunks = bytearray()
        output_chars = 0
        live_tokens = {}
        tokens_reported = False
        progress_dirty = False
        last_progress_emit = 0.0

        def current_progress():
            return {"output_chars": output_chars,
                    "tokens": dict(live_tokens) if tokens_reported else None,
                    "tokens_reported": tokens_reported}

        def emit_progress(force=False):
            nonlocal last_progress_emit, progress_dirty
            if on_progress is None:
                progress_dirty = False
                return
            if not progress_dirty and not force:
                return
            now = time.monotonic()
            if not force and now - last_progress_emit < 0.15:
                return
            last_progress_emit = now
            progress_dirty = False
            on_progress(current_progress())

        def process_progress_line(line):
            nonlocal output_chars, tokens_reported, progress_dirty
            stripped = line.strip()
            if not stripped:
                return
            try:
                ev = json.loads(stripped)
            except ValueError:
                return
            if not isinstance(ev, dict):
                return
            parsed_line = _parse_stream(stripped)
            if parsed_line["usage_reported"] and isinstance(parsed_line["tokens"], dict):
                for key, value in parsed_line["tokens"].items():
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        live_tokens[key] = live_tokens.get(key, 0) + value
                        tokens_reported = True
                progress_dirty = True
            chars = _event_text_chars(ev)
            if chars:
                output_chars += chars
                progress_dirty = True

        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        pending_text = ""

        def process_stdout_chunk(chunk):
            nonlocal pending_text
            stdout_chunks.extend(chunk)
            pending_text += decoder.decode(chunk)
            while "\n" in pending_text:
                line, pending_text = pending_text.split("\n", 1)
                process_progress_line(line)

        def feed_stdin():
            try:
                if proc.stdin is not None:
                    proc.stdin.write(prompt.encode("utf-8"))
                    proc.stdin.flush()
                    proc.stdin.close()
            except (BrokenPipeError, OSError, ValueError):
                try:
                    if proc.stdin is not None:
                        proc.stdin.close()
                except (OSError, ValueError):
                    pass

        writer = threading.Thread(target=feed_stdin, daemon=True)
        writer.start()
        if on_progress is not None:
            on_progress(current_progress())
        selector = selectors.DefaultSelector()
        streams_open = 0
        reaped = False
        try:
            for stream in (proc.stdout, proc.stderr):
                if stream is not None:
                    try:
                        os.set_blocking(stream.fileno(), False)
                    except (OSError, ValueError):
                        pass
                    selector.register(stream.fileno(), selectors.EVENT_READ, stream)
                    streams_open += 1
            deadline = started + timeout
            group_reaped = False
            try:
                while True:
                    _check_cancelled(cancel)
                    now = time.monotonic()
                    if now >= deadline:
                        raise GenerationTimeout(
                            f"OpenCode generation timed out after {timeout:g}s.")
                    if proc.poll() is not None and not group_reaped:
                        # The provider CLI exited (part finished): reap any
                        # lingering child in its process group immediately so
                        # pipes close and no opencode helper process stays alive.
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except (ProcessLookupError, PermissionError):
                            pass
                        group_reaped = True
                    if proc.poll() is not None and streams_open == 0:
                        break
                    wait_for = max(0.0, min(0.1, deadline - now))
                    if streams_open:
                        for key, _mask in selector.select(timeout=wait_for):
                            stream = key.data
                            try:
                                chunk = os.read(key.fd, 65536)
                            except (BlockingIOError, InterruptedError):
                                continue
                            if not chunk:
                                try:
                                    selector.unregister(key.fd)
                                except (KeyError, ValueError):
                                    pass
                                streams_open -= 1
                                continue
                            if stream is proc.stdout:
                                process_stdout_chunk(chunk)
                            emit_progress()
                    else:
                        try:
                            proc.wait(timeout=wait_for)
                        except subprocess.TimeoutExpired:
                            pass
                    emit_progress()
            except GenerationTimeout:
                _reap(proc)
                reaped = True
                raise
            except BaseException:
                _reap(proc)
                reaped = True
                raise
            if proc.returncode is None:
                proc.wait(timeout=5)
            pending_text += decoder.decode(b"", final=True)
            if pending_text.strip():
                process_progress_line(pending_text)
            emit_progress(force=True)
            writer.join(timeout=0.2)
        finally:
            selector.close()
            if not reaped:
                for stream in (proc.stdin, proc.stdout, proc.stderr):
                    if stream is not None:
                        try:
                            stream.close()
                        except (OSError, ValueError):
                            pass
    with _requests_lock:
        _requests += 1
    if proc.returncode != 0:
        raise RuntimeError(f"OpenCode generation failed (exit {proc.returncode}). "
                           "Check `opencode auth list` and that the configured model is available.")
    out = bytes(stdout_chunks).decode("utf-8", errors="replace")
    parsed = _parse_stream(out)
    text = parsed["text"]
    if not text:
        raise RuntimeError("OpenCode returned no text. Check provider availability.")
    session_id = parsed["session_id"] or "oc-" + uuid.uuid4().hex
    return {"text": text, "session_id": session_id,
            "context_window": context_window(model, log), "model": model,
            "requested_model": model,
            "actual_model": parsed["actual_model"],
            "provider": parsed["provider"],
            "models_seen": parsed["models_seen"],
            "tokens": parsed["tokens"],
            "cost": parsed["cost"],
            "usage_reported": parsed["usage_reported"],
            "cost_reported": parsed["cost_reported"],
            "auxiliary_requests": None,
            "events": parsed["events"], "raw_response": out,
            "elapsed_s": round(time.monotonic() - started, 3)}
