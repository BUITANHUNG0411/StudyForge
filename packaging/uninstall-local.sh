#!/usr/bin/env bash
# Remove exactly what packaging/install-local.sh installed for the current user.
set -euo pipefail

refresh_menu_cache() {
  local tool
  for tool in kbuildsycoca6 kbuildsycoca5; do
    if command -v "$tool" >/dev/null 2>&1; then
      if ! "$tool" --noincremental >/dev/null 2>&1; then
        printf 'warning: %s failed; the KDE menu cache may refresh at next login\n' "$tool" >&2
      fi
      return 0
    fi
  done
}

install_dir="$HOME/.local/opt/studyforge"
desktop_file="$HOME/.local/share/applications/studyforge.desktop"
link="$HOME/.local/bin/studyforge"

if [ -L "$link" ]; then
  case "$(readlink -- "$link")" in
    "$install_dir"/*)
      rm -f -- "$link"
      echo "Removed $link"
      ;;
    *)
      echo "Skipping $link: not managed by install-local.sh" >&2
      ;;
  esac
elif [ -e "$link" ]; then
  echo "Skipping $link: not a symlink created by install-local.sh" >&2
fi

if [ -f "$desktop_file" ] && grep -q '^X-StudyForge-Local=true$' "$desktop_file"; then
  rm -f -- "$desktop_file"
  echo "Removed $desktop_file"
elif [ -e "$desktop_file" ]; then
  echo "Skipping $desktop_file: not managed by install-local.sh" >&2
fi

if [ -d "$install_dir" ]; then
  for file in "$install_dir"/StudyForge_*.AppImage "$install_dir"/StudyForge_*.AppImage.tmp \
      "$install_dir"/studyforge.png "$install_dir"/studyforge.png.tmp; do
    [ -e "$file" ] || continue
    rm -f -- "$file"
  done
  if rmdir -- "$install_dir" 2>/dev/null; then
    echo "Removed $install_dir"
  else
    echo "Warning: $install_dir is not empty; left in place" >&2
  fi
fi

refresh_menu_cache
