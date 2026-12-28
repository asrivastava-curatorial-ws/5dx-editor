# 5Dx Player — Installing headsets and PCs

This guide sets up players: headsets (Meta Quest, Pico) and PCs (Windows, Linux) for screens,
projectors, domes and PC VR headsets. Building the APKs and the PC programs is in BUILDING.md.

## 1. What you need

* The builds (BUILDING.md): `5Dx-Player-6.0.0-quest.apk` / `…-pico.apk`,
  `5Dx-Player-6.0.0-windows-x86_64.zip`, `5Dx-Player-6.0.0-linux-x86_64.tar.gz`.
* For headsets: a computer with **adb** (Android platform-tools) and **python3**.
* For PCs: Windows 10/11 or Linux (x86_64) with a graphics card that does OpenGL 3.3. A PC VR
  headset needs its OpenXR runtime (SteamVR, Meta Quest Link, Monado …).

That is all for watching films of your own. For a theatre also:

* The **Control Server** of 5Dx Editor running on the theatre computer (the Editor's page Theatre, or
  `5dx theatre up`), for example at `192.168.10.2:8080`.
* A dedicated network for the players: wired for PCs where possible; for headsets a Wi-Fi 5/6
  access point (WPA2/WPA3, no client isolation, no captive portal, a 5 GHz channel of its own).
  The theatre computer must accept TCP 8080, UDP 47830 (players that look for the theatre) and, for an
  interactive hub, TCP 47020 from the players. Ubuntu with a firewall:
  `sudo ufw allow 8080/tcp && sudo ufw allow 47830/udp && sudo ufw allow 47020/tcp`.

adb on Linux:

```sh
sudo apt-get install -y android-tools-adb          # Debian/Ubuntu
# or the official platform-tools:
wget https://dl.google.com/android/repository/platform-tools-latest-linux.zip
unzip platform-tools-latest-linux.zip && export PATH="$PWD/platform-tools:$PATH"
```

On Windows: `https://dl.google.com/android/repository/platform-tools-latest-windows.zip`
(Meta Quest also needs the Oculus ADB driver).

## 2. Joining a theatre

Every player of a theatre has a name (VR-01, VR-02 …) and its own key. It gets them in one of two ways.

**From the player itself** (5Dx Editor 6.0): start the player, open its page **Theatre**, and press *Join*
beside the theatre - or type the address of its computer. The player shows four digits. On the theatre
computer, the Editor's page Theatre shows the same digits: choose the player's name and press **Let it in**
(or `5dx theatre let-in`, then `5dx theatre let-in 4821 --as VR-02`). The player writes name, address and key
into its `config.json` and is connected from then on, also after a new start. *Leave the theatre* on the same page
takes it out again.

**With a setup file**, for many players or without touching them. The Editor writes one per player - on the page
Theatre (*Setup files for the players…*) or on the theatre computer:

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

### Install the player

For films of your own, or to join a theatre from the headset itself, the app is enough:

```sh
adb install -r 5Dx-Player-6.0.0-quest.apk
```

It is then among the headset's apps (Quest: *Library ▸ Unknown sources*). Copy films into the headset's folder
**Movies** or **Download**: connect the cable, allow access in the headset, and it appears on the computer like a
USB stick; or `adb push film.mp4 /sdcard/Movies/`. The player asks once whether it may see them.

### Install the player with a setup file

```sh
tools/provision_headset.sh -f ~/5Dx/theatre/players/VR-01.json \
    -a 5Dx-Player-6.0.0-quest.apk --disable-proximity
```

It installs the APK, writes `/sdcard/Android/data/org.fivedx.player/files/config.json` and
starts the player. Options: `-s SERIAL` picks one of several headsets (`adb devices -l`);
`-c base.json` adds shared settings; `-p ws://192.168.10.2:47020/ws -S A1` connects it to an
interactive hub as seat A1; `--no-start`. Several headsets, one after the other:

```sh
for n in 01 02 03 04 05 06; do
  read -r -p "Connect VR-$n and press Enter " _
  tools/provision_headset.sh -f ~/5Dx/theatre/players/VR-$n.json -a 5Dx-Player-6.0.0-quest.apk
done
```

Without the script:

```sh
adb install -r 5Dx-Player-6.0.0-quest.apk
adb shell mkdir -p /sdcard/Android/data/org.fivedx.player/files
adb push ~/5Dx/theatre/players/VR-01.json /sdcard/Android/data/org.fivedx.player/files/config.json
adb shell am start -n org.fivedx.player/com.godot.game.GodotApp
```

