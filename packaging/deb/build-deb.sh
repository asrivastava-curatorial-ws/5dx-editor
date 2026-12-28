#!/usr/bin/env bash
# build-deb.sh - builds the package for Ubuntu 24.04 and later (Kubuntu, Xubuntu, Linux Mint 22, Debian 13 ...).
#
#   sudo apt install python3-pip binutils file dpkg-dev
#   packaging/deb/build-deb.sh                    -> dist/5dx-editor_<version>_amd64.deb
#   sudo apt install ./dist/5dx-editor_*_amd64.deb
#
#   WITHOUT_MODELS=1    leave out the two scene models (203 MB): no scene detection, everything else unchanged
#   MODELS_DIR=/path    take the scene models from this folder (packaging/models/build_models.py) instead of
#                       building them, which downloads 720 MB once
#   WITHOUT_PYAV=1      leave out PyAV (FFmpeg libraries with GPL parts); the sound track is then read with ffmpeg
#   OFFLINE=1           use only what is in the cache    CACHE=  WORK=  OUT_DIR=    other folders
#   PYTHON_DEBS=/path   take Ubuntu's three Python packages from this folder instead of "apt-get download"
#   SKIP_TEST=1         do not try the finished package
#
# Everything is in /opt/5dx-editor: the program, every Python package it needs (the versions of
# packaging/appimage/requirements.lock) and a Python of its own - taken from the packages of Ubuntu 24.04, so that
# a later Ubuntu with another Python does not break it. From the system it takes OpenGL, X11 or Wayland, fonts
# and the like; the package names them, so apt installs what is missing.
# For other Linux systems there is the AppImage (packaging/appimage/).
set -euo pipefail
umask 022

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
# shellcheck source-path=SCRIPTDIR source=../trim.sh
. "$ROOT/packaging/trim.sh"

NAME=5dx-editor
VERSION="$(tr -d '[:space:]' < "$ROOT/VERSION")"
LOCK="$ROOT/packaging/appimage/requirements.lock"
CACHE="${CACHE:-$HERE/cache}"
WORK="${WORK:-$HERE/build}"
OUT_DIR="${OUT_DIR:-$ROOT/dist}"
OFFLINE="${OFFLINE:-0}"
SKIP_TEST="${SKIP_TEST:-0}"
WITHOUT_PYAV="${WITHOUT_PYAV:-0}"
WITHOUT_MODELS="${WITHOUT_MODELS:-0}"
MODELS_DIR="${MODELS_DIR:-}"
MODELS_CACHE="${MODELS_CACHE:-$CACHE/models}"
ONNX_TOOL=("onnx==1.23.2" "ml-dtypes==0.6.0")     # needed to write the picture model's file; not in the package
PYTHON_DEBS="${PYTHON_DEBS:-}"
PYTHON_PACKAGES=(python3.12-minimal libpython3.12-minimal libpython3.12-stdlib)
SYSTEM_PYTHON=/usr/bin/python3.12

die() { echo "build-deb: error: $*" >&2; exit 1; }
step() { echo "==> $*"; }

for tool in dpkg dpkg-deb objdump file tar md5sum gzip; do
  command -v "$tool" >/dev/null || die "missing build tool: $tool (sudo apt install binutils file dpkg-dev)"
done
[ "$(dpkg --print-architecture)" = amd64 ] || die "this script builds amd64 packages; this machine is $(dpkg --print-architecture)"
[ -x "$SYSTEM_PYTHON" ] || die "no $SYSTEM_PYTHON: build on Ubuntu 24.04 (in a container, if need be)"
"$SYSTEM_PYTHON" -m pip --version >/dev/null 2>&1 || die "Python has no pip (sudo apt install python3-pip)"
export PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INPUT=1 PYTHONNOUSERSITE=1 PIP_CONFIG_FILE=/dev/null PIP_ROOT_USER_ACTION=ignore
unset PIP_INDEX_URL PIP_EXTRA_INDEX_URL PIP_FIND_LINKS PYTHONPATH PYTHONHOME
pip() { "$SYSTEM_PYTHON" -m pip "$@"; }

