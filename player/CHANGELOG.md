# Changelog

All notable changes to this product are documented here. The project uses semantic versioning.
Version 2.0.0 was called "Extended 4D Player", versions 1.x "4D VR Theatre - VR Player".

## 6.0.0 - 2026-12-26

A player for films, in a headset and on a computer - and still the theatre's player. For 5Dx Editor 6.0.0.

**New**

- **It plays without a setup file.** The player starts with its own pages: the films of this device, the theatre,
  the settings. Films are opened with a button, dragged into the window, named on the command line, or lie in the
  headset's folders Movies and Download. The list shows a still of each film, its length and its size.
- **Real controls** on a computer and in the headset: play, pause, 10 seconds back and on, a time line, volume, from
  the start, again and again, look straight ahead, full screen or the size of the screen; keys, mouse, controllers,
  bare hands. They vanish while the film plays.
- **Every film finds its layout**: flat, 180 or 360, 2D or 3D, from what the file says (also VR180 cameras' files), from
  its name or its shape. A wrong guess is put right with one press, and remembered.
- **3D films from ordinary MP4 in the headset.** The headset's hardware decoder draws into the player's own
  picture, and each eye gets its part. Up to now 3D needed `.ogv`.
- **H.265, AV1, ProRes and nearly everything else on a computer**, also 10 bit and HDR files: the FFmpeg program in the
  folder `ffmpeg` decodes, in place of the add-on EIRTeam.FFmpeg. Repeating films go on without a gap; a computer
  that cannot keep up shows a smaller picture instead of a jerky one; the graphics card can decode.
- **Joining a theatre from the player**: it finds the theatres of its network, shows a four-digit code, and is let in on
  the Editor's page Theatre. It can leave again. Setup files work as before.
- **For exhibitions**: a film that plays when the player starts, again and again (`start_film`); *Visitors can only
  watch*; a headset that is put on by the next visitor starts the film anew.
- *Start in the headset* on a computer with a VR headset. `--preview-headset` shows the headset's pages in a window.
- New keys: `start_film`, `start_film_loop`, `menu`, `ui_scale`, `ffmpeg_program`, `hardware_decoding`,
  `max_picture_width`, `headset_sharpness`; new values `ffmpeg` and `texture` of `video_backend`.

**Changed**

- A player without `config.json` is no longer a black screen with a line of text.
- In a theatre the player's own pages open only when Esc, or a headset's menu button, is held.
- If a way of playing fails, the next one is tried before the film is given up.
- The diagnostics panel is as large as its text and shows what decodes, the size and the pictures a second; the
  theatre's lines are there only in a theatre.
- The APKs ask for one permission more: to see the films in Movies and Download. Bare hands are switched on.
- The picture in a headset is drawn finer than before (`headset_sharpness`).

**Fixed**

- The hole for the headset's own layer (`compositor`) lay behind the layer: it would have stayed black.
- The colours of `.ogv` films differ from the same film as MP4 unless they are made with the Rec. 601 matrix: the
  documented command does that now.

Run by its author for the first time, in Godot 4.6.3 on Linux, in a theatre and with a simulated headset; not on a real
headset and not on Windows (BUILDING.md, section 7).

## 5.1.0 - 2026-12-01

5Dx Player: Extended 4D Player 2.0.0 under new names, for 5Dx Editor 5.1.0. What it does is the
same. The number is the Editor's: 3.x and 4.x were never used, and trial builds numbered 5.0.0 were
made earlier and withdrawn - 5.1.0 is not built on them and contains none of their changes.

- The program is **5Dx Player** (`5Dx Player.exe`, `5dx-player.x86_64`, `5Dx-Player-5.1.0-…`); the
  folder of its files is `5DxPlayer`.
- The Android package is **`org.fivedx.player`** (version code 6). To a headset it is another app
  than Extended 4D Player and VR Player (`org.theatre4d.vrplayer`): it does not install over them
  (INSTALL.md, section 7).
- It speaks protocol **`5dx/1`** (was `4D-VR-THEATRE/1`), also in its answer to the server's
  challenge: it works with the Control Server of 5Dx Editor 5.1.0 and with no earlier one.
- `.motion` files (for `motion_compensation`) are those of 5Dx Editor: they call themselves
  `5dx-motion` and begin with the bytes `5DMOTION`.
- The interactivity plug-in is that of 5Dx Editor 5.1.0: `addons/fivedx`, autoload `FiveDx`,
  classes `FiveDxLink` and `FiveDxSeatMotion`, settings `fivedx/…`. A scene of your own
  (`extra_scene`) says `FiveDx` where it said `FourD`.
- Not changed: the keys of `config.json`, the modes, the video formats, the command line.
- The test files (the `.motion` samples, the answer to the challenge) were made again under the
  new names; the static checks were run again. Not run in Godot, in a headset or on a PC by the
  author (BUILDING.md, section 7).
- Fixed after the first run of the GitHub workflow (the first time the unit tests ran in Godot;
  63 of 65 had passed): the clock estimate kept its samples in 32-bit floats, which rounded the
  offset to the server's clock (Unix time) by up to a minute - they are 64-bit now; a video that
  stopped by itself at its end was not paused, so its backend still counted it as playing; a test
  message used `%g`, which GDScript does not know. The workflow makes the PC programs' folders
  before exporting (Godot exports only into a folder that exists) and asks the Android SDK set-up
  for `platform-tools` only (its default also asks for `tools`, which Google no longer offers).
  While it builds, no export preset is "runnable": with the Quest preset runnable, the editor
  looked for headsets with adb and aborted while closing (exit code 134). Every Godot step runs
  through `tools/ci/run.sh`, which puts the end of a failing step's output into an annotation
  (readable without a GitHub account) and lets an abort while closing pass only when the step's
  result is there.

---

Everything below was written for Extended 4D Player and VR Player and is kept as it was: the names
in it are those of that time.

## 2.0.0 - 2026-12-01

Extended 4D Player: the VR Player for headsets, PCs, screens and domes, with the Editor's
interactivity plug-in built in.

- **Windows and Linux programs** besides the Quest and Pico APKs. On a PC, MP4 (H.264), MKV and WebM
  (VP8/VP9) play in every layout through the FFmpeg add-on EIRTeam.FFmpeg, inside Godot's own video
  player (the builtin backend); headsets keep the hardware decoder for mono MP4.
- **Modes** (`mode`): `headset`, `pcvr` (a PC VR headset; the start files pass `--xr-mode on`),
  `flat` (a screen or projector: `fullscreen`, `screen`, F11, drag to look around) and `dome` (a
  180/360 programme as a fisheye picture: `dome_fov_deg`, `dome_tilt_deg`, `dome_yaw_deg`, tried
  out live with the arrow keys, Page Up/Down, + and -). `library_dir` puts the videos elsewhere.
- **The interactivity plug-in of Extended 4D Editor 3.5** (`addons/fourd_theatre`, autoload
  `FourD`) is part of the project, unchanged. The player's own copy of its link (`play_link.gd`) is
  gone: questions, answers and the hub link go through `FourD`. New: the seat's buttons - the keys
  A-D, a game controller's A B X Y, the headset controllers' A B X Y - go to the hub (`seat_buttons`)
  and answer open questions; the keys 1-4 and a click answer too. `extra_scene` adds a scene of your
  own build to the player, which can use everything the plug-in offers.
- Every configuration key can be given on the command line (`-- --mode=dome --screen=1`);
  `config.json` is also read next to the program. A player without a `config.json` says where it
  looked.
- The Control Server receives `mode` and `ffmpeg` in the player's capabilities.
- Builds: `.github/workflows/build.yml` (tests, Windows, Linux, Quest, Pico; a release for a tag),
  Godot 4.7.2, OpenXR vendors 5.2.0; pinned downloads with checksums; one signing key for the APKs
  from repository secrets.
- `tools/provision_headset.sh -f players/VR-01.json` takes the Editor's setup file.
- The Android package stays `org.theatre4d.vrplayer` (version code 3): an APK signed with the same
  key installs over VR Player 1.x and keeps its `config.json` and videos.
- Not run in Godot, in a headset or on a PC by the author (README, "Verification status").

## 1.1.0 - 2026-11-18

- Questions in a film: with `play_url` set, the player connects to the interactive hub of Extended
  4D Editor 3.3 (`fourdvr play run`) and shows the hub's questions in front of the video. Answering:
  look at an answer for `prompt_dwell_s`, or look and pull a trigger; the result is shown afterwards.
- New configuration keys `play_url`, `seat`, `prompt_dwell_s`, `prompt_distance_m`, `prompt_result_s`;
  command line `--play=` and `--seat=`; `tools/provision_headset.sh -p URL -S SEAT`.
- The diagnostics panel has a line "Interactive".
- Nothing else changes: the link to the Control Server, playback and synchronisation are those of
  1.0.0, and with an empty `play_url` (the default) the player behaves exactly as before.
- Not run in a headset or in Godot by the author (see README, "Verification status").

## 1.0.0 - 2026-11-02

- First release: Godot 4.5+/OpenXR VR player for Meta Quest 3/2 and Pico 4.
- Nine layouts (2D, 3D SBS/OU, 180 and 360 mono/SBS/OU): hardware decoder for mono MP4, Ogg Theora for all layouts.
- Scheduled start on the shared master clock, drift correction by playback rate and controlled hard resync, looping, programme switch, BLACK_SCREEN.
- Local media cache with manifest prefetch, resumable downloads, SHA-256 verification, fingerprint corruption check, free-space check, cleanup.
- Network-loss tolerant playback with automatic reconnection and resynchronisation.
- Hidden diagnostics panel; client ID and server settings in config.json (no rebuild).
- Optional motion compensation from the programme's .motion file (off by default).
