"""Common CLI adapter interface shared by every backend module.

An adapter is a module in ``backends/`` exposing ``detect()``, ``list_models()``,
``context_window()`` and ``run()``. The registry in ``backends/__init__.py`` maps
adapter names to modules; adding a CLI only adds a module and a registry entry.
"""
from typing import Protocol, runtime_checkable

CONTEXT_FLOOR = 32000  # conservative budget floor when a model reports no window


class GenerationTimeout(RuntimeError):
    """Raised when one generation request exceeds its total timeout."""


@runtime_checkable
class Adapter(Protocol):
    EXECUTABLE: str

    def detect(self) -> dict:
        """Report installed/version/logged-in status using only CLI status commands."""
        ...

    def list_models(self) -> list[str] | None:
        """Return locally known model ids, or None when listing is unsupported/unavailable."""
        ...

    def available_models(self) -> list[str] | None:
        """Return model ids from signed-in providers when reported by the CLI, else None."""
        ...

    def context_window(self, model: str, log=print) -> int:
        """Return the model's context window in tokens, falling back to CONTEXT_FLOOR."""
        ...

    def run(self, prompt: str, lesson_files=None, cancel=None, *, model: str,
            tools: str = "", timeout: float, log=print,
            on_start=None, on_progress=None) -> dict:
        """Run one fresh tool-free request and return its parsed result and raw response.

        Stop on cancel or after `timeout` seconds total, always reaping the
        process tree. There is no idle timer: some CLIs (OpenCode) stay silent
        while the model generates and return the answer at the end.
        `on_progress`, when given, receives measured CLI-reported progress counts
        (received output characters and token usage when the CLI reports it).
        """
        ...
