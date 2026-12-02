# 5Dx Player — Installing headsets and PCs

This guide sets up players: headsets (Meta Quest, Pico) and PCs (Windows, Linux) for screens,
projectors, domes and PC VR headsets. Building the APKs and the PC programs is in BUILDING.md.

## 1. What you need

* The **Control Server** of 5Dx Editor 5.1.0 running on the theatre computer (the Control
  Server window, or `5dx theatre up`), for example at `192.168.10.2:8080`.
* The builds (BUILDING.md): `5Dx-Player-5.1.0-quest.apk` / `…-pico.apk`,
  `5Dx-Player-5.1.0-windows-x86_64.zip`, `5Dx-Player-5.1.0-linux-x86_64.tar.gz`.
* For headsets: a computer with **adb** (Android platform-tools) and **python3**.
* For PCs: Windows 10/11 or Linux (x86_64) with a graphics card that does OpenGL 3.3. A PC VR
  headset needs its OpenXR runtime (SteamVR, Meta Quest Link, Monado …).
* A dedicated network for the players: wired for PCs where possible; for headsets a Wi-Fi 5/6
  access point (WPA2/WPA3, no client isolation, no captive portal, a 5 GHz channel of its own).
  The theatre computer must accept TCP 8080 (and 47020 for an interactive hub) from the players.

adb on Linux:

```sh
sudo apt-get install -y android-tools-adb          # Debian/Ubuntu
# or the official platform-tools:
wget https://dl.google.com/android/repository/platform-tools-latest-linux.zip
unzip platform-tools-latest-linux.zip && export PATH="$PWD/platform-tools:$PATH"
```

On Windows: `https://dl.google.com/android/repository/platform-tools-latest-windows.zip`
(Meta Quest also needs the Oculus ADB driver).

## 2. A setup file for each player

Every player has a name (VR-01, VR-02 …) and its own key. The Editor writes both, with the
server's address, into one file per player - in the Control Server window (*Player setup files…*)
or on the theatre computer:

```sh
5dx theatre players                       # players = the count set in theatre.toml
5dx theatre players --count 6 --address 192.168.10.2
# -> ~/5Dx/theatre/players/VR-01.json … VR-06.json
```

`--address` is the theatre computer's address on the players' network (found by itself when it is
left out). A setup file is a complete `config.json`; more keys can be added to it
(CONFIGURATION.md). Screens and headsets use the same kind of file: give each player its own.

## 3. Headsets

### Prepare each headset (once)

1. **Developer mode.** Meta Quest: join a developer organisation at developers.meta.com, then
   switch on *Developer Mode* in the Meta Horizon phone app (Devices → Headset settings). Pico:
   Settings → General → About → tap *Software version* 7 times, then switch on *USB debugging*.
2. Connect the headset by USB-C, put it on and accept **Allow USB debugging** (tick *Always
   allow*). `adb devices` must list it as `device`.
3. Join the theatre's Wi-Fi.
4. **Boundary**: a *stationary* (seated) boundary, set while sitting in the seat facing the
   platform's forward direction.
5. Optional, Quest: keep it awake when nobody wears it (until reboot):
   `adb shell am broadcast -a com.oculus.vrpowermanager.prox_close`, and a long screen-off time.

### Install the player and its configuration

```sh
tools/provision_headset.sh -f ~/5Dx/theatre/players/VR-01.json \
    -a 5Dx-Player-5.1.0-quest.apk --disable-proximity
```

It installs the APK, writes `/sdcard/Android/data/org.fivedx.player/files/config.json` and
starts the player. Options: `-s SERIAL` picks one of several headsets (`adb devices -l`);
`-c base.json` adds shared settings; `-p ws://192.168.10.2:47020/ws -S A1` connects it to an
interactive hub as seat A1; `--no-start`. Several headsets, one after the other:

```sh
for n in 01 02 03 04 05 06; do
  read -r -p "Connect VR-$n and press Enter " _
  tools/provision_headset.sh -f ~/5Dx/theatre/players/VR-$n.json -a 5Dx-Player-5.1.0-quest.apk
done
```

Without the script:

```sh
adb install -r 5Dx-Player-5.1.0-quest.apk
adb shell mkdir -p /sdcard/Android/data/org.fivedx.player/files
adb push ~/5Dx/theatre/players/VR-01.json /sdcard/Android/data/org.fivedx.player/files/config.json
adb shell am start -n org.fivedx.player/com.godot.game.GodotApp
```

A new name or address never needs a new APK: push another `config.json` and restart the player
(`adb shell am force-stop org.fivedx.player`, then start it again).

## 4. PCs: screens, projectors, domes, PC VR headsets

### Windows

1. Unpack `5Dx-Player-5.1.0-windows-x86_64.zip`, e.g. to `C:\5DxPlayer`.
2. Copy the player's setup file into that folder as `config.json`:

   ```bat
   copy VR-07.json C:\5DxPlayer\config.json
   ```

3. Start `5Dx Player.exe`. Windows SmartScreen warns about an unsigned program the first
   time: *More info → Run anyway*.
4. Start it with Windows: a shortcut to the program in the start-up folder
   (`Win+R`, `shell:startup`).

