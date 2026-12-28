# 5Dx Player — Troubleshooting

First steps for any problem:

1. Open the **diagnostics panel**: hold both grips for 3 s, or press F3 on a keyboard.
2. In a theatre, look at the player on the Editor's page Theatre: state, drift, errors.
3. Read the log:

```sh
adb logcat -s godot:V            # a headset over USB, live (Ctrl+C to stop)
adb logcat -d -s godot:V > vr03.log
```

On a PC the log is a file: `%APPDATA%\5DxPlayer\logs\godot.log` (Windows),
`~/.local/share/5DxPlayer/logs/godot.log` (Linux). Started from a terminal, the player also
prints it there.

## Films of your own

| Symptom | Cause and fix |
|---|---|
| The picture is doubled, squeezed, or bent like a globe | the film is stored in another layout than the player guessed: press the button at the top right of the controls (`F`) and choose; it is remembered |
| Near things look far, 3D is tiring | *Swap left and right eye*, in the same place |
| "… needs the FFmpeg program, which was not found" (PC) | the folder `ffmpeg` beside the player is missing: unpack the whole archive again, or install FFmpeg (Ubuntu: `sudo apt install ffmpeg`) |
| "FFmpeg cannot read …" | the file is damaged or not finished, or copy-protected. `ffmpeg -i film.mp4` says more |
| "the headset's decoder cannot open …" | the headset's hardware does not decode this film (its size, its coding): encode it as VIDEO_FORMATS.md says |
| Jerky on a PC, "this computer cannot keep up …" (`F3`) | the player already shows a smaller picture. Set *The graphics card decodes* to *Always* in the settings, close other programs, or encode a smaller film |
| Jerky in a headset | too large or too many pictures a second for it (VIDEO_FORMATS.md); `"headset_sharpness": 1.0` in `config.json` |
| The headset's list is empty | copy films into the headset's folder Movies or Download, press **Allow** if the page asks, then *Look again* |
| No sound (PC) | another sound output is chosen in the system; the player's own mute (`M`) |
| "No headset answered, so the player runs in this window" | start SteamVR, Meta Quest Link or Monado first, and make it the system's OpenXR runtime (in its settings); then *Settings ▸ Start in the headset*, or the PC VR start file |
| The pages stay away | *Visitors can only watch* is on: hold `Esc` (the menu button of a controller) for five seconds. Or `"menu": "off"` stands in `config.json` |

## The player does not appear on the Editor's page Theatre

