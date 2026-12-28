# 5Dx Player 6.0.0

Plays films - flat, 180° and 360°, in 2D and 3D - in a VR headset, on a computer's screen, on a
projector and in a dome. Alone it plays the films of the device it runs on. In a theatre of **5Dx
Editor** it plays the theatre's programmes in step with the motion platforms, the effects and all
other players.

| Where | Build | How it is started |
|---|---|---|
| Meta Quest 3/2, Pico 4 | `5Dx-Player-6.0.0-quest.apk`, `…-pico.apk` | from the headset's apps |
| a screen or a projector | Windows or Linux | `5Dx Player.exe`, `./5dx-player.x86_64` |
| a VR headset on a computer (SteamVR, Meta Quest Link, Monado) | Windows or Linux | *5Dx Player - PC VR.bat*, `./5dx-player-pcvr.sh`, or *Settings ▸ Start in the headset* |
| a dome or a wrap-around screen | Windows or Linux | `"mode": "dome"`: a 180/360 film as a fisheye (domemaster) picture |

The illustrated manual of 5Dx Editor (`docs/5Dx-Editor-Manual.pdf` in the Editor's repository) has a
chapter about the player for the people who use it. The documents here are the reference.

| | |
|---|---|
| Version | 6.0.0 (protocol `5dx/1` 1.0.0, motion format 1.0, interactive hub `5DPLAY` 1) |
| Works with | 5Dx Editor 6.0.0 and 5.x (joining by itself and 3D `.mp4` in the theatre need 6.0.0) |
| Engine | Godot **4.7** (4.6 is the oldest the OpenXR vendors add-on accepts), Compatibility renderer, OpenXR |
| Platforms | Android (Meta Quest 3/2, Pico 4); Windows 10/11 x86_64; Linux x86_64 |
| Licence | MIT (LICENSE); third-party parts in THIRD_PARTY.md |
| Needs at run time | no Internet, no account, no cloud service |

## Your own films

Start the player: it shows the films of this device. Open one and it plays.

* **On a computer**: *Open a film…*, *Add a folder…*, drag files or folders into the window, or name a
  film on the command line (`"5Dx Player.exe" -- film.mp4`). Films in the folder `films` beside the
  program are listed by themselves.
* **In a headset**: connect it to a computer with its cable, allow access in the headset, and copy films
  into its folder **Movies** or **Download**. The player asks once whether it may see them.
* **How a film is stored** - flat, 180° or 360°; 2D, side by side, over-under - is read from the file
  if the file says so, else guessed from its name and its shape. A wrong guess is put right with the button
  at the top right of the controls, and remembered.
* **Controls**: play, pause, 10 seconds back and on, from the start, again and again, volume, look straight
  ahead again, full screen (or the size of the screen, in a headset). They vanish while the film plays;
  move the mouse, or pull a controller's trigger beside them, and they are back.
* A film that was left in the middle goes on there.
* **For a kiosk**: *Play it when the player starts* (the three dots on a film's card), and in the
  settings *Visitors can only watch*.

| | Mouse and keyboard | Headset |
|---|---|---|
| Look around (180/360) | drag the picture | turn your head |
| Play, pause | click the picture, `Space` | A or X |
| 10 seconds back, on | `←` `→` (with `Shift`: a minute) | thumbstick to the side |
| Volume, mute | `↑` `↓`, `M`; the wheel (flat film) | thumbstick up, down |
| Straight ahead again | `0` | hold the Meta or Pico button |
| Nearer, further | the wheel, `+` `-` (180/360) | *−* and *+* in the controls (flat film) |
| How the film is stored | `F` | the button in the controls |
| Again and again | `L` | the button in the controls |
| Full screen | `F11`, a double click | - |
| The controls | move the mouse | a trigger beside them, B, Y or the menu button |
| Back | `Esc` | *Films* in the controls |
| Open, quit | `Ctrl`+`O`, `Ctrl`+`Q` | - |
| Diagnostics | `F3` | hold both grips for 3 seconds |

In a headset the controllers point; without controllers, bare hands do (pinch = trigger).

What it can play: VIDEO_FORMATS.md. In short, on a computer nearly everything (H.264, H.265, VP9, AV1,
ProRes … in MP4, MOV, MKV, WebM …), in a headset what the headset's own decoder plays (H.264, H.265, VP9;
AV1 on Quest 3).

## In a theatre

The player's page **Theatre** lists the theatres in its network. *Join* shows a four-digit code; on the
theatre's computer, 5Dx Editor shows the same code on its page Theatre, with **Let it in**. From then
on the player belongs to that theatre and connects by itself whenever it starts. (Or give it a setup
file, as before: INSTALL.md, section 3.)

* **Programmes are added once, at the Control Server.** Every player downloads them in the background,
  checks them (SHA-256) and keeps them; one the server no longer lists is deleted. When the show starts, it
  appears by itself, whatever is open on the player.
* **Scheduled, synchronised playback.** PLAY carries a start time on the server's clock; every player
  starts at that instant. Drift is corrected by playing up to 3 % faster or slower and, above 250 ms, with a
  jump (at most one in 5 s). Repeating films go on without a gap.
* **Network loss is not a show stop.** A player keeps playing on its own clock, reconnects and corrects
  its position without a new start.
* **Black screens** blank the picture and the sound; the programme goes on.
* **Questions in a film** (with `play_url`): the hub's questions appear in front of the viewer. Answer by
  looking at an answer (1.2 s), with a trigger, the keys 1-4 or a click. The keys A-D, a game
  controller's and the headset controllers' A B X Y are the seat's buttons.
* **For visitors** the player's own pages stay away while it is in a theatre: hold `Esc` (the menu button
  in a headset) for a second to open them.
