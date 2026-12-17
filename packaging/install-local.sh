#!/bin/sh
# Install StudyForge for the current user (no root needed).
# Usage: packaging/install-local.sh [PREFIX]   (default: ~/.local)
set -eu
SRC="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
PREFIX="${1:-${PREFIX:-$HOME/.local}}"
APP_DIR="$PREFIX/share/studyforge"
BIN_DIR="$PREFIX/bin"
DESKTOP_DIR="$PREFIX/share/applications"
ICON_DIR="$PREFIX/share/icons/hicolor/scalable/apps"

rm -rf "$APP_DIR"
mkdir -p "$APP_DIR" "$BIN_DIR" "$DESKTOP_DIR" "$ICON_DIR"
for item in desktop pipeline backends render profiles samples; do
    cp -R "$SRC/$item" "$APP_DIR/"
done
cp "$SRC/config.toml" "$SRC/CLAUDE.md" "$SRC/requirements.txt" "$APP_DIR/"
find "$APP_DIR" -name '__pycache__' -type d -prune -exec rm -rf {} +
find "$APP_DIR" -name '*.pyc' -delete

install -m 755 "$SRC/packaging/studyforge-launcher.sh" "$BIN_DIR/studyforge"
if [ -n "${PYTHON:-}" ]; then
    RESOLVED="$(command -v "$PYTHON")"
    sed -i "s|:-python3}|:-$RESOLVED}|" "$BIN_DIR/studyforge"
fi
install -m 644 "$SRC/packaging/studyforge.desktop" "$DESKTOP_DIR/studyforge.desktop"
install -m 644 "$SRC/desktop/assets/studyforge.svg" "$ICON_DIR/studyforge.svg"

if command -v desktop-file-validate >/dev/null 2>&1; then
    desktop-file-validate "$DESKTOP_DIR/studyforge.desktop"
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t "$PREFIX/share/icons/hicolor" >/dev/null 2>&1 || true
fi
echo "Installed StudyForge 0.1.0 to $PREFIX"
echo "Launch with: $BIN_DIR/studyforge  (or StudyForge in your application launcher)"
