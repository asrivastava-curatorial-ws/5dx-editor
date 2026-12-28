# 5Dx Player — Configuration reference

For watching films nothing has to be configured: what a viewer wants to set is on the player's page
**Settings** (kept in `settings.json`). `config.json` is for a theatre and for special cases. The player reads it
when it starts; what stands there comes before the viewer's settings. The player writes it itself when it joins a
theatre; the Editor writes one for each player (`5dx theatre players`: name, server address, key); add other keys
to it as needed. Nothing is compiled in: the same APK serves every headset and the same program every PC.

## Where the file is read from

The first file that exists wins:

1. `--config=<path>` on the command line
2. `config.json` next to the program (Windows, Linux)
3. the storage folder: on a headset `/sdcard/Android/data/org.fivedx.player/files/config.json`
   (written with adb); on Windows `%APPDATA%\5DxPlayer\config.json`; on Linux
   `~/.local/share/5DxPlayer/config.json`
4. `user://config.json`

Without a file the player starts with its own pages and films.

## The command line

Every key can be given after `--`, with `-` or `_`: `--mode=dome`, `--fullscreen=false`,
`--screen=1`, `--seat=A3`, `--dome_tilt_deg=30`. A value given there wins over `config.json`. The
short forms are: `--client-id=`, `--server=`, `--key=`, `--play=`,
`--storage=<folder>` (the media folder), `--no-xr` (= `--mode=flat`), `--windowed`
(= `--fullscreen=false`), `--dome-fov=`, `--dome-tilt=`, `--dome-yaw=`. A path without `--` is a film, which
is opened at once: `"5Dx Player.exe" -- "C:/films/reef 360.mp4"`.

Godot's own options come before the `--`. The one that matters here is `--xr-mode on`: a PC starts
OpenXR only with it (the PC VR start files pass it). For example:

```sh
./5dx-player.x86_64 --xr-mode on -- --mode=pcvr --client-id=VR-09
"5Dx Player.exe" -- --mode=flat --screen=1
```

`--preview-headset` shows the headset's pages in a window, with the mouse as the pointer: to try the player, or to
explain it, without a headset.

Unknown keys and values of the wrong type are reported: on the waiting screen, in the diagnostics
panel and to the Control Server (`errors`). Keys starting with `_` are comments. Start from
`config/config.example.json`, which lists every key with its default.

## Keys

### Films of this device

| Key | Default | Meaning |
|---|---|---|
| `start_film` | `""` | a film that plays as soon as the player starts (a path; a relative one is in the player's folder `films`). If it is not there yet - a USB drive that appears late - it is looked for every 5 seconds. Empty: the one chosen in the player, if any |
| `start_film_loop` | `true` | it starts over at its end |
| `menu` | `"auto"` | the player's own pages: `auto` = there at once, but in a theatre only after `Esc` (a headset's menu button) is held; `on` = always; `off` = never: the film can only be watched, not paused or left (looking around, F11 and F3 still work) |

### Identity and server

| Key | Default | Meaning |
|---|---|---|
| `client_id` | `"VR-01"` | the player's name in the Control Server window, unique per player (`VR-01` …). Letters, digits, `-`, `_`, `.` |
| `server_url` | `"ws://192.168.10.2:8080/ws/v1/device"` | Control Server device endpoint (`wss://` if TLS is configured). Media is downloaded from the same host and port over http(s) |
| `device_key` | `""` | the player's own key; the setup file of `5dx theatre players` has it, and joining from the player brings it. Empty: no theatre |

### Where it runs

| Key | Default | Meaning |
|---|---|---|
| `mode` | `""` | `headset` (Android, OpenXR), `pcvr` (a headset on a PC, OpenXR), `flat` (a screen or projector), `dome` (a dome or wrap-around screen). Empty: `headset` on Android; on a PC `pcvr` when it was started with `--xr-mode on` and OpenXR runs, otherwise `flat`. A `headset`/`pcvr` player without a running OpenXR shows the picture on the screen instead, as `flat` |
| `fullscreen` | `true` | `flat` and `dome`: full screen for a player of a theatre, and for any player when the key is given. `false`: a window (F11 switches) |
| `ui_scale` | `0` | a window: how large the pages are drawn, 1 … 4. `0`: as the desktop asks, larger on a large picture |
| `screen` | `-1` | `flat` and `dome`: the screen to use, 0 = the first. `-1`: where the system puts the window |
| `library_dir` | `""` | the folder for the downloaded videos (a `media` folder is made in it) and the player's own `films`, e.g. a large disk. Empty: the storage folder (above) |

### Picture and sound

