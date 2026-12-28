#!/usr/bin/env bash
# smoke-test.sh - tries a finished package of the 5Dx Editor, without a network and without any device.
#
#   packaging/smoke-test.sh APP PYTHON WORK
#
#   APP      the package's program: AppRun of an unpacked AppImage, or /opt/5dx-editor/bin/5dx
#   PYTHON   the Python inside the package
#   WORK     a folder for what the test writes (made if it is not there; safe to delete afterwards)
#
#   WITHOUT_PYAV=1, WITHOUT_MODELS=1   what was left out of the package is not tried
#
# Called by build-appimage.sh and build-deb.sh with what they have just built.
set -euo pipefail

app="${1:?the program}"
PYTHON="${2:?its Python}"
WORK="${3:?a folder to work in}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(tr -d '[:space:]' < "$ROOT/VERSION")"
WITHOUT_PYAV="${WITHOUT_PYAV:-0}"
WITHOUT_MODELS="${WITHOUT_MODELS:-0}"
die() { echo "smoke-test: error: $*" >&2; exit 1; }

mkdir -p "$WORK"
# nothing of whoever builds is read or changed
export HOME="$WORK/home" FIVEDX_THEATRE="$WORK/home/5Dx/theatre" FIVEDX_PREFERENCES="$WORK/home/editor.json"
unset XDG_CONFIG_HOME XDG_DATA_HOME
mkdir -p "$HOME"
if command -v unshare >/dev/null && unshare -rn true 2>/dev/null; then
  jail=(unshare -rn)
else
  echo "    (unshare is not permitted here: tested with the network available)"
  jail=()
fi
[ "$("${jail[@]}" "$app" --version)" = "$VERSION" ] || die "smoke test: wrong version"
"${jail[@]}" "$app" controller --version >/dev/null
"${jail[@]}" "$app" extract profiles >/dev/null
"${jail[@]}" "$app" fx example-patch -o "$WORK/smoke-patch.toml" --force >/dev/null
"${jail[@]}" "$app" fx check-patch "$WORK/smoke-patch.toml" --platforms PLATFORM-01,PLATFORM-02 | tail -1
"${jail[@]}" "$app" fx example-patch --esp32 -o "$WORK/smoke-patch.toml" --force >/dev/null
"${jail[@]}" "$app" fx check-patch "$WORK/smoke-patch.toml" --platforms PLATFORM-01,PLATFORM-02 | tail -1
# live mode: the sources are listed, and the demonstration drive moves a simulated platform for three seconds
[ "$("${jail[@]}" "$app" live sources | grep -c 'UDP port')" -ge 11 ] || die "smoke test: live sources missing"
"${jail[@]}" "$app" live run --source demo --platform "$ROOT/config/platforms/simulation-6dof.toml" \
    --seconds 3 --no-window --null-audio > "$WORK/smoke-live.txt" 2>&1 || { cat "$WORK/smoke-live.txt"; die "smoke test: live run failed"; }
if ! grep -q 'STOPPED' "$WORK/smoke-live.txt" || grep -q -i 'fault\|error' "$WORK/smoke-live.txt"; then
  cat "$WORK/smoke-live.txt"; die "smoke test: live run did not end clean"
fi
echo "    live mode: OK ($(tail -1 "$WORK/smoke-live.txt"))"
# streaming: a video is described without decoding it, and the server starts and ends
if [ "$WITHOUT_PYAV" != 1 ]; then
  "${jail[@]}" "$app" stream test-video -o "$WORK/smoke-stream.mp4" --seconds 2 --size 320x180 --force --quiet >/dev/null
  "${jail[@]}" "$app" stream check "$WORK/smoke-stream.mp4" | grep 'browsers    yes' > /dev/null || die "smoke test: stream check"
else
  printf 'not a video, only something to serve' > "$WORK/smoke-stream.mp4"
fi
"${jail[@]}" "$app" stream serve "$WORK/smoke-stream.mp4" --port 0 --seconds 1 --quiet > "$WORK/smoke-stream.txt" 2>&1 \
  || { cat "$WORK/smoke-stream.txt"; die "smoke test: stream serve failed"; }