A new name or address never needs a new APK: push another `config.json` and restart the player
(`adb shell am force-stop org.fivedx.player`, then start it again).

## 4. PCs: screens, projectors, domes, PC VR headsets

### Windows

1. Unpack `5Dx-Player-6.0.0-windows-x86_64.zip`, e.g. to `C:\5DxPlayer`. Keep the folder together: `ffmpeg`
   holds the program that decodes the films.
2. Start `5Dx Player.exe`. Windows SmartScreen warns about an unsigned program the first
   time: *More info → Run anyway*.
3. For a theatre: join it on the player's page Theatre (section 2), or copy its setup file into the folder as
   `config.json`:

   ```bat
   copy VR-07.json C:\5DxPlayer\config.json
   ```

4. Start it with Windows: a shortcut to the program in the start-up folder
   (`Win+R`, `shell:startup`).

### Linux

```sh
mkdir -p ~/5DxPlayer
tar -xzf 5Dx-Player-6.0.0-linux-x86_64.tar.gz -C ~/5DxPlayer --strip-components=1
~/5DxPlayer/5dx-player.x86_64
cp ~/5Dx/theatre/players/VR-07.json ~/5DxPlayer/config.json      # only for a theatre, and only without joining from the player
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
| a screen or projector | nothing: `mode` is `flat` on a PC. `"screen": 1` picks the second screen. A player of a theatre fills the screen, one for your own films opens a window; `"fullscreen": true` or `false` decides otherwise |
| one film, again and again (a kiosk) | in the player: the three dots on the film's card, *Play it when the player starts*; then in the settings *Films in full screen* and *Visitors can only watch*. Or `"start_film": "C:/films/reef.mp4"`, `"fullscreen": true`, `"menu": "off"` |
| a dome or a wrap-around screen | `"mode": "dome"`, then `dome_fov_deg`, `dome_tilt_deg`, `dome_yaw_deg` (CONFIGURATION.md) |
| a PC VR headset | start `5Dx Player - PC VR.bat` (Linux: `5dx-player-pcvr.sh`) with the headset's OpenXR runtime running. It passes `--xr-mode on -- --mode=pcvr` |

On a screen, F11 switches between full screen and a window, F3 opens the diagnostics. Drag the picture to look
around a 180/360 film. In a theatre the player's own pages stay away from visitors: hold Esc for a second to open them.

## 5. Videos: add and remove them once, at the Control Server

A video is added once - on the Editor's page Theatre, or on the theatre computer:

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
* Before a show: every player shows the cache as `idle` with no failures (the page Theatre,
  or the diagnostics panel). A player that does not have a video when **Play** is pressed answers
  "not ready"; it joins the running programme at the right position when its download ends.
* What to encode: MP4 with H.264, or H.265 for large pictures, 2D or 3D: headsets and PCs play both
  (VIDEO_FORMATS.md).

## 6. Check

1. Start the player: the dim waiting text shows its name while it connects.
2. It appears on the Editor's page Theatre as connected, with its version and a clock offset.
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
* **Headset**: `adb install -r 5Dx-Player-6.0.0-quest.apk` keeps `config.json` and the
  videos - when the new APK is signed with the same key as the installed one. An APK signed with
  another key (a different computer's debug key, or a workflow run without the repository's key,
  BUILDING.md section 1) is refused with `INSTALL_FAILED_UPDATE_INCOMPATIBLE`. Then:

  ```sh
  adb uninstall org.fivedx.player          # removes the app, its videos and config.json
  tools/provision_headset.sh -f ~/5Dx/theatre/players/VR-01.json -a 5Dx-Player-6.0.0-quest.apk
  ```

  The videos are downloaded again.
* **From 5Dx Player 5.1.0**: nothing to do but the update; `config.json` stays valid. The Control Server should be
  that of 5Dx Editor 6.0.0 when 3D programmes are `.mp4`.
* **From Extended 4D Player 2.0.0 or VR Player 1.x**: 5Dx Player is another app to a headset
  (`org.fivedx.player`), and it works with 5Dx Editor 5.1.0 and later only. Remove the earlier app with
  `adb uninstall org.theatre4d.vrplayer` and set the headset up as a new one (section 3). On a
  PC, put `config.json` into the new program's folder; the folder `media` can be moved from the
  earlier player's user folder (`Extended4DPlayer`) to the new one (`5DxPlayer`, section 5) - the
  videos are the same - or they are downloaded once more.

## 8. Uninstalling

```sh
adb uninstall org.fivedx.player           # headset: the app, its videos and config.json
```

PC: delete the program's folder and the media folder named in section 5.
