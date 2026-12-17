#!/bin/sh
# Remove a user-local StudyForge installation.
# Usage: packaging/uninstall-local.sh [PREFIX]   (default: ~/.local)
set -eu
PREFIX="${1:-${PREFIX:-$HOME/.local}}"
rm -f "$PREFIX/bin/studyforge"
rm -f "$PREFIX/share/applications/studyforge.desktop"
rm -f "$PREFIX/share/icons/hicolor/scalable/apps/studyforge.svg"
rm -rf "$PREFIX/share/studyforge"
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$PREFIX/share/applications" >/dev/null 2>&1 || true
fi
echo "Removed StudyForge from $PREFIX"