| Symptom (waiting screen / diagnostics) | Cause and fix |
|---|---|
| The player shows its own films and "Not in a theatre" | it has no `config.json`, or not where it looks: join the theatre on the page Theatre. With a setup file: on a PC next to the program, named exactly `config.json` (Windows may hide `.json`: check that it is not `config.json.json`); on a headset run `tools/provision_headset.sh -f …` again |
| "No theatre answered" on the page Theatre | the theatre is not started, the player is in another network, the Wi-Fi keeps devices apart (client isolation), or a firewall on the theatre computer blocks UDP 47830. Type its address instead |
| "… does not answer" after *Join* | the address is wrong, or a firewall blocks TCP 8080 on the theatre computer |
| Nobody sees the code | the Editor's page Theatre must belong to the theatre that was asked, and be version 6.0.0. `5dx theatre let-in` lists who waits. A request is forgotten after ten minutes |
| `Not configured: device_key is empty …` | `config.json` is incomplete: use the setup file of `5dx theatre players`, or join on the page Theatre. Headset check: `adb shell cat /sdcard/Android/data/org.fivedx.player/files/config.json` |
| `unknown configuration key …` | Typo in `config.json`. Keys are listed in CONFIGURATION.md |
| `connecting …`, last error `connection timeout` / `cannot connect` | Wrong `server_url`, server not running, firewall, or the headset is on another Wi-Fi. From a laptop on the same Wi-Fi: `curl http://192.168.10.2:8080/api/v1/health` |
| `server rejected this device (code 4401)` | The key does not match the client ID: write the setup files again (`5dx theatre players`) and use the new one (the theatre's secret may have been made again) |
| `code 4403` | The device is disabled on the dashboard (Devices page), or auto-registration is off and the device is not registered |
| `another connection with client id … replaced this one` | Two players use the same `client_id` (e.g. one setup file copied to two PCs). Give each player its own file |
| `server protocol … incompatible` | Server and player have different major protocol versions. Install matching releases |

## Programme does not start on a headset

| Symptom | Cause and fix |
|---|---|
| Dashboard: `not ready for programme N: not ready before the deadline (video downloading …)` | The video was not cached in time. Wait for the download (diagnostics: cache line). The headset joins the running programme automatically when it finishes |
| `video download failed: not enough storage` | Free space on the headset: unpublish old programmes (the cache cleans up), or remove other apps |
| `checksum mismatch` | Corrupted transfer: the file is deleted and downloaded again automatically. If it repeats, check the Wi-Fi and run the server's content validation |
| `HTTP 401 from server` | Content token expired after a reconnect. Retried automatically with the new token |
| `this needs the FFmpeg program, which was not found …` | A PC without the folder `ffmpeg` beside the player and without FFmpeg of its own. Keep the build's folder complete; the start log says `films are played with FFmpeg …` |
| `the headset's decoder cannot open …` | The headset cannot decode this film (coding, size). Encode it again (VIDEO_FORMATS.md) |
| `… Android surface …` | The way `compositor` was tried and the OpenXR runtime lacks `XR_KHR_android_surface_swapchain`. Leave `video_backend` on `auto` |

## Picture problems

| Symptom | Fix |
|---|---|
| Upside down (only with `video_backend: compositor`) | Set `compositor_vertical_flip` to `on` or `off` (default `auto`) |
| Stereo looks wrong (eyes swapped, depth inverted) | `swap_eyes: true` |
| 3D image squeezed or stretched | Set `flat_aspect`, e.g. `1.7778` for 16:9 |
| Picture not straight ahead | Recentre (hold the Meta/Pico button) while seated facing forward. For a fixed offset, use `yaw_offset_deg` |
| Picture shakes or moves with the platform | Motion compensation is enabled but not commissioned. Set `motion_compensation: false`, or follow the procedure in CONFIGURATION.md |
| Black during playback | BLACK_SCREEN is active (dashboard), or the programme ended (non-looping programme, state `ENDED`) |
| Choppy Theora playback, large drift | CPU decoding limit: reduce resolution or frame rate (VIDEO_FORMATS.md). Set `display_refresh_rate: 72` to free CPU time |
| Choppy MP4 on a PC, large drift | The PC cannot keep up; the player makes the picture smaller by itself (diagnostics: "shown at …"). `"hardware_decoding": "on"`, a smaller film, or a faster PC |

## Synchronisation

| Symptom | Cause and fix |
|---|---|
| Drift continuously > 15 ms on one headset | Check RTT in the diagnostics (should be < 10 ms). High or variable RTT means a weak Wi-Fi link: move the access point, use 5 GHz, separate SSID. Clock samples should keep growing |
| Many resyncs (`resyncs` counter climbing) | Decoder cannot keep real time (resolution too high), or `seek_latency_ms` is wrong. If drift is consistently positive right after each resync, lower `seek_latency_ms`; if negative, raise it |
| All headsets slightly late together | The display latency is the same on all headsets and is not a sync problem. Adjust `start_latency_ms` |
| Platform and picture out of step | All devices follow the same timeline. Compare `expected_position_s` of a headset with the platform's on the dashboard. If they agree, the offset is in the content: regenerate the motion file from the same video version (the server's `motion_video_match` check) |

## A PC: screens, domes, PC VR

