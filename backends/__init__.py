"""Adapter registry, detection and explicit selection (no automatic fallback)."""
from . import base, opencode

ADAPTERS = {"opencode": opencode}


def get_adapter(name):
    """Return the registered adapter module for ``name`` or raise a clear error."""
    if not isinstance(name, str) or name not in ADAPTERS:
        known = ", ".join(sorted(ADAPTERS)) or "(none)"
        raise ValueError(f"unknown adapter {name!r}; available adapters: {known}")
    return ADAPTERS[name]


def detect_adapters():
    """Return detection status for every registered adapter, including missing ones.

    Each row has adapter, installed, version, logged_in, executable and error.
    Detection only runs the CLI's own version/status commands and never generates.
    """
    rows = []
    for name, adapter in ADAPTERS.items():
        status = dict(adapter.detect())
        status["adapter"] = name
        rows.append(status)
    return rows


detect = detect_adapters


def validate_model(adapter, model):
    """Validate a model for a registered adapter without falling back to another."""
    module = get_adapter(adapter) if isinstance(adapter, str) else adapter
    name = adapter if isinstance(adapter, str) else getattr(module, "NAME", "adapter")
    if not isinstance(model, str) or not model.strip() or model != model.strip():
        raise ValueError(f"invalid model {model!r} for adapter {name!r}; set [backend].model in config.toml")
    models = module.list_models()
    base = model.split("#", 1)[0]
    if models is not None and base not in models:
        available_fn = getattr(module, "available_models", None)
        available = available_fn() if callable(available_fn) else None
        if not isinstance(available, list) or base not in available:
            raise ValueError(f"unknown model {model!r} for adapter {name!r}")
    return model


def select_adapter(cfg, adapter=None, model=None):
    """Resolve and validate an explicit adapter/model selection.

    ``None`` means use the config default; an explicit empty or unknown value is
    rejected rather than falling back to another CLI or model.
    """
    backend_cfg = cfg.get("backend", {}) if isinstance(cfg, dict) else {}
    name = adapter if adapter is not None else backend_cfg.get("adapter", backend_cfg.get("provider"))
    module = get_adapter(name)
    selected_model = model if model is not None else backend_cfg.get("model")
    validate_model(name, selected_model)
    return name, selected_model, module