STAGE="$WORK/root"                                 # what the package puts into the system
APP="$STAGE/opt/$NAME"
PYLIB="$APP/lib/python3.12"
SITE="$PYLIB/dist-packages"                        # (where Ubuntu's Python looks for packages)
rm -rf "$WORK"
mkdir -p "$CACHE/wheels" "$OUT_DIR" "$WORK/src" "$WORK/own" "$APP/bin" "$PYLIB" "$STAGE/DEBIAN"

step "packages (versions from requirements.lock)"
if [ "$OFFLINE" != 1 ]; then
  pip download --quiet --only-binary=:all: --no-deps --dest "$CACHE/wheels" -r "$LOCK" "setuptools>=69" wheel
fi
# the program itself, from a clean copy: the source tree stays untouched, no old build/ can leak in
tar -C "$ROOT" --exclude=./packaging --exclude=./build --exclude=./dist --exclude=./firmware --exclude=./docs \
  --exclude='*.egg-info' --exclude=__pycache__ --exclude=.venv --exclude=./.git -cf - . | tar -C "$WORK/src" -xf -
pip wheel --quiet --no-deps --no-index --find-links "$CACHE/wheels" --wheel-dir "$WORK/own" "$WORK/src"
# with --no-index and the program's own list of what it needs: anything missing in the lock file ends the build here
pip install --quiet --no-index --no-compile --no-warn-script-location --find-links "$WORK/own" --find-links "$CACHE/wheels" \
  -c "$LOCK" --target "$WORK/packages" "${NAME}[all]==$VERSION"
if [ "$WITHOUT_PYAV" = 1 ]; then
  echo "    PyAV left out: the package contains no GPL-licensed FFmpeg build"
  mkdir "$WORK/without" && mv "$WORK/packages/av" "$WORK/packages/av.libs" "$WORK"/packages/av-*.dist-info "$WORK/without/"
