#!/bin/sh
set -eu
APP_DIR="$(CDPATH= cd -- "$(dirname -- "$0")/../share/studyforge" && pwd)"
PYTHONPATH="$APP_DIR${PYTHONPATH:+:$PYTHONPATH}" exec "${STUDYFORGE_PYTHON:-python3}" -m desktop "$@"
