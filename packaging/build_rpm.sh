#!/bin/sh
# Build a noarch Fedora RPM from the current checkout into build/rpm/.
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
VERSION="0.1.0"
TOP="${RPMBUILD_DIR:-$ROOT/build/rpm}"
mkdir -p "$TOP/BUILD" "$TOP/RPMS" "$TOP/SOURCES" "$TOP/SPECS" "$TOP/SRPMS"
TARBALL="$TOP/SOURCES/studyforge-$VERSION.tar.gz"
rm -f "$TARBALL"
tar --exclude='__pycache__' --exclude='*.pyc' \
    --transform "s,^,studyforge-$VERSION/," \
    -czf "$TARBALL" -C "$ROOT" \
    desktop pipeline backends render profiles samples packaging \
    config.toml CLAUDE.md requirements.txt README.md
rpmbuild --define "_topdir $TOP" -ba "$ROOT/packaging/studyforge.spec"
echo "RPMs:"
find "$TOP/RPMS" -name '*.rpm' -print