* **Diagnostics** and a **status** to the Control Server every second.
* **Motion compensation** (optional, off): CONFIGURATION.md first.

## Where things are kept

| | Windows | Linux | Headset |
|---|---|---|---|
| folder | `%APPDATA%\5DxPlayer` | `~/.local/share/5DxPlayer` | `/sdcard/Android/data/org.fivedx.player/files` |
| the theatre's programmes | `media` | `media` | `media` |
| films the player keeps itself | `films` | `films` | `films` |
| the list of films, the settings | `films.json`, `settings.json` | the same | (the app's own storage) |
| `config.json` (theatre, special settings) | here, or beside the program | here, or beside the program | here |
| the log | `logs\godot.log` | `logs/godot.log` | `adb logcat -s godot` |

## The interactivity plug-in

The player contains the Editor's Godot add-on unchanged (`addons/fivedx`, autoload `FiveDx`). With
`play_url` (the address `5dx play run` prints as "game") and `seat` in `config.json`, the player connects
to the hub as this seat's headset: it shows the hub's questions, and sends the seat's buttons and
answers. Everything else the plug-in offers - events, reactions, scores, a seat's own motion - is there
for a scene of your own: put it into the project, set `"extra_scene": "res://my_scene.tscn"`, build.

## The project

```
scripts/app.gd            joins the parts: pages, films, theatre, keys, controllers
scripts/local/            the films of this device: list, guessing the layout, reading files, playing one
scripts/video/            decoders and the picture: FFmpeg, Android's MediaPlayer, OpenXR layer, Theora
scripts/theatre_link.gd   the theatre: scripts/net, scripts/media, scripts/playback behind one door
scripts/net/              protocol, clock, server link, downloads, finding a theatre
scripts/ui/, scripts/xr/  the pages; the panel, the pointer and the room in a headset
scripts/config/           config.json, the command line, the viewer's own settings
scripts/play/, addons/fivedx/   interactivity
tests/                    91 unit tests (run_tests.gd)
tools/, dist/, config/    headset set-up, checks, start files, the example configuration
```

Other documents: INSTALL.md, VIDEO_FORMATS.md, CONFIGURATION.md, TROUBLESHOOTING.md, BUILDING.md,
PROTOCOL.md, CHANGELOG.md, THIRD_PARTY.md.

## What was tried, and what was not

6.0.0 was run in Godot 4.6.3 on Linux: the pages, films in H.264, H.265, VP9 and Theora, all nine layouts
(compared picture by picture), a theatre (joining, 2D and 3D programmes in step, pause, black screens, a
lost server), a simulated OpenXR headset (Monado), and an exported Linux program with an FFmpeg program
beside it. **Not tried by its author: a real headset, Windows, a dome projector.** The part that shows
films in a headset (Android's decoder drawing into the player's picture) could only be checked against
Godot's and Android's documentation and source; if it fails on a headset, the player falls back to the
OpenXR layer (2D films) and says what went wrong. BUILDING.md, section 7, has the list.

## Safety

The player moves nothing; the platforms are driven by the Editor's motion controller. Headsets worn on a
moving platform add their own risks: disorientation, motion sickness, objects hidden from view. The
theatre's procedures must cover restraint, the emergency stop, supervision and what the Editor's
documents list. This software has **no** safety certification.