fi
# ONNX Runtime 1.29 and later contain a telemetry client on Linux. This program sends nothing anywhere.
if grep -qa "telemetry_1ds" "$WORK"/packages/onnxruntime/capi/*.so*; then
  die "this ONNX Runtime contains a telemetry client: pin a version below 1.29 in requirements.lock"
fi
copy_packages "$WORK/packages" "$SITE"
check_qt "$SITE" || die "Qt is incomplete (see above): packaging/trim.sh"
find "$WORK/packages" -maxdepth 1 -name '*.dist-info' -printf '%f\n' | sed 's/\.dist-info$//; s/-\([^-]*\)$/==\1/' | sort > "$WORK/installed-packages.txt"

if [ "$WITHOUT_MODELS" = 1 ]; then
  echo "    scene models left out: the package has no scene detection"
else
  step "scene models (picture and sound)"
  if [ -z "$MODELS_DIR" ]; then
    MODELS_DIR="$WORK/models"
    [ "$OFFLINE" = 1 ] || pip download --quiet --only-binary=:all: --no-deps --dest "$CACHE/wheels" "${ONNX_TOOL[@]}"
    pip install --quiet --no-index --no-deps --find-links "$CACHE/wheels" --target "$WORK/tools" "${ONNX_TOOL[@]}"
    offline=()
    [ "$OFFLINE" != 1 ] || offline=(--offline)
    PYTHONPATH="$WORK/tools:$WORK/packages" "$SYSTEM_PYTHON" "$ROOT/packaging/models/build_models.py" \
      --out "$MODELS_DIR" --cache "$MODELS_CACHE" "${offline[@]}"
  fi
  for f in manifest.json scene.onnx concepts.npz sound.onnx sound-labels.csv LICENSES.txt; do
    [ -f "$MODELS_DIR/$f" ] || die "$MODELS_DIR has no $f"
    install -D -m 0644 "$MODELS_DIR/$f" "$SITE/fivedx_extractor/models/$f"
  done
fi

step "a Python of its own, from Ubuntu's packages"
if [ -z "$PYTHON_DEBS" ]; then
  PYTHON_DEBS="$CACHE/python"
  if [ "$OFFLINE" != 1 ]; then
    rm -rf "$CACHE/python"
    mkdir -p "$CACHE/python"
    (cd "$CACHE/python" && apt-get download --quiet=2 "${PYTHON_PACKAGES[@]}") || die "apt-get download failed: run 'sudo apt update' first?"
  fi
fi
for name in "${PYTHON_PACKAGES[@]}"; do
  found=("$PYTHON_DEBS/${name}"_*_amd64.deb)
  [ "${#found[@]}" = 1 ] && [ -f "${found[0]}" ] || die "$PYTHON_DEBS must have exactly one ${name}_*_amd64.deb"
  echo "    $name $(dpkg-deb -f "${found[0]}" Version)"
  dpkg-deb -x "${found[0]}" "$WORK/python"
done
install -m 0755 "$WORK/python/usr/bin/python3.12" "$APP/bin/python3.12"
ln -s python3.12 "$APP/bin/python3"
# without its tests, Tk, IDLE, the terminal toys, and the hook of Ubuntu's crash reporter (sitecustomize.py)
tar -C "$WORK/python/usr/lib/python3.12" --exclude='./config-3.12*' --exclude=./test --exclude=./idlelib --exclude=./tkinter --exclude=./turtledemo \
  --exclude=./turtle.py --exclude=./ensurepip --exclude=./pydoc_data --exclude=./sitecustomize.py --exclude=./EXTERNALLY-MANAGED \
  --exclude=./dist-packages --exclude=__pycache__ --exclude=./curses --exclude='./lib-dynload/_tkinter*' --exclude='./lib-dynload/_curses*' \
  --exclude='./lib-dynload/readline*' --exclude='./lib-dynload/nis*' --exclude='./lib-dynload/_*test*' --exclude='./lib-dynload/xx*' \
  --exclude='./lib-dynload/_xxtest*' --exclude='./lib-dynload/_dbm*' --exclude='./lib-dynload/_gdbm*' -cf - . | tar -C "$PYLIB" -xf -

step "launcher, menu entry, icons, file types, documents"
install -m 0755 "$HERE/5dx" "$APP/bin/5dx"
mkdir -p "$STAGE/usr/bin"
for link in 5dx 5dx-editor 5dx-motion 5dx-extract 5dx-server; do ln -s "/opt/$NAME/bin/5dx" "$STAGE/usr/bin/$link"; done
install -D -m 0644 "$ROOT/packaging/appimage/5dx-editor.desktop" "$STAGE/usr/share/applications/5dx-editor.desktop"
install -D -m 0644 "$ROOT/packaging/appimage/5dx-editor.svg" "$STAGE/usr/share/icons/hicolor/scalable/apps/5dx-editor.svg"
install -D -m 0644 "$ROOT/packaging/appimage/5dx-editor.png" "$STAGE/usr/share/icons/hicolor/256x256/apps/5dx-editor.png"
install -D -m 0644 "$HERE/5dx-editor.xml" "$STAGE/usr/share/mime/packages/5dx-editor.xml"
install -D -m 0644 "$HERE/5dx-editor.metainfo.xml" "$STAGE/usr/share/metainfo/io.github.asrivastava_curatorial_ws.FiveDxEditor.metainfo.xml"
install -D -m 0644 "$HERE/70-5dx-editor.rules" "$STAGE/usr/lib/udev/rules.d/70-5dx-editor.rules"
mkdir -p "$STAGE/usr/share/man/man1"
gzip -9n < "$HERE/5dx.1" > "$STAGE/usr/share/man/man1/5dx.1.gz"
for link in 5dx-editor 5dx-motion 5dx-extract 5dx-server; do ln -s 5dx.1.gz "$STAGE/usr/share/man/man1/$link.1.gz"; done
DOC="$STAGE/usr/share/doc/$NAME"
mkdir -p "$DOC" "$APP/share"
{
  cat "$HERE/copyright"
  printf '\n\nThe licence of the 5Dx Editor\n-----------------------------\n\n'
  cat "$ROOT/LICENSE"
} > "$DOC/copyright"
gzip -9n < "$ROOT/CHANGELOG.md" > "$DOC/changelog.gz"
install -m 0644 "$WORK/installed-packages.txt" "$DOC/installed-packages.txt"
install -m 0644 "$ROOT/THIRD_PARTY_LICENSES.md" "$ROOT/README.md" "$APP/share/"
install -m 0644 "$WORK/python/usr/share/doc/python3.12-minimal/copyright" "$APP/share/python3.12-copyright"
# the documents, the examples and the boards' firmware, to read and to copy
# (of docs/manual only files/ : the texts and pictures there are what the PDF beside them is made of)
tar -C "$ROOT" --exclude=.pio --exclude=__pycache__ --exclude='docs/manual/*.md' --exclude=docs/manual/images \
    -cf - docs config firmware protocol | tar -C "$APP/share" -xf -
ln -s "/opt/$NAME/share/docs" "$DOC/docs"

step "byte-compile (users cannot write there)"
"$APP/bin/python3.12" -I -m compileall -q -j 0 --invalidation-mode unchecked-hash -s "$STAGE" -p / "$PYLIB" > "$WORK/compileall.log" ||
  echo "    $(grep -c '^\*\*\*' "$WORK/compileall.log" || true) file(s) not byte-compiled, see $WORK/compileall.log"
"$APP/bin/python3.12" -I -c 'import fivedx_studio, sys; assert sys.prefix.endswith("/opt/5dx-editor"), sys.prefix; assert fivedx_studio.__version__ == sys.argv[1], fivedx_studio.__version__' "$VERSION"

step "what it needs from the system"
# library -> package. A library that is neither in the package nor in this list ends the build.
declare -A PACKAGES=(
  [ld-linux-x86-64.so.2]=libc6 [libc.so.6]=libc6 [libm.so.6]=libc6 [libdl.so.2]=libc6 [libpthread.so.0]=libc6 [librt.so.1]=libc6 [libutil.so.1]=libc6
  [libresolv.so.2]=libc6 [libmvec.so.1]=libc6 [libcrypt.so.1]=libcrypt1 [libgcc_s.so.1]=libgcc-s1 [libstdc++.so.6]="libstdc++6 (>= 13)" [libz.so.1]=zlib1g
  [libexpat.so.1]=libexpat1 [libssl.so.3]="libssl3t64 | libssl3" [libcrypto.so.3]="libssl3t64 | libssl3" [libsqlite3.so.0]=libsqlite3-0
  [libffi.so.8]=libffi8 [libbz2.so.1.0]=libbz2-1.0 [liblzma.so.5]=liblzma5 [libuuid.so.1]=libuuid1 [libzstd.so.1]=libzstd1
  [libglib-2.0.so.0]="libglib2.0-0t64 | libglib2.0-0" [libgthread-2.0.so.0]="libglib2.0-0t64 | libglib2.0-0" [libdbus-1.so.3]=libdbus-1-3
  [libGL.so.1]=libgl1 [libEGL.so.1]=libegl1 [libfontconfig.so.1]=libfontconfig1 [libfreetype.so.6]=libfreetype6
  [libX11.so.6]=libx11-6 [libX11-xcb.so.1]=libx11-xcb1 [libxkbcommon.so.0]=libxkbcommon0 [libxkbcommon-x11.so.0]=libxkbcommon-x11-0
  [libxcb.so.1]=libxcb1 [libxcb-cursor.so.0]=libxcb-cursor0 [libxcb-glx.so.0]=libxcb-glx0 [libxcb-icccm.so.4]=libxcb-icccm4
  [libxcb-image.so.0]=libxcb-image0 [libxcb-keysyms.so.1]=libxcb-keysyms1 [libxcb-randr.so.0]=libxcb-randr0 [libxcb-render.so.0]=libxcb-render0
  [libxcb-render-util.so.0]=libxcb-render-util0 [libxcb-shape.so.0]=libxcb-shape0 [libxcb-shm.so.0]=libxcb-shm0 [libxcb-sync.so.1]=libxcb-sync1
  [libxcb-util.so.1]=libxcb-util1 [libxcb-xfixes.so.0]=libxcb-xfixes0 [libxcb-xkb.so.1]=libxcb-xkb1
  [libwayland-client.so.0]=libwayland-client0 [libwayland-cursor.so.0]=libwayland-cursor0 [libwayland-egl.so.1]=libwayland-egl1
)
: > "$WORK/needs.txt"
: > "$WORK/has.txt"
while IFS= read -r -d '' so; do
  case "$(file -b "$so")" in ELF*) ;; *) continue ;; esac
  basename "$so" >> "$WORK/has.txt"
  case "$so" in */platformthemes/libqgtk3.so) continue ;; esac      # (GTK dialogs, where GTK is there; otherwise Qt's own)
  objdump -p "$so" | awk '/NEEDED/ {print $2}' >> "$WORK/needs.txt"
