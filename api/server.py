"""Thin local HTTP/SSE API over pipeline/ and backends/."""
import argparse
import hmac
import importlib
import json
import os
import re
import secrets
import sys
import threading
import tomllib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import backends
from api import contracts as api_contracts
from api.runs import (RunActive, RunAssetNotFound, RunDeleteRefused, RunManager, RunModeUnavailable,
                      RunNotReady, RunNotFound, RunRetryUnavailable, TERMINAL_KINDS)

ROOT = Path(__file__).resolve().parent.parent
_RUN_PATH = re.compile(r"^/runs/(run-[0-9a-f]{8,32})$")
_RUN_ACTION = re.compile(r"^/runs/(run-[0-9a-f]{8,32})/(events|cancel|result|retry-failed-parts|generate-other)$")
_RUN_ASSET = re.compile(r"^/runs/(run-[0-9a-f]{8,32})/assets/(.+)$")


def running_from_source():
    """True only for a source checkout, not a packaged/frozen sidecar."""
    return (not getattr(sys, "frozen", False)
            and not os.environ.get("STUDYFORGE_PACKAGED")
            and (ROOT / "pipeline").is_dir()
            and Path(__file__).resolve().parent == (ROOT / "api").resolve())


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class ApiServer:
    def __init__(self, *, token, input_roots=(ROOT,), development=False,
                 allowed_origin=None, output_root=None, manager=None, shell_token=None):
        if not isinstance(token, str) or not token:
            raise ValueError("a per-launch API token is required")
        if shell_token is not None:
            if not isinstance(shell_token, str) or not shell_token:
                raise ValueError("shell token must be a non-empty string")
            if shell_token == token:
                raise ValueError("shell token must differ from the viewer token")
        self.token = token
        self.shell_token = shell_token
        self.input_roots = tuple(Path(root).resolve() for root in input_roots)
        if not self.input_roots:
            raise ValueError("at least one allowed input root is required")
        for root in self.input_roots:
            if not root.is_dir():
                raise ValueError("allowed input root must be an existing directory")
        self.development = bool(development)
        if self.development and not running_from_source():
            raise ValueError("--development is only allowed when started from source")
        self.allowed_origin = self._origin(allowed_origin)
        self.manager = manager or RunManager(output_root=output_root)
        self.output_root = self.manager.output_root
        self.max_body_bytes = int(self._config().get("api", {}).get("max_body_bytes", 1_000_000))
        self._shell_paths = set()
        self._shell_lock = threading.Lock()
        self._httpd = None

    @staticmethod
    def _config():
        return tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))

    @staticmethod
    def _origin(value):
        if value is None:
            return None
        if not isinstance(value, str) or not value or value == "*":
            raise ValueError("allowed origin must be one exact http(s) or tauri://localhost origin, never '*'")
        parts = urlsplit(value)
        if parts.path not in ("", "/") or parts.query or parts.fragment:
            raise ValueError("allowed origin must be one exact http(s) or tauri://localhost origin")
        if parts.scheme == "tauri" and parts.netloc == "localhost":
            return "tauri://localhost"
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError("allowed origin must be one exact http(s) or tauri://localhost origin")
        return f"{parts.scheme}://{parts.netloc}"

    def _validated_lesson_path(self, raw):
        if not isinstance(raw, str) or not raw or "\x00" in raw:
            raise ApiError(400, "invalid_path", "lesson path is invalid")
        path = Path(raw).expanduser()
        if not path.is_absolute():
            raise ApiError(400, "invalid_path", "lesson path must be absolute")
        if ".." in path.parts:
            raise ApiError(400, "invalid_path", "lesson path cannot contain parent components")
        if path.is_symlink():
            raise ApiError(400, "invalid_path", "lesson path cannot be a symlink")
        try:
            resolved = path.resolve(strict=True)
        except (OSError, RuntimeError):
            raise ApiError(400, "invalid_path", "lesson path does not exist") from None
        if not resolved.is_file() or resolved.suffix.lower() != ".md":
            raise ApiError(400, "invalid_path", "select a single Markdown lesson file")
        return resolved

    def _resolve_path(self, raw):
        resolved = self._validated_lesson_path(raw)
        if self.development:
            if not any(resolved == root or resolved.is_relative_to(root) for root in self.input_roots):
                raise ApiError(403, "path_not_allowed", "lesson path is outside allowed inputs")
            return resolved
        with self._shell_lock:
            allowed = resolved in self._shell_paths
        if not allowed:
            raise ApiError(
                403, "local_paths_disabled",
                "lesson paths must be provided by the desktop shell; "
                "typed local lesson paths require --development when started from source")
        return resolved

    def register_shell_path(self, payload):
        try:
            api_contracts.validate(payload, "shell_path_request")
        except ValueError as exc:
            raise ApiError(400, "invalid_request", str(exc)) from None
        resolved = self._validated_lesson_path(payload["path"])
        with self._shell_lock:
            self._shell_paths.add(resolved)
        return {"schema_version": 1, "path": str(resolved)}

    def _adapters(self):
        configured = self._config().get("backend", {})
        default_adapter = configured.get("adapter")
        default_model = configured.get("model")
        rows = []
        for status in backends.detect_adapters():
            name = status["adapter"]
            module = backends.get_adapter(name)
            models = module.list_models()
            available_fn = getattr(module, "available_models", None)
            available = available_fn() if callable(available_fn) else None
            if isinstance(available, list):
                available = [item for item in available if isinstance(item, str) and item]
            else:
                available = None
            if isinstance(models, list):
                known = [item for item in models if isinstance(item, str) and item]
                if available:
                    for item in available:
                        if item not in known:
                            known.append(item)
                models = sorted(known)
            elif models is None and available is not None:
                models = sorted(available)
            else:
                models = None
            if isinstance(models, list) and name == default_adapter and default_model in models:
                models.remove(default_model)
                models.insert(0, default_model)
            signed_in_providers = None
            if available is not None:
                signed_in_providers = sorted({
                    item.split("/", 1)[0] for item in available if "/" in item
                })
            rows.append({
                "adapter": name,
                "installed": bool(status.get("installed")),
                "version": status.get("version"),
                "logged_in": status.get("logged_in"),
                "models": models,
                "signed_in_providers": signed_in_providers,
                "error": status.get("error"),
            })
        rows.sort(key=lambda row: row["adapter"] != default_adapter)
        return {"schema_version": 1, "adapters": rows}

    def start_run(self, payload):
        try:
            api_contracts.validate(payload, "run_request")
        except ValueError as exc:
            raise ApiError(400, "invalid_request", str(exc)) from None
        try:
            backends.select_adapter({}, payload["adapter"], payload["model"])
        except ValueError as exc:
            raise ApiError(400, "invalid_selection", str(exc)) from None
        lesson_path = self._resolve_path(payload["path"])
        run = self.manager.start(lesson_path, payload["adapter"], payload["model"],
                                 mode=payload.get("mode", "summary"),
                                 parallel_parts=payload.get("parallel_parts"))
        return {"schema_version": 1, "run": run}

    def retry_failed_parts(self, run_id):
        info = self.manager.retry_info(run_id)
        lesson_path = self._resolve_path(str(info["source_path"]))
        try:
            backends.select_adapter({}, info["adapter"], info["model"])
        except ValueError as exc:
            raise ApiError(400, "invalid_selection", str(exc)) from None
        run = self.manager.start(lesson_path, info["adapter"], info["model"],
                                 retry_from=info["run_dir"], mode=info.get("mode", "full"),
                                 parallel_parts=info.get("parallel_parts"))
        return {"schema_version": 1, "run": run}

    def start_other_mode(self, run_id, payload):
        try:
            api_contracts.validate(payload, "run_mode_request")
        except ValueError as exc:
            raise ApiError(400, "invalid_request", str(exc)) from None
        info = self.manager.other_mode_info(run_id)
        lesson_path = self._resolve_path(str(info["source_path"]))
        try:
            backends.select_adapter({}, info["adapter"], info["model"])
        except ValueError as exc:
            raise ApiError(400, "invalid_selection", str(exc)) from None
        run = self.manager.start(lesson_path, info["adapter"], info["model"],
                                 mode=payload["mode"], parallel_parts=info.get("parallel_parts"))
        return {"schema_version": 1, "run": run}

    def make_server(self, host="127.0.0.1", port=0):
        if host != "127.0.0.1":
            raise ValueError("the local API only binds 127.0.0.1")
        httpd = ThreadingHTTPServer((host, port), _Handler)
        httpd.daemon_threads = True
        httpd.api = self
        self._httpd = httpd
        return httpd

    def close(self):
        if self._httpd is not None:
            self._httpd.server_close()
            self._httpd = None
        self.manager.close()