| Key | Default | Meaning |
|---|---|---|
| `video_backend` | `"auto"` | how films are decoded: `auto` takes the first way that works. `ffmpeg` (PC), `texture`, `compositor` (headset) or `builtin` (`.ogv`) allows only that one (VIDEO_FORMATS.md) |
| `ffmpeg_program` | `""` | PC: the FFmpeg program to use. Empty: the one in the folder `ffmpeg` beside the player, else the computer's own |
| `hardware_decoding` | `"auto"` | PC: the graphics card decodes: `auto` = large H.265, VP9 and AV1 films; `on`; `off` |
| `max_picture_width` | `0` | PC: no picture wider than this is asked of FFmpeg, e.g. 4096. `0`: as wide as the film (made smaller by itself on a computer that cannot keep up) |
| `headset_sharpness` | `1.3` | a headset: how much finer than its maker recommends the picture is drawn, 0.5 … 2. Lower it if the picture judders |
| `compositor_vertical_flip` | `"auto"` | only for the way `compositor`: `auto` (Meta + OpenGL, or Pico + Vulkan, are flipped), `on`, `off`. Change it only if films are upside down with it |
| `display_refresh_rate` | `0` | requested headset refresh rate in Hz (e.g. 72, 90). `0` = runtime default. The nearest supported rate is used |
| `yaw_offset_deg` | `0.0` | turns the picture (and the motion frame) about the vertical axis. Positive = to the left. Use it when the seat's forward direction differs from the headset's recentred forward |
| `flat_screen_distance_m` | `3.0` | (also in the player's settings) distance of the virtual screen for 2D/3D programmes (on a PC screen the picture fills the window at any distance) |
| `flat_screen_width_m` | `4.0` | (also in the player's settings) width of the virtual screen in a headset (height follows the video aspect) |
| `flat_aspect` | `0.0` | force the per-eye aspect ratio of flat programmes (e.g. `1.7778`). `0` = from the video size (VIDEO_FORMATS.md) |
| `sphere_radius_m` | `50.0` | radius of the 180/360 projection sphere (kept centred on the eyes, so the picture is at "infinity") |
| `swap_eyes` | `false` | swap left/right for stereo files that are authored the other way round |
| `volume` | `1.0` | the theatre's programmes: audio volume 0–1 |
| `black_screen_mutes_audio` | `true` | BLACK_SCREEN also mutes the programme audio |
| `idle_message` | `"Please wait - the show will begin shortly"` | text shown (dimmed) when nothing is playing. Never shown during BLACK_SCREEN |

### Mode dome (a 180/360 video as a fisheye picture)

A dome projector (or a wrap-around screen fed by one) expects a *fisheye* (domemaster) picture: a
circle, its centre straight up, the front at the bottom. In mode `dome` the player makes one from a
180 or 360 programme, live, for the dome's own field of view. A flat programme - for example a
file that is already a domemaster - is shown as it is.

| Key | Default | Meaning |
|---|---|---|
| `dome_projection` | `"fisheye"` | `fisheye`: as above. `view`: a 180/360 programme is shown as a camera view, like on a screen |
| `dome_fov_deg` | `180` | the angle the fisheye circle covers (90 … 360): 180 for a hemisphere dome |
| `dome_tilt_deg` | `0` | how far the dome's centre leans towards the front (−90 … 90): 0 for a horizontal dome, e.g. 30 for a tilted planetarium dome |
| `dome_yaw_deg` | `0` | turns the picture about the dome's centre (−180 … 180) |

Try values out with the player running: the arrow keys turn the picture (15°), Page Up/Down tilt
it (5°), + and - change the field of view (5°). The diagnostics panel (F3) shows the values; write
them into `config.json`, because what the keys change is forgotten when the player restarts.

### Synchronisation

| Key | Default | Meaning |
|---|---|---|
| `drift_deadband_ms` | `15` | no correction while the filtered drift is within ±deadband |
| `drift_rate_gain` | `0.5` | playback-rate change per second of drift (0.5: 40 ms ahead → 2 % slower) |
| `drift_max_rate_delta` | `0.03` | rate correction limit (±3 %). Values up to 0.1 are accepted. Larger changes become audible |
| `drift_hard_resync_ms` | `250` | above this drift for 3 consecutive samples (0.3 s) → controlled seek |
| `drift_resync_cooldown_s` | `5.0` | minimum time between two hard resyncs |
| `seek_latency_ms` | `120` | how long a seek takes to show a frame (used where a decoder does not know it itself: the headset's and Theora's). The player seeks to *expected + latency* so the picture lands in sync. Tune it if the diagnostics show a constant drift right after resyncs (positive drift → lower the value) |
| `start_latency_ms` | `30` | the decoder is started this much before `start_at` so the first frame appears on time |
| `status_interval_s` | `1.0` | STATUS report period to the server (0.2–10) |
| `time_sync_interval_s` | `2.0` | TIME_SYNC period after the initial burst (0.5–30) |

### Media cache

| Key | Default | Meaning |
|---|---|---|
| `cache_reserve_mb` | `512` | free space that must remain after a download |
| `prefetch_all` | `true` | download every published programme in the background. `false` = only when a programme is prepared |
| `verify_cache_on_start` | `false` | re-hash every cached file in the background at start-up (slow for large libraries; corruption is also caught by the fingerprint check before each playback) |
| `keep_unlisted_media` | `false` | keep files that the server no longer lists |

### Motion compensation (optional)

| Key | Default | Meaning |
|---|---|---|
| `motion_compensation` | `false` | keep the picture fixed to the seat while the platform moves. Uses the programme's `.motion` file on the shared timeline |
| `motion_engage_s` | `2.0` | blend-in/out time when playback starts or stops |
| `compensation_pivot_below_eyes_m` | `0.7` | distance from the eyes down to the platform's rotation centre |

### Diagnostics

| Key | Default | Meaning |
|---|---|---|
| `show_diagnostics` | `false` | show the diagnostics panel from start-up (commissioning) |
| `diagnostics_hold_s` | `3.0` | how long both grips must be held to toggle the panel (F3 on a keyboard) |

### Interactivity (the hub of 5Dx Editor, through the 5Dx plug-in)

| Key | Default | Meaning |
|---|---|---|
| `play_url` | `""` | address of the interactive hub (`5dx play run` prints it as "game"), e.g. `ws://192.168.10.2:47020/ws`. Empty: no hub; the player only plays the Control Server's programmes |
| `seat` | `""` | this player's seat as the hub names it (`[[play.seats]] id`). Empty: the `client_id` |
| `answer_keys` | `true` | the keys 1-4 answer a question and A-D are the seat's buttons (a keyboard, a presenter's remote, a keypad) |
| `seat_buttons` | `true` | the seat's buttons go to the hub when no question is open: A-D, a game controller's A B X Y, the headset controllers' A B (right hand) and X Y (left hand). `false`: they only answer questions |
| `prompt_dwell_s` | `1.2` | how long an answer must be looked at to be chosen (0.3 … 5) |
| `prompt_distance_m` | `1.6` | how far in front of the viewer the question appears (0.8 … 5) |
| `prompt_result_s` | `4.0` | how long the result stays after the hub has counted (0: not shown) |
| `extra_scene` | `""` | a scene of your own build of the player (`res://….tscn`), added under the XR origin when the player starts. Its scripts can use the plug-in's `FiveDx` (README.md, "The interactivity plug-in") |

## Example

A headset:

```json
{
  "client_id": "VR-07",
  "server_url": "ws://192.168.10.2:8080/ws/v1/device",
  "device_key": "6c1f0b7d9e2a4c3b8a17f0d2e4b6a8c0d1e2f3a4",
  "display_refresh_rate": 90
}
```

A dome projector on the second screen, tilted 30°, answering an interactive hub as seat DOME:

```json
{
  "client_id": "VR-21",
  "server_url": "ws://192.168.10.2:8080/ws/v1/device",
  "device_key": "…",
  "mode": "dome",
  "screen": 1,
  "dome_tilt_deg": 30,
  "play_url": "ws://192.168.10.2:47020/ws",
  "seat": "DOME"
}
```

A computer in an exhibition that shows one film, full screen, and nothing else:

```json
{
  "start_film": "C:/films/reef_360_TB.mp4",
  "fullscreen": true,
  "menu": "off"
}
```

Shared settings for all headsets can live in one base file:
`tools/provision_headset.sh -c base.json -f players/VR-07.json …` writes the base file with the
player's own name, address and key (and, with `-p` and `-S`, `play_url` and `seat`).

## Motion compensation — commissioning procedure

Inside-out headset tracking sees the head move with the platform. Without compensation, the
picture stays fixed to the *room*, so a platform pitch shows up as a picture movement. That can
contradict the platform's tilt cues, which are meant to feel like acceleration, not rotation. With
compensation, the player applies the platform pose of the current timeline position to the
picture, in the same coordinates as the Motion Controller (X forward, Y left, Z up; positive pitch
= nose down). The picture then stays fixed to the seat.

Limitations:

* The player uses the programme's `.motion` samples, not the platform's measured pose. Runtime
  limiting, the engage ramp and pause/stop behaviour of the Motion Controller can make the real
  pose differ slightly.
* Recentring and `yaw_offset_deg` must align the headset's forward with the platform's forward.

Enable it only after this check, with a technician on the platform:

1. Sit on the platform facing forward and recentre the headset (hold the Meta/Pico button).
2. Set `motion_compensation: true`, `show_diagnostics: true`, and push the config.
3. Play a programme with clear pitch and roll. While the platform pitches nose-down, the picture
   must stay steady relative to the seat. If it moves twice as much, the signs are reversed, so do
   not use the feature. If it moves sideways, adjust `yaw_offset_deg` (the platform's forward
   relative to the recentred forward).
4. Repeat on two headsets. Disable the feature if the result is not clearly better. Some riders
   tolerate a room-fixed picture better.
