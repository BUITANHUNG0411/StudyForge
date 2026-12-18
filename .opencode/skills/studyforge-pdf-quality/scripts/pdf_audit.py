#!/usr/bin/env python3
"""Project skill entry point; audit logic lives in pipeline/pdf_audit.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline import pdf_audit as _pdf_audit  # noqa: E402

for _name, _value in vars(_pdf_audit).items():
    if not (_name.startswith("__") and _name.endswith("__")):
        globals()[_name] = _value
del _name, _value

if __name__ == "__main__":
    raise SystemExit(_pdf_audit.main())
