@echo off
rem 5Dx Player on a PC VR headset (SteamVR, Meta Quest Link, WMR ...): the OpenXR
rem runtime of the headset must be running. --xr-mode on starts OpenXR; --mode=pcvr ignores a
rem "mode" in config.json. Everything else comes from config.json next to the program.
cd /d "%~dp0"
start "" "5Dx Player.exe" --xr-mode on -- --mode=pcvr %*