### Linux

```sh
mkdir -p ~/5DxPlayer
tar -xzf 5Dx-Player-5.1.0-linux-x86_64.tar.gz -C ~/5DxPlayer --strip-components=1
cp ~/5Dx/theatre/players/VR-07.json ~/5DxPlayer/config.json
~/5DxPlayer/5dx-player.x86_64
```

Start it with the desktop session:

```sh
mkdir -p ~/.config/autostart
tee ~/.config/autostart/5dx-player.desktop >/dev/null <<EOF
[Desktop Entry]
Type=Application
Name=5Dx Player
Exec=$HOME/5DxPlayer/5dx-player.x86_64
X-GNOME-Autostart-Delay=5
EOF
```

### Which screen, which mode

Add to `config.json` (CONFIGURATION.md has every key):

| Use | Keys |
|---|---|
| a screen or projector | nothing: `mode` is `flat` on a PC. `"screen": 1` picks the second screen; `"fullscreen": false` a window |
| a dome or a wrap-around screen | `"mode": "dome"`, then `dome_fov_deg`, `dome_tilt_deg`, `dome_yaw_deg` (CONFIGURATION.md) |
| a PC VR headset | start `5Dx Player - PC VR.bat` (Linux: `5dx-player-pcvr.sh`) with the headset's OpenXR runtime running. It passes `--xr-mode on -- --mode=pcvr` |

On a screen, F11 switches between full screen and a window, Esc gives a window, F3 opens the
diagnostics. Drag the picture to look around a 180/360 video.

## 5. Videos: add and remove them once, at the Control Server

A video is added once - in the Control Server window, or on the theatre computer:

```sh
5dx theatre add ride.mp4 ride.motion          # the code comes from the .motion file
5dx theatre remove 101
```

Every player receives the server's list and downloads what it does not have, in the background:
headsets into `/sdcard/Android/data/org.fivedx.player/files/media/`, PCs into
`%APPDATA%\5DxPlayer\media\` (Windows) or `~/.local/share/5DxPlayer/media/` (Linux),
or `library_dir`. Each file is checked with SHA-256 and kept under its checksum, so a changed video
is a new file and an unchanged one is never fetched twice. A video removed at the server is
deleted from the players (`keep_unlisted_media: true` keeps it; such a file cannot be played until
the server lists it again, and adding the same file again finds it by its checksum without a new
download).

* Storage: the sum of the published videos plus `cache_reserve_mb` (512 MB).
* Before a show: every player shows the cache as `idle` with no failures (Control Server window,
  or the diagnostics panel). A player that does not have a video when **Play** is pressed answers
  "not ready"; it joins the running programme at the right position when its download ends.
* What a PC plays: MP4 in H.264 (not H.265), VP8/VP9 in `.webm`/`.mkv`, Ogg Theora `.ogv`. What a
  headset plays: mono MP4, and any layout in `.ogv` (VIDEO_FORMATS.md).

## 6. Check

1. Start the player: the dim waiting text shows its name while it connects. Without a
   `config.json` it says where it looked.
2. It appears in the Control Server window as online, with its version and a clock offset.
3. Diagnostics (both grips for 3 s, or F3): server ONLINE, mode, cache, free storage, clock samples.
4. **Play**: every player starts at the same moment; drift stays within ±15 ms.
5. Switch the access point off for 20 s: playback goes on, the player reconnects and the drift
   comes back without a restart.

With an interactive hub (`play_url`, `seat`): the hub's operator page shows the seat with
"+ headset"; the diagnostics line "Interactive" says "online, seat A1". Ask a test question from the
operator page and answer it (look at an answer, a trigger, the keys 1-4, or A-D).

## 7. Updating

* **PC**: replace the program's folder and keep `config.json`. The downloaded videos are kept (they
  are in the user folder, not the program's).
* **Headset**: `adb install -r 5Dx-Player-5.1.0-quest.apk` keeps `config.json` and the
  videos - when the new APK is signed with the same key as the installed one. An APK signed with
  another key (a different computer's debug key, or a workflow run without the repository's key,
  BUILDING.md section 1) is refused with `INSTALL_FAILED_UPDATE_INCOMPATIBLE`. Then:

  ```sh
  adb uninstall org.fivedx.player          # removes the app, its videos and config.json
  tools/provision_headset.sh -f ~/5Dx/theatre/players/VR-01.json -a 5Dx-Player-5.1.0-quest.apk
  ```

  The videos are downloaded again.
* **From Extended 4D Player 2.0.0 or VR Player 1.x**: 5Dx Player is another app to a headset
  (`org.fivedx.player`), and it works with 5Dx Editor 5.1.0 only. Remove the earlier app with
  `adb uninstall org.theatre4d.vrplayer` and set the headset up as a new one (section 3). On a
  PC, put `config.json` into the new program's folder; the folder `media` can be moved from the
  earlier player's user folder (`Extended4DPlayer`) to the new one (`5DxPlayer`, section 5) - the
  videos are the same - or they are downloaded once more.

## 8. Uninstalling

```sh
adb uninstall org.fivedx.player           # headset: the app, its videos and config.json
```

PC: delete the program's folder and the media folder named in section 5.
