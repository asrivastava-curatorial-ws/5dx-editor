#!/usr/bin/env bash
# Set up one headset for 5Dx Player: install the APK (optional), write its config.json
# and start the player. Needs adb (Android platform-tools), python3 and USB debugging on the headset
# (developer mode). Documented in INSTALL.md.
#
#   tools/provision_headset.sh -f ~/5Dx/theatre/players/VR-03.json \
#       [-a build/5Dx-Player-6.0.0-quest.apk] [-s <adb serial>] [-b auto|texture|compositor|builtin] \
#       [-c base-config.json] [-p ws://192.168.10.2:47020/ws -S A3] [--no-start] [--disable-proximity]
#
# -f: the setup file the Editor writes for each player (5dx theatre players): its name, the
#     Control Server's address and its key. Without -f, give them with -i VR-03 -u ws://... -k KEY.
# -p and -S: the interactive hub of 5Dx Editor (questions, seat buttons) and this seat there.
set -euo pipefail

PACKAGE="org.fivedx.player"
ACTIVITY="com.godot.game.GodotApp"
SETUP=""
CLIENT_ID=""
SERVER_URL=""
DEVICE_KEY=""
SERIAL=""
APK=""
BACKEND="auto"
BASE_CONFIG=""
PLAY_URL=""
SEAT=""
START=1
PROXIMITY=0

usage() {
	sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'
	exit "${1:-0}"
}

while [[ $# -gt 0 ]]; do
	case "$1" in
	-f) SETUP="$2"; shift 2 ;;
	-i) CLIENT_ID="$2"; shift 2 ;;
	-u) SERVER_URL="$2"; shift 2 ;;
	-k) DEVICE_KEY="$2"; shift 2 ;;
	-s) SERIAL="$2"; shift 2 ;;
	-a) APK="$2"; shift 2 ;;
	-b) BACKEND="$2"; shift 2 ;;
	-c) BASE_CONFIG="$2"; shift 2 ;;
	-p) PLAY_URL="$2"; shift 2 ;;
	-S) SEAT="$2"; shift 2 ;;
	--no-start) START=0; shift ;;
	--disable-proximity) PROXIMITY=1; shift ;;
	-h | --help) usage 0 ;;
	*) echo "unknown option: $1" >&2; usage 2 ;;
	esac
done

[[ -z "$SETUP" || -f "$SETUP" ]] || { echo "setup file not found: $SETUP" >&2; exit 2; }
[[ -n "$SETUP" || ( -n "$CLIENT_ID" && -n "$SERVER_URL" && -n "$DEVICE_KEY" ) ]] || {
	echo "give the player's setup file (-f), or -i, -u and -k" >&2; usage 2; }
case "$BACKEND" in auto | texture | compositor | builtin) ;; *) echo "invalid backend: $BACKEND" >&2; exit 2 ;; esac
[[ -z "$PLAY_URL" || "$PLAY_URL" =~ ^wss?:// ]] || { echo "the hub's url (-p) must start with ws:// or wss://" >&2; exit 2; }
[[ -z "$SEAT" || "$SEAT" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$ ]] || { echo "invalid seat: $SEAT" >&2; exit 2; }
[[ -z "$APK" || -f "$APK" ]] || { echo "APK not found: $APK" >&2; exit 2; }
command -v adb >/dev/null || { echo "adb not found (install Android platform-tools)" >&2; exit 1; }
command -v python3 >/dev/null || { echo "python3 is required to write the JSON configuration" >&2; exit 1; }

ADB=(adb)
[[ -n "$SERIAL" ]] && ADB=(adb -s "$SERIAL")

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

CLIENT_ID="$(python3 - "$TMP/config.json" "$BASE_CONFIG" "$SETUP" "$CLIENT_ID" "$SERVER_URL" "$DEVICE_KEY" \
	"$BACKEND" "$PLAY_URL" "$SEAT" <<'PY'
import json, re, sys
out, base, setup, client_id, url, key, backend, play_url, seat = sys.argv[1:10]
cfg = {}
for path in (base, setup):
    if path:
        with open(path, encoding="utf-8") as fh:
            cfg.update(json.load(fh))
for name, value in (("client_id", client_id), ("server_url", url), ("device_key", key), ("play_url", play_url), ("seat", seat)):
    if value:
        cfg[name] = value
cfg["video_backend"] = backend
problems = []
if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", str(cfg.get("client_id", ""))):
    problems.append("invalid or missing client id: %r" % cfg.get("client_id"))
if not re.match(r"wss?://", str(cfg.get("server_url", ""))):
    problems.append("the server url must start with ws:// or wss://")
if not cfg.get("device_key"):
    problems.append("no device key")
if problems:
    sys.exit("; ".join(problems))
with open(out, "w", encoding="utf-8") as fh:
    json.dump(cfg, fh, indent=2)
print(cfg["client_id"])
PY
)"

echo "== headset: $("${ADB[@]}" shell getprop ro.product.model | tr -d '\r') (${SERIAL:-default device})"
if [[ -n "$APK" ]]; then
	echo "== installing $APK"
	if ! "${ADB[@]}" install -r "$APK"; then
		echo "install failed. INSTALL_FAILED_UPDATE_INCOMPATIBLE: the player on the headset was signed with" >&2
		echo "another key - adb uninstall $PACKAGE (this removes its videos and config.json), then run again" >&2
		exit 1
	fi
fi
DEST="/sdcard/Android/data/$PACKAGE/files"
"${ADB[@]}" shell mkdir -p "$DEST"
"${ADB[@]}" push "$TMP/config.json" "$DEST/config.json"
echo "== wrote $DEST/config.json for $CLIENT_ID"
if [[ "$PROXIMITY" == 1 ]]; then
	# Meta Quest: keep the headset awake when nobody wears it (resets on reboot)
	"${ADB[@]}" shell am broadcast -a com.oculus.vrpowermanager.prox_close >/dev/null
	echo "== proximity sensor disabled until reboot"
fi
if [[ "$START" == 1 ]]; then
	"${ADB[@]}" shell am force-stop "$PACKAGE" || true
	"${ADB[@]}" shell am start -n "$PACKAGE/$ACTIVITY" >/dev/null
	echo "== started $PACKAGE"
fi
echo "done. $CLIENT_ID should appear in the Control Server window within a few seconds."
