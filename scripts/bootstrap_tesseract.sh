#!/usr/bin/env bash
# Install Tesseract + Slovak trained data into a user-writable directory.
# No sudo/root access is required; Debian package files are unpacked locally.
set -euo pipefail

PREFIX="${1:-$HOME/.local/opt/tesseract}"
ROOT="$PREFIX/root"
ARCH="$(dpkg --print-architecture)"
case "$ARCH" in
  arm64) MULTIARCH="aarch64-linux-gnu" ;;
  amd64) MULTIARCH="x86_64-linux-gnu" ;;
  *) echo "Unsupported Debian architecture: $ARCH" >&2; exit 2 ;;
esac
BIN="$ROOT/usr/bin/tesseract"
DATA_DIR="$(find "$ROOT/usr/share" -type f -name slk.traineddata -printf '%h\n' 2>/dev/null | head -1 || true)"

if [ ! -x "$BIN" ] || [ -z "$DATA_DIR" ]; then
  mkdir -p "$PREFIX/debs" "$ROOT"
  cd "$PREFIX/debs"
  PACKAGES="$(apt-cache depends --recurse --no-recommends --no-suggests --no-conflicts --no-breaks --no-replaces --no-enhances tesseract-ocr tesseract-ocr-slk | awk '$1 == "Depends:" {print $2}' | grep -v '^[<]' | sort -u)"
  # Download the complete dependency closure, then unpack without changing the OS.
  apt-get download tesseract-ocr tesseract-ocr-slk $PACKAGES
  for package in ./*.deb; do dpkg-deb -x "$package" "$ROOT"; done
  DATA_DIR="$(find "$ROOT/usr/share" -type f -name slk.traineddata -printf '%h\n' | head -1)"
fi

export LD_LIBRARY_PATH="$ROOT/usr/lib/$MULTIARCH:$ROOT/lib/$MULTIARCH:${LD_LIBRARY_PATH:-}"
export TESSDATA_PREFIX="$DATA_DIR"
export PATH="$ROOT/usr/bin:$PATH"

"$BIN" --version
"$BIN" --list-langs | tee "$PREFIX/languages.txt"
grep -Fxq "slk" "$PREFIX/languages.txt" || { echo "Slovak Tesseract data (slk) is missing." >&2; exit 3; }

if [ -n "${GITHUB_ENV:-}" ]; then
  printf 'LD_LIBRARY_PATH=%s\nTESSDATA_PREFIX=%s\n' "$LD_LIBRARY_PATH" "$TESSDATA_PREFIX" >> "$GITHUB_ENV"
fi
if [ -n "${GITHUB_PATH:-}" ]; then
  printf '%s\n' "$ROOT/usr/bin" >> "$GITHUB_PATH"
fi
echo "Tesseract user-space installation ready: $BIN"