class _Handler(BaseHTTPRequestHandler):
    server_version = "StudyForgeAPI/1"
    sys_version = ""

    def log_message(self, fmt, *args):
        return

    @property
    def api(self):
        return self.server.api

    def _add_cors(self):
        origin = self.headers.get("Origin")
        if self.api.allowed_origin and origin == self.api.allowed_origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")

    def _send_json(self, status, obj, definition):
        api_contracts.validate(obj, definition)
        body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self._add_cors()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.wfile.flush()

    def _send_error(self, status, code, message):
        self._send_json(status, {"schema_version": 1, "error": {"code": code, "message": message}}, "error")

    def _send_bytes(self, data, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; sandbox")
        self._add_cors()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)
        self.wfile.flush()

    def _bearer_matches(self, expected):
        header = self.headers.get("Authorization", "")
        scheme, _, value = header.partition(" ")
        try:
            return scheme.lower() == "bearer" and bool(value) and hmac.compare_digest(
                value.encode("utf-8"), expected.encode("utf-8"))
        except UnicodeError:
            return False

    def _authorized(self):
        if not self._bearer_matches(self.api.token):
            self._send_error(401, "unauthorized", "invalid or missing token")
            return False
        return True

    def _shell_authorized(self):
        if self.api.shell_token is None or not self._bearer_matches(self.api.shell_token):
            self._send_error(401, "unauthorized", "invalid or missing token")
            return False
        return True

    def _read_json(self):
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise ApiError(400, "invalid_request", "request body is required")
        try:
            length = int(raw_length)
        except ValueError:
            raise ApiError(400, "invalid_request", "invalid Content-Length") from None
        if length < 0 or length > self.api.max_body_bytes:
            raise ApiError(413, "request_too_large", "request body is too large")
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ApiError(400, "invalid_request", "request body is incomplete")
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise ApiError(400, "invalid_json", "request body must be valid JSON") from None
        return value

    def _stream_events(self, run_id):
        self.api.manager.get(run_id)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self._add_cors()
        self.end_headers()
        after = 0
        try:
            while True:
                batch, terminal = self.api.manager.wait_events(run_id, after, timeout=0.5)
                for event in batch:
                    data = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
                    chunk = f"id: {event['seq']}\nevent: {event['kind']}\ndata: {data}\n\n".encode("utf-8")
                    self.wfile.write(chunk)
                    self.wfile.flush()
                    after = event["seq"] + 1
                if batch and batch[-1]["kind"] in TERMINAL_KINDS:
                    return
                if terminal and not batch:
                    return
        except (BrokenPipeError, ConnectionResetError):
            return

    def _dispatch(self, method):
        try:
            if (method == "OPTIONS" and self.api.allowed_origin
                    and self.headers.get("Origin") == self.api.allowed_origin
                    and self.headers.get("Access-Control-Request-Method")):
                self.send_response(204)
                self._add_cors()
                self.end_headers()
                return
            path = urlsplit(self.path).path
            if path == "/shell/lesson-path":
                if self.api.shell_token is None:
                    self._send_error(404, "not_found", "unknown endpoint")
                    return
                if method != "POST":
                    self._send_error(405, "method_not_allowed", "method not allowed")
                    return
                if not self._shell_authorized():
                    return
                self._send_json(200, self.api.register_shell_path(self._read_json()),
                                "shell_path_response")
                return
            if not self._authorized():
                return
            if method == "OPTIONS":
                if self.api.allowed_origin and self.headers.get("Origin") == self.api.allowed_origin:
                    self.send_response(204)
                    self._add_cors()
                    self.end_headers()
                else:
                    self._send_error(405, "method_not_allowed", "method not allowed")
                return
            if method not in ("GET", "POST", "DELETE"):
                self._send_error(405, "method_not_allowed", "method not allowed")
                return
            if method == "GET" and path == "/health":
                self._send_json(200, {"schema_version": 1, "status": "ok"}, "health")
                return
            if method == "GET" and path == "/adapters":
                self._send_json(200, self.api._adapters(), "adapters")
                return
            if method == "GET" and path == "/runs":
                self._send_json(200, {"schema_version": 1, "runs": self.api.manager.runs()},
                                "runs_response")
                return
            if method == "POST" and path == "/runs":
                result = self.api.start_run(self._read_json())
                self._send_json(202, result, "run_response")
                return
            match = _RUN_ASSET.fullmatch(path)
            if match and method == "GET":
                run_id, raw_asset = match.groups()
                try:
                    data, content_type = self.api.manager.asset(run_id, unquote(raw_asset))
                except RunAssetNotFound:
                    raise ApiError(404, "not_found", "run asset not found") from None
                self._send_bytes(data, content_type)
                return
            match = _RUN_PATH.fullmatch(path)
            if match and method == "GET":
                self._send_json(200, {"schema_version": 1,
                                      "run": self.api.manager.get(match.group(1))}, "run_response")
                return
            if match and method == "DELETE":
                self._send_json(200, self.api.manager.delete(match.group(1)), "run_delete_response")
                return
            match = _RUN_ACTION.fullmatch(path)
            if match:
                run_id, action = match.groups()
                if action == "cancel" and method == "POST":
                    self._send_json(202, {"schema_version": 1,
                                          "run": self.api.manager.cancel(run_id)}, "run_response")
                    return
                if action == "result" and method == "GET":
                    self._send_json(200, self.api.manager.result(run_id), "run_result")
                    return
                if action == "events" and method == "GET":
                    self._stream_events(run_id)
                    return
                if action == "retry-failed-parts" and method == "POST":
                    self._send_json(202, self.api.retry_failed_parts(run_id), "run_response")
                    return
                if action == "generate-other" and method == "POST":
                    self._send_json(202, self.api.start_other_mode(run_id, self._read_json()),
                                    "run_response")
                    return
            self._send_error(404, "not_found", "unknown endpoint")
        except ApiError as exc:
            self._send_error(exc.status, exc.code, exc.message)
        except RunNotFound:
            self._send_error(404, "run_not_found", "unknown run")
        except RunNotReady:
            self._send_error(409, "run_not_ready", "run has no validated result")
        except RunActive:
            self._send_error(409, "run_active", "run is still active")
        except RunDeleteRefused:
            self._send_error(400, "delete_refused", "run directory cannot be deleted safely")
        except RunRetryUnavailable:
            self._send_error(409, "retry_unavailable", "run has no failed parts to retry")
        except RunModeUnavailable:
            self._send_error(409, "mode_unavailable", "run has no validated result to regenerate")
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            if not self.wfile.closed:
                try:
                    self._send_error(500, "internal_error", "internal server error")
                except Exception:
                    pass

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_OPTIONS(self):
        self._dispatch("OPTIONS")

    def do_HEAD(self):
        self._dispatch("HEAD")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def do_PATCH(self):
        self._dispatch("PATCH")

    def __getattr__(self, name):
        if name.startswith("do_"):
            return lambda: self._dispatch(name[3:])
        raise AttributeError(name)