done < <(find "$APP" -type f \( -name '*.so' -o -name '*.so.*' -o -path '*/bin/python3*' \) -print0)
sort -u "$WORK/has.txt" -o "$WORK/has.txt"
sort -u "$WORK/needs.txt" -o "$WORK/needs.txt"
depends=()
while IFS= read -r so; do
  [ -n "${PACKAGES[$so]:-}" ] || die "nothing here says which package has $so (the list PACKAGES in this script)"
  depends+=("${PACKAGES[$so]}")
done < <(comm -13 "$WORK/has.txt" "$WORK/needs.txt")
glibc="$(find "$APP" -type f \( -name '*.so*' -o -path '*/bin/python3*' \) -exec objdump -T {} + 2>/dev/null | grep -o 'GLIBC_[0-9.]*' | sort -uV | tail -1)"
DEPENDS="$(printf '%s\n' "${depends[@]}" | sed "s/^libc6$/libc6 (>= ${glibc#GLIBC_})/" | sort -u | paste -sd, | sed 's/,/, /g')"
echo "    $DEPENDS"

step "build the package"
SIZE="$(du -sk --apparent-size "$STAGE" | cut -f1)"
cat > "$STAGE/DEBIAN/control" <<EOF
Package: $NAME
Version: $VERSION
Architecture: amd64
Maintainer: 5Dx project contributors <https://github.com/asrivastava-curatorial-ws/5dx-editor/issues>
Homepage: https://github.com/asrivastava-curatorial-ws/5dx-editor
Installed-Size: $SIZE
Section: video
Priority: optional
Depends: $DEPENDS
Recommends: libasound2t64 | libasound2, libpulse0, fonts-dejavu-core
Suggests: ffmpeg
Description: motion and effects for motion platforms, from video or live
 The 5Dx Editor makes and shows programmes for motion platforms and the devices
 around them: fans, water, fog, light, scent, seat vibration.
 .
 Edit: works motion on six axes, vibration, bass and effects out from a video, on
 this computer; everything can be changed on one timeline and is checked against
 the platform's limits.
 .
 Show: a theatre with videos by code, headsets and platforms on one clock; live
 shows from a game's telemetry; interactive shows with a plug-in for Godot games;
 streams to phones and browsers; DMX, ESP32 and Arduino boards.
 .
 The package brings its own Python and Qt, under /opt/5dx-editor.
EOF
install -m 0755 "$HERE/postinst" "$STAGE/DEBIAN/postinst"
(cd "$STAGE" && find usr opt -type f -print0 | sort -z | xargs -0 md5sum > DEBIAN/md5sums)
OUT="$OUT_DIR/${NAME}_${VERSION}_amd64.deb"
dpkg-deb --root-owner-group -Zxz -z6 --build "$STAGE" "$OUT"
(cd "$OUT_DIR" && sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256")

if [ "$SKIP_TEST" != 1 ]; then
  step "try it: unpacked, without a network"
  rm -rf "$WORK/smoke"
  dpkg-deb -x "$OUT" "$WORK/smoke"
  WITHOUT_PYAV="$WITHOUT_PYAV" WITHOUT_MODELS="$WITHOUT_MODELS" \
    "$ROOT/packaging/smoke-test.sh" "$WORK/smoke/opt/$NAME/bin/5dx" "$WORK/smoke/opt/$NAME/bin/python3.12" "$WORK/smoke-files"
fi
echo "built $OUT ($(du -h "$OUT" | cut -f1), installed $((SIZE / 1024)) MB)"
