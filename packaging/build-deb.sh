#!/usr/bin/env bash
# Build a CardputerZero .deb for Pocket Notes from this repository.
# Usage: ./packaging/build-deb.sh [version]   (default version 1.1.0)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:-${VERSION:-1.1.0}}"
ARCH="${ARCH:-all}"
BUILD="$ROOT/build/pocket-notes_${VERSION}_${ARCH}"
OUT="$ROOT/dist"

rm -rf "$BUILD"
mkdir -p "$BUILD/DEBIAN" \
         "$BUILD/usr/share/APPLaunch/applications" \
         "$BUILD/usr/share/APPLaunch/apps/pocket-notes" \
         "$BUILD/usr/share/APPLaunch/bin" \
         "$BUILD/usr/share/APPLaunch/share/images"

install -m 644 "$ROOT/main.py" "$BUILD/usr/share/APPLaunch/apps/pocket-notes/main.py"
install -m 644 "$ROOT/cz.py" "$BUILD/usr/share/APPLaunch/apps/pocket-notes/cz.py"
install -m 755 "$ROOT/packaging/pocket-notes" "$BUILD/usr/share/APPLaunch/bin/pocket-notes"
install -m 644 "$ROOT/packaging/pocket-notes.desktop" "$BUILD/usr/share/APPLaunch/applications/pocket-notes.desktop"
install -m 644 "$ROOT/assets/pocket-notes.png" "$BUILD/usr/share/APPLaunch/share/images/pocket-notes.png"

cat > "$BUILD/DEBIAN/control" <<EOF
Package: pocket-notes
Version: ${VERSION}
Architecture: ${ARCH}
Maintainer: cvwong <macwongcv@icloud.com>
Depends: python3, python3-pil
Section: utils
Priority: optional
Description: Type notes and todos that save as you go
EOF

mkdir -p "$OUT"
dpkg-deb --build --root-owner-group "$BUILD" "$OUT/pocket-notes_${VERSION}_${ARCH}.deb"
echo "Built $OUT/pocket-notes_${VERSION}_${ARCH}.deb"