def _install_test_adapter():
    """Source-only smoke-test adapter hook; ignored in packaged builds."""
    name = os.environ.get("STUDYFORGE_TEST_ADAPTER")
    if not name:
        return
    if not running_from_source():
        raise ValueError("STUDYFORGE_TEST_ADAPTER is only allowed when started from source")
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        raise ValueError("invalid test adapter name")
    module = importlib.import_module(f"tests.{name}")
    backends.ADAPTERS.clear()
    backends.ADAPTERS[name] = module


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the StudyForge local API on 127.0.0.1.")
    parser.add_argument("--port", type=int, default=0, help="port to bind (default: ephemeral)")
    parser.add_argument("--token", help="per-launch token (default: generate randomly)")
    parser.add_argument("--development", action="store_true",
                        help="allow typed local lesson paths; source checkouts only")
    parser.add_argument("--input-root", action="append", default=None,
                        help="allowed input directory (repeatable; default: repository root)")
    parser.add_argument("--allowed-origin", help="one exact viewer origin for CORS; never '*'")
    parser.add_argument("--output-root", help="run output directory (default: out/)")
    args = parser.parse_args(argv)
    token = args.token or secrets.token_urlsafe(32)
    shell_token = os.environ.get("STUDYFORGE_SHELL_TOKEN") or None
    try:
        _install_test_adapter()
        api = ApiServer(token=token, input_roots=args.input_root or [ROOT],
                        development=args.development, allowed_origin=args.allowed_origin,
                        output_root=args.output_root, shell_token=shell_token)
        httpd = api.make_server(port=args.port)
    except (ValueError, ImportError) as exc:
        parser.error(str(exc))
    host, port = httpd.server_address[:2]
    print(json.dumps({"url": f"http://{host}:{port}", "token": token}), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        api.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
