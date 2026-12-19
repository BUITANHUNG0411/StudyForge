"""Common CLI adapter interface shared by every backend module.

An adapter is a module in ``backends/`` exposing ``detect()``, ``list_models()``,
``context_window()`` and ``run()``. The registry in ``backends/__init__.py`` maps
adapter names to modules; adding a CLI only adds a module and a registry entry.
"""
from typing import Protocol, runtime_checkable

CONTEXT_FLOOR = 32000  # conservative budget floor when a model reports no window


@runtime_checkable
class Adapter(Protocol):
    EXECUTABLE: str

    def detect(self) -> dict:
        """Report installed/version/logged-in status using only CLI status commands."""
        ...

    def list_models(self) -> list[str] | None:
        """Return locally known model ids, or None when listing is unsupported/unavailable."""
        ...

    def context_window(self, model: str, log=print) -> int:
        """Return the model's context window in tokens, falling back to CONTEXT_FLOOR."""
        ...

    def run(self, prompt: str, lesson_files=None, cancel=None, *, model: str,
            tools: str = "", timeout: float, log=print, on_start=None) -> dict:
        """Run one fresh tool-free request and return its parsed result and raw response."""
        ...