| Symptom | Cause and fix |
|---|---|
| The pages are too small or too large | `"ui_scale": 1.5` (1 … 4) in `config.json` |
| The picture is on the wrong screen | `"screen": 1` (0 = the first screen) in `config.json` |
| A window instead of full screen | `"fullscreen": true` (the default); F11 switches; `--windowed` or `--fullscreen=false` on the command line make a window |
| PC VR: the picture is on the monitor, not in the headset | Start `5Dx Player - PC VR.bat` / `5dx-player-pcvr.sh` (they pass `--xr-mode on`), with the headset's OpenXR runtime running and set as the system's OpenXR runtime (SteamVR or Meta Quest Link settings). The diagnostics line "XR" says why OpenXR did not start |
| Dome: the circle is too small, tilted or turned | Set `dome_fov_deg`, `dome_tilt_deg`, `dome_yaw_deg`; try values with + and -, Page Up/Down and the arrow keys, read them in the diagnostics (F3) and write them into `config.json` |
| Dome: a flat programme is not a fisheye | Only 180/360 programmes are turned into a fisheye picture; a flat programme (e.g. a domemaster file) is shown as it is |
| Windows: "Windows protected your PC" | The program is not signed: *More info → Run anyway* |
| Linux: `Permission denied` | `chmod +x 5dx-player.x86_64 5dx-player-pcvr.sh` (a zip unpacked by some tools loses it; use the tar.gz) |

## Interactivity (interactive hub)

| Symptom | Cause and fix |
|---|---|
| No question ever appears | `play_url` is empty or wrong: the diagnostics panel's line "Interactive" says "off" or "connecting". Check the address (`5dx play run` prints it as "game") and that TCP port 47020 is open between the player and the show computer |
| "Interactive: off (the 5Dx plug-in is switched off)" | A build whose project had the plug-in switched off (*Project Settings → Plugins → 5Dx*). Switch it on and build again |
| The seat's buttons do nothing | They go to the hub only while no question is open, with `seat_buttons` and `answer_keys` on and the hub connected; the show's `on_input` blocks decide what they do. The hub's names for the buttons come from its `[play] buttons` (a-d by default) |
| "Interactive: connecting, seat VR-03 there is no seat 'VR-03'" | the hub has no seat of that name: set `seat` in config.json to the hub's seat id (`[[play.seats]] id`), or name the hub's seats like the headsets. The headset asks again every 15 s |
| The question appears, but looking at an answer does nothing | the panel is placed where the viewer looked when it appeared; after recentring it moves with the view. Look straight at the middle of an answer and hold still for `prompt_dwell_s` (default 1.2 s); a controller's trigger chooses at once |
| The question stays after the film was stopped | it disappears by itself one second after its time is up, also without the hub |
| `extra_scene … is not a scene of this build` | The scene must be part of the project when it is built (`res://…`), not a file on the player |
| Questions are late against the picture | the hub follows the Control Server's clock a few times a second; a question can be up to about 0.3 s late. Put cues at moments where that does not matter |

## Headset behaviour

* **No controllers.** Bare hands work: point, and pinch thumb and first finger. Hand tracking has to be switched on in
  the headset's settings.
* **Headset sleeps or the app pauses when taken off.** Quest pauses apps when the proximity sensor
  reports "not worn". Run `adb shell am broadcast -a com.oculus.vrpowermanager.prox_close` (the
  provisioning script's `--disable-proximity`) and raise the sleep timeout. After waking, the player
  reconnects and resynchronises on its own.
* **App closed by the system.** Start it again (`adb shell am start -n
  org.fivedx.player/com.godot.game.GodotApp`). It rejoins the running programme at the correct
  position.
* **`INSTALL_FAILED_UPDATE_INCOMPATIBLE`** when installing a new APK: it is signed with another key
  than the installed one. INSTALL.md section 7 (and BUILDING.md section 1 for one key in every
  build).
* **Diagnostics panel will not open.** Both controllers must be tracked and both grips held fully
  for `diagnostics_hold_s`. Bare hands do not toggle it. Alternatively set
  `show_diagnostics: true` and push the config.
