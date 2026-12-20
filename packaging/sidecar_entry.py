"""Frozen entry point for the StudyForge local API sidecar used by installers."""
from api.server import main

if __name__ == "__main__":
    raise SystemExit(main())
