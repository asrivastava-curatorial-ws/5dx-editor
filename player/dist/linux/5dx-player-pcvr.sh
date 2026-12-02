#!/bin/sh
# 5Dx Player on a PC VR headset (SteamVR, Monado ...): the headset's OpenXR runtime must be
# running. --xr-mode on starts OpenXR; --mode=pcvr ignores a "mode" in config.json. Everything else
# comes from config.json next to the program.
cd "$(dirname "$0")" || exit 1
exec ./5dx-player.x86_64 --xr-mode on -- --mode=pcvr "$@"
