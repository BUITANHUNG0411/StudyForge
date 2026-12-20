"""Source-only recorded-response adapter used by the desktop smoke test."""
import uuid
from pathlib import Path

NAME = "recorded_adapter"
EXECUTABLE = "recorded_adapter"
DISPLAY_NAME = "Recorded response"
CONTEXT_FLOOR = 100000
_FIXTURE = (Path(__file__).resolve().parent / "fixtures" / "vi_gpio_v15_live"
            / "attempt0.raw.txt")


def detect():
    return {"installed": True, "version": "recorded", "logged_in": True,
            "executable": EXECUTABLE, "error": None}


def list_models():
    return ["recorded-model"]


def available_models():
    return None


def context_window(model=None, log=print):
    return CONTEXT_FLOOR


def run(prompt, lesson_files=None, cancel=None, *, model, tools="", idle_timeout, max_timeout,
        log=print, on_start=None, on_progress=None):
    if on_start is not None:
        on_start()
    return {
        "text": _FIXTURE.read_text(encoding="utf-8"),
        "session_id": f"recorded-{uuid.uuid4().hex[:12]}",
        "context_window": CONTEXT_FLOOR,
        "model": model,
        "tokens": {"input": 1200, "output": 300, "reasoning": 10,
                   "cache_read": 0, "cache_write": 0},
        "usage_reported": True,
        "reported_cost": 0.0,
        "cost_reported": False,
        "auxiliary_requests": None,
        "elapsed_s": 0.01,
    }
