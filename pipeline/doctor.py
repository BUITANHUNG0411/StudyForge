"""Preflight check: report what is present/missing. Exit 1 if anything required is missing."""
import shutil, subprocess, sys, tomllib
from typing import NamedTuple
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backends import opencode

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


def checks():
    """Yield preflight results in display order without printing or exiting."""
    cfg = tomllib.loads((ROOT / "config.toml").read_text())
    yield Check("python>=3.11", sys.version_info >= (3, 11), True, sys.version.split()[0])
    for name in ("opencode",):
        path = shutil.which(name)
        yield Check(name, bool(path), True, path or "")
    logged_in, detail = probe(opencode.logged_in)
    yield Check("OpenCode login", bool(logged_in), True, detail or ("" if logged_in else "run `opencode auth login`"))
    model = cfg.get("backend", {}).get("model", "")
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