grep -q '^operator      http' "$WORK/smoke-stream.txt" || { cat "$WORK/smoke-stream.txt"; die "smoke test: stream serve said nothing"; }
echo "    streaming: OK ($(grep -c '' "$WORK/smoke-stream.txt") lines; $(tail -1 "$WORK/smoke-stream.txt"))"
# interactive mode: the bench example as it is - two simulated seats, then simulated players and a simulated game
rm -rf "$WORK/smoke-play"; mkdir -p "$WORK/smoke-play"
"${jail[@]}" "$app" play example-config --bench -o "$WORK/smoke-play/play.toml" >/dev/null || die "smoke test: play example-config"
"${jail[@]}" "$app" play check -c "$WORK/smoke-play/play.toml" --strict | grep 'this configuration can run' > /dev/null \
  || die "smoke test: play check"
# shellcheck disable=SC2016   # $1, $2, $3 below belong to the inner shell
"${jail[@]}" sh -c '
  # a new network namespace starts with its loopback down: switch it on (no "ip" program needed)
  "$3" -I -c "
import fcntl, socket, struct
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    flags = struct.unpack(\"16sH\", fcntl.ioctl(s, 0x8913, struct.pack(\"16sH\", b\"lo\", 0)))[1]
    fcntl.ioctl(s, 0x8914, struct.pack(\"16sH\", b\"lo\", flags | 1))
    socket.create_server((\"127.0.0.1\", 0)).close()
    print(\"lo up\")
except OSError:
    print(\"lo down\")" > "$2/lo.txt" 2>/dev/null || echo "lo down" > "$2/lo.txt"
  "$1" play run -c "$2/play.toml" --simulate --null-audio --start --seconds 15 --port 47020 --bind 127.0.0.1 > "$2/run.txt" 2>&1 &
  hub=$!
  for _ in $(seq 60); do grep -q "^game " "$2/run.txt" 2>/dev/null && break; sleep 0.25; done
  "$1" play bots -c "$2/play.toml" --url ws://127.0.0.1:47020/ws --game --seconds 10 > "$2/bots.txt" 2>&1
  echo "bots $?" > "$2/codes.txt"
  wait "$hub"; echo "run $?" >> "$2/codes.txt"' sh "$app" "$WORK/smoke-play" "$PYTHON"
grep -q '^run 0$' "$WORK/smoke-play/codes.txt" || { cat "$WORK/smoke-play/run.txt"; die "smoke test: play run failed"; }
if grep -q '^bots 0$' "$WORK/smoke-play/codes.txt"; then
  grep -q 'reactions: [1-9]' "$WORK/smoke-play/run.txt" || { cat "$WORK/smoke-play/run.txt"; die "smoke test: the simulated game moved no seat"; }
  echo "    interactive mode: OK ($(tail -1 "$WORK/smoke-play/bots.txt"); $(grep -m1 '^reactions' "$WORK/smoke-play/run.txt"))"
elif [ "${#jail[@]}" -eq 0 ] || ! grep -q '^lo down$' "$WORK/smoke-play/lo.txt"; then
  cat "$WORK/smoke-play/bots.txt"; die "smoke test: play bots failed"
else
  echo "    interactive mode: OK, session only (no loopback inside the network-less test: the simulated players could not connect)"
fi
# the theatre on one computer: the Control Server and the motion controller with a simulated platform on servo
# arms as two processes of their own, found by `status`, stopped by `down`
rm -rf "$WORK/smoke-theatre"; mkdir -p "$WORK/smoke-theatre"
"${jail[@]}" "$app" server --version | grep "5dx/1" > /dev/null || die "smoke test: the Control Server is missing"
"${jail[@]}" "$app" controller check-platform "$ROOT/config/platforms/example-rotary-6dof.toml" | grep '6 servo arms' > /dev/null \
  || die "smoke test: the servo platform's profile"
# shellcheck disable=SC2016   # $1, $2, $3, $4 below belong to the inner shell
"${jail[@]}" sh -c '
  "$3" -I -c "
import fcntl, socket, struct
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    flags = struct.unpack(\"16sH\", fcntl.ioctl(s, 0x8913, struct.pack(\"16sH\", b\"lo\", 0)))[1]
    fcntl.ioctl(s, 0x8914, struct.pack(\"16sH\", b\"lo\", flags | 1))
    socket.create_server((\"127.0.0.1\", 0)).close()
    print(\"lo up\")
except OSError:
    print(\"lo down\")" > "$2/lo.txt" 2>/dev/null || echo "lo down" > "$2/lo.txt"
  "$1" theatre -d "$2/t" init --port 47180 --players 1 > /dev/null &&
  "$1" theatre -d "$2/t" platform --profile "$4" --simulate > /dev/null &&
  "$1" theatre -d "$2/t" up > "$2/up.txt" 2>&1
  echo "up $?" > "$2/codes.txt"
  for _ in $(seq 40); do "$1" theatre -d "$2/t" status 2>/dev/null | grep -q "PLATFORM-01  CONNECTED" && break; sleep 0.25; done
  "$1" theatre -d "$2/t" status > "$2/status.txt" 2>&1
  "$1" theatre -d "$2/t" down > "$2/down.txt" 2>&1
  echo "down $?" >> "$2/codes.txt"' sh "$app" "$WORK/smoke-theatre" "$PYTHON" \
    "$ROOT/config/platforms/example-rotary-6dof.toml"
if grep -q '^up 0$' "$WORK/smoke-theatre/codes.txt"; then
  grep -q 'PLATFORM-01  CONNECTED' "$WORK/smoke-theatre/status.txt" \
    || { cat "$WORK/smoke-theatre/status.txt" "$WORK/smoke-theatre/t/logs/controller.log"; die "smoke test: the motion controller did not reach the Control Server"; }
  grep -q 'controller, server' "$WORK/smoke-theatre/down.txt" || { cat "$WORK/smoke-theatre/down.txt"; die "smoke test: theatre down"; }
  echo "    Control Server and motion controller: OK ($(grep -m1 'PLATFORM-01' "$WORK/smoke-theatre/status.txt" | tr -s ' '))"
elif [ "${#jail[@]}" -eq 0 ] || ! grep -q '^lo down$' "$WORK/smoke-theatre/lo.txt"; then
  cat "$WORK/smoke-theatre/up.txt"; die "smoke test: theatre up failed"
else
  echo "    Control Server: OK, version only (no loopback inside the network-less test)"
fi
# the fixture library and the venue check: a device of the library becomes a patch, and that patch is found ready
[ "$("${jail[@]}" "$app" fx fixtures search --category Hazer | grep -c -i 'hazer')" -ge 5 ] || die "smoke test: the fixture library is missing"
rm -f "$WORK/smoke-venue.toml"
"${jail[@]}" "$app" fx fixtures entry cameo/instant-hazer-1500-t-pro --effect fog --patch "$WORK/smoke-venue.toml" \
    > "$WORK/smoke-venue.txt" 2>&1 || { cat "$WORK/smoke-venue.txt"; die "smoke test: fx fixtures entry failed"; }
"${jail[@]}" "$app" fx ready --patch "$WORK/smoke-venue.toml" -q > "$WORK/smoke-ready.txt" 2>&1 \
  || { cat "$WORK/smoke-ready.txt"; die "smoke test: fx ready failed"; }
grep -q '^READY' "$WORK/smoke-ready.txt" || { cat "$WORK/smoke-ready.txt"; die "smoke test: fx ready gave no verdict"; }
echo "    fixture library and venue check: OK ($(grep -m1 -o 'added [^:]*' "$WORK/smoke-venue.txt"); $(tail -1 "$WORK/smoke-ready.txt"))"
if [ "$WITHOUT_MODELS" != 1 ]; then
  # the scene models, without any network: one picture through the picture model, and the sound model loaded
  "${jail[@]}" "$PYTHON" -I -c '
import numpy as np
from fivedx_extractor import scene
models, why = scene.find_models()
assert models is not None, why
tagger = scene.PictureTagger(models)
tagger.offer(0.0, np.full((360, 640, 3), 90, np.uint8), "flat")
times, picture = tagger.finish()
assert len(times) == 1 and set(picture) >= {"rain", "fog", "fire", "bubbles", "snow"}
scene.SoundTagger(models)
print("    scene models: OK (" + ", ".join(sorted(picture)) + "; sound model loaded)")
'
fi
# the desktop application: build the window off-screen and draw it once
QT_QPA_PLATFORM=offscreen "${jail[@]}" "$PYTHON" -I -c '
import sys
from PySide6.QtWidgets import QApplication
from fivedx_studio.gui import theme
from fivedx_studio.gui.main_window import StudioWindow
from fivedx_studio.gui.shell import PLACES
app = QApplication([])
theme.apply(app)
win = StudioWindow()
win.show(); app.processEvents()
assert {"Inter", "JetBrains Mono"} <= theme.load_fonts(), "bundled fonts missing"
places = [p for p in PLACES if p not in ("video", "motion", "effects", "check")]
for place in places:
    win.go(place); app.processEvents()
    assert not win.grab().isNull(), place
win.close()
print(f"    Editor window: OK ({len(places)} pages drawn, both bundled fonts)")
' 2>&1 | grep -v propagateSizeHints
