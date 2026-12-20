#!/usr/bin/env bash
# Build or reuse the HEAD AppImage and install it for the current user (no sudo).
set -euo pipefail

die() {
  printf 'install-local: %s\n' "$*" >&2
  exit 1
}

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

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
if ! command -v cargo >/dev/null 2>&1 && [ -x "$HOME/.cargo/bin/cargo" ]; then
  export PATH="$HOME/.cargo/bin:$PATH"
fi

version="$(sed -n 's/^version = "\([^"]*\)"$/\1/p' ui/src-tauri/Cargo.toml | head -n 1)"
[ -n "$version" ] || die "could not read app version from ui/src-tauri/Cargo.toml"
commit="$(git rev-parse HEAD)"
short_commit="$(git rev-parse --short=12 HEAD)"

bundle_dir="ui/src-tauri/target/release/bundle/appimage"
built_appimage="$bundle_dir/StudyForge_${version}_amd64.AppImage"
build_stamp="$bundle_dir/.studyforge-build-commit"

clean=1
if [ -n "$(git status --porcelain)" ]; then
  clean=0
fi
reuse=0
if [ "$clean" -eq 1 ] && [ -x "$built_appimage" ] && [ -f "$build_stamp" ] \
    && [ "$(cat "$build_stamp")" = "$commit" ]; then
  reuse=1
fi

if [ "$reuse" -eq 0 ]; then
  echo "Building StudyForge $version ($commit)..."
  (cd ui && npx tauri build --bundles appimage)
  if [ "$clean" -eq 1 ]; then
    mkdir -p -- "$(dirname -- "$build_stamp")"
    printf '%s\n' "$commit" > "$build_stamp"
  else
    rm -f -- "$build_stamp"
  fi
fi
[ -x "$built_appimage" ] || die "built AppImage not found: $built_appimage"

install_dir="$HOME/.local/opt/studyforge"
applications_dir="$HOME/.local/share/applications"
bin_dir="$HOME/.local/bin"
installed_appimage="$install_dir/StudyForge_${version}_${short_commit}_amd64.AppImage"
icon_source="$repo_root/ui/src-tauri/icons/128x128.png"
icon_dest="$install_dir/studyforge.png"
desktop_file="$applications_dir/studyforge.desktop"
link="$bin_dir/studyforge"

[ -f "$icon_source" ] || die "missing app icon: $icon_source"
mkdir -p "$install_dir" "$applications_dir" "$bin_dir"

if [ ! -f "$installed_appimage" ] || ! cmp -s "$built_appimage" "$installed_appimage"; then
  tmp_appimage="$installed_appimage.tmp"
  cp -f -- "$built_appimage" "$tmp_appimage"
  chmod 0755 "$tmp_appimage"
  mv -f -- "$tmp_appimage" "$installed_appimage"
fi
chmod 0755 "$installed_appimage"

if [ ! -f "$icon_dest" ] || ! cmp -s "$icon_source" "$icon_dest"; then
  cp -f -- "$icon_source" "$icon_dest"
fi

# Keep the installed AppImage plus at most one other build for rollback.
kept_previous=""
while IFS= read -r candidate; do
  [ "$candidate" = "$installed_appimage" ] && continue
  if [ -z "$kept_previous" ]; then
    kept_previous="$candidate"
  else
    rm -f -- "$candidate"
  fi
done < <(find "$install_dir" -maxdepth 1 -type f -name 'StudyForge_*.AppImage' -printf '%T@ %p\n' \
  | sort -nr | cut -d' ' -f2-)

tmp_desktop="$desktop_file.tmp"
cat > "$tmp_desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=StudyForge
GenericName=Lesson Study Viewer
Comment=Turn study lessons into clear study material
Exec="$installed_appimage"
Icon=$icon_dest
Terminal=false
Categories=Education;
StartupNotify=true
X-StudyForge-Local=true
EOF
if [ -f "$desktop_file" ] && cmp -s "$tmp_desktop" "$desktop_file"; then
  rm -f -- "$tmp_desktop"
else
  mv -f -- "$tmp_desktop" "$desktop_file"
fi

ln -sfn -- "$installed_appimage" "$link"
refresh_menu_cache

[ -x "$installed_appimage" ] || die "installed AppImage is not executable: $installed_appimage"
[ "$(readlink -- "$link")" = "$installed_appimage" ] || die "unexpected studyforge link target"
grep -Fqx "Exec=\"$installed_appimage\"" "$desktop_file" || die "desktop entry does not point at the installed AppImage"
grep -Fqx "Icon=$icon_dest" "$desktop_file" || die "desktop entry does not use the app icon"
app_count="$(find "$install_dir" -maxdepth 1 -type f -name 'StudyForge_*.AppImage' | wc -l)"
[ "$app_count" -le 2 ] || die "expected at most two installed AppImages, found $app_count"

echo "Installed StudyForge $version (commit $commit)"
echo "AppImage: $installed_appimage"
if [ -n "$kept_previous" ]; then
  echo "Previous for rollback: $kept_previous"
fi
