#!/usr/bin/env bash
# Builds Sheetly's PDF engine: webmscore (MuseScore v4.7.7 + its WebAssembly layer) with our patches, inside the
# toolchain of ./Dockerfile. Writes webmscore.lib.js, webmscore.lib.wasm and webmscore.lib.data to <out dir>.
#
#   build.sh <webmscore source dir> <patches dir> <out dir>
#
# The source dir is never changed: it is copied to $BUILD_DIR (default /build/src) and built there.
# CCACHE_LINK=<dir> keeps the compiler cache in <dir> (web/Makefile always uses <source>/.ccache).
set -euo pipefail
SRC_IN=$(realpath "$1")
PATCHES=$(realpath "$2")
mkdir -p "$3"
OUT=$(realpath "$3")
QT_VER=${QT_VER:-6.10.2}
BUILD=${BUILD_DIR:-/build/src}

rm -rf "$BUILD" && mkdir -p "$BUILD"
cp -a "$SRC_IN"/. "$BUILD"/
cd "$BUILD"
for p in "$PATCHES"/*.patch; do
  echo "applying $(basename "$p")"
  git apply --whitespace=nowarn "$p"
done
# The text fallback desktop MuseScore gets from a Linux system (fontconfig sans-serif = DejaVu Sans).
mkdir -p fonts/dejavu
cp /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf fonts/dejavu/
qt_wasm=/opt/qt/$QT_VER/wasm_singlethread
cp -r buildscripts/qt/* "$qt_wasm"/
find "$qt_wasm"/lib/cmake/Qt6Gui/ -name 'Qt6QWasmIntegration*' -delete
if [ -n "${CCACHE_LINK:-}" ]; then
  mkdir -p "$CCACHE_LINK"
  rm -rf .ccache && ln -s "$CCACHE_LINK" .ccache
fi

# shellcheck disable=SC1091
source /opt/emsdk/emsdk_env.sh >/dev/null
export QT6_ROOT=/opt/qt/$QT_VER
cd web-public
npm i --no-audit --no-fund
npm run build:no-clean
cp webmscore.lib.js webmscore.lib.wasm webmscore.lib.data "$OUT"/
cd "$OUT" && sha256sum webmscore.lib.js webmscore.lib.wasm webmscore.lib.data
