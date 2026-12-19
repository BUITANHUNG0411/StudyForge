"""Preflight check: report what is present/missing. Exit 1 if anything required is missing."""
import shutil, subprocess, sys, tomllib
from typing import NamedTuple
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backends import get_adapter

ROOT = Path(__file__).resolve().parent.parent

class Check(NamedTuple):
    label: str
    ok: bool
    required: bool
    detail: str


def probe(action):
    try:
        return action(), ""
    except subprocess.TimeoutExpired:
        return None, "check timed out"
    except (OSError, subprocess.CalledProcessError) as error:
        return None, f"check unavailable ({type(error).__name__})"


def _opencode_global_entries():
    base = Path.home() / ".config" / "opencode"
    found = []
    for name in ("AGENTS.md", "opencode.json", "opencode.jsonc"):
        candidate = base / name
        if candidate.exists() or candidate.is_symlink():
            found.append(f"~/.config/opencode/{name}")
    return found


def checks():
    """Yield preflight results in display order without printing or exiting."""
    cfg = tomllib.loads((ROOT / "config.toml").read_text())
    yield Check("python>=3.11", sys.version_info >= (3, 11), True, sys.version.split()[0])
    backend_cfg = cfg.get("backend", {})
    adapter_name = backend_cfg.get("adapter") or backend_cfg.get("provider") or "opencode"
    try:
        adapter = get_adapter(adapter_name)
    except ValueError as error:
        yield Check("backend adapter configured", False, True, str(error))
        adapter = None
    status = None
    if adapter is not None:
        installed, detail = probe(adapter.detect)
        status = installed if isinstance(installed, dict) else {"error": detail or "check failed",
                                                                "installed": False}
        executable = getattr(adapter, "EXECUTABLE", adapter_name)
        path = status.get("executable") or shutil.which(executable)
        yield Check(executable, bool(status.get("installed")), True, path or "")
        label = getattr(adapter, "DISPLAY_NAME", adapter_name) + " login"
        logged_in = status.get("logged_in")
        login_detail = status.get("error") or ("" if logged_in else f"run `{executable} auth login`")
        yield Check(label, bool(logged_in), True, detail or login_detail)
        if adapter_name == "opencode":
            global_entries = _opencode_global_entries()
            yield Check(
                "OpenCode global instructions/config", not global_entries, False,
                "none found" if not global_entries else
                "found " + ", ".join(global_entries) + "; generation may load them",
            )
    model = backend_cfg.get("model", "")
    yield Check("backend model configured", bool(model), True, model or "set [backend].model in config.toml")
    sample = next((ROOT / "samples").glob("**/*.md"), None)
    yield Check("sample lesson under samples/", bool(sample), True, str(sample or ""))


def main():
    bad = False
    for row in checks():
        mark = "OK" if row.ok else ("MISSING" if row.required else "warn")
        print(f"[{mark:7}] {row.label} {row.detail}")
        bad |= row.required and not row.ok
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
