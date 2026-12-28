# 5Dx Player — Building, testing and exporting

The package is the complete Godot project. Two ways to build it, both with free and open-source
tools only (Godot, OpenJDK, the Android SDK command-line tools, FFmpeg, the OpenXR vendors add-on, gdtoolkit):

* **On GitHub** (section 1): the workflow *5Dx Player build* runs the tests and builds all four results. Nothing to
  install.
* **On your own computer** (sections 2-4): Godot 4.7.2 and, for the APKs, the Android SDK.

| Result | Preset | What it needs besides Godot |
|---|---|---|
| `5Dx-Player-6.0.0-quest.apk` | Meta Quest (Android, OpenXR) | OpenXR vendors (`addons/godotopenxrvendors`) |
| `5Dx-Player-6.0.0-pico.apk` | Pico 4 (Android, OpenXR) | OpenXR vendors |
| `5Dx-Player-6.0.0-windows-x86_64.zip` | Windows | the FFmpeg program, in the folder `ffmpeg` beside the player |
| `5Dx-Player-6.0.0-linux-x86_64.tar.gz` | Linux | the same |

The PC programs never contain `addons/godotopenxrvendors`; it can stay in the project. The interactivity plug-in
(`addons/fivedx`) is part of the package and of every build. Up to 5.1.0 the add-on EIRTeam.FFmpeg
(`addons/ffmpeg`) belonged to the PC programs: it is not used any more, delete it if it is still in your project.

## 1. On GitHub

1. The project is the folder `player/` of the Editor's repository; the workflow is
   `.github/workflows/player-build.yml` there. Its tags are `player-v…` - the tags `v…` belong to the Editor.
2. *Actions → 5Dx Player build → Run workflow*, or push a tag: `git tag player-v6.0.0 && git push
   origin player-v6.0.0`.
3. The run has three jobs that do not wait for each other:
   * **Static checks and unit tests**: gdlint, `tools/check_references.py`, shellcheck, then Godot
     4.7.2 imports the project and runs `tests/run_tests.gd`.
   * **Windows and Linux**: downloads the FFmpeg programs (checked by SHA-256), exports both programs, puts FFmpeg
     beside them, **starts the Linux program with a film** and checks that it played it, then packs the zip and the
     tar.gz. A job after it does the same with the Windows program on a Windows machine; it only reports, a release
     does not wait for it.
   * **Meta Quest and Pico**: installs the Android SDK packages, downloads the OpenXR vendors
     add-on (checked by SHA-256) and exports both APKs.
4. The results are the run's artifacts. For a tag, a last job makes a GitHub release with all of
   them and `SHA256SUMS.txt` - when the three jobs succeeded.

Godot and its export templates come from Godot's GitHub release and are checked against its
`SHA512-SUMS.txt` (`tools/ci/install_godot.sh`); they are cached between runs.

### One signing key for the APKs (once)

Android installs an update over an installed app only if both are signed with the same key. Without
a key of its own the workflow makes a new one in every run - then each new APK needs
`adb uninstall` first, which also deletes the headset's videos and `config.json`. Give the
repository one key:

```sh
keytool -genkeypair -keyalg RSA -keysize 2048 -validity 10000 -alias player \
        -keystore player.keystore -storetype pkcs12      # asks for a password; keep the file safe
base64 -w0 player.keystore > player.keystore.b64
```

In the repository: *Settings → Secrets and variables → Actions → New repository secret*:
`ANDROID_KEYSTORE_BASE64` (the content of `player.keystore.b64`), `ANDROID_KEYSTORE_ALIAS`
(`player`), `ANDROID_KEYSTORE_PASSWORD`. Delete `player.keystore.b64` afterwards. Builds made on
your own computer with the same key (section 4) install over the workflow's and the other way round.

## 2. Godot 4.7.2 on your computer

The project uses the **Compatibility** renderer (OpenGL; the renderer for standalone XR) and Godot
**4.7** (4.6 is the oldest the OpenXR vendors add-on 5.2 accepts; seeking in Theora needs 4.5).

Linux (x86_64):

```sh
v=4.7.2
base="https://github.com/godotengine/godot/releases/download/${v}-stable"
wget "$base/Godot_v${v}-stable_linux.x86_64.zip" "$base/Godot_v${v}-stable_export_templates.tpz" "$base/SHA512-SUMS.txt"
grep -E "  Godot_v${v}-stable_(linux.x86_64.zip|export_templates.tpz)$" SHA512-SUMS.txt | sha512sum -c -
unzip "Godot_v${v}-stable_linux.x86_64.zip"
sudo install -m 0755 "Godot_v${v}-stable_linux.x86_64" /usr/local/bin/godot
mkdir -p ~/.local/share/godot/export_templates/${v}.stable
unzip -j "Godot_v${v}-stable_export_templates.tpz" -d ~/.local/share/godot/export_templates/${v}.stable
```

Or `tools/ci/install_godot.sh 4.7.2 linux windows android` (needs sudo for the install step).
Windows: `Godot_v4.7.2-stable_win64.exe.zip` and the same `.tpz` from the release page; templates
with *Editor → Manage Export Templates → Install from file*.

## 3. Windows and Linux programs

```sh
godot --headless --path . --import
mkdir -p build/5Dx-Player-6.0.0-windows-x86_64 build/5Dx-Player-6.0.0-linux-x86_64    # the folders must exist
godot --headless --path . --export-release "Windows" "build/5Dx-Player-6.0.0-windows-x86_64/5Dx Player.exe"
godot --headless --path . --export-release "Linux" "build/5Dx-Player-6.0.0-linux-x86_64/5dx-player.x86_64"
```

The FFmpeg program goes beside them. On your own computer the FFmpeg it already has is enough (`sudo apt install
ffmpeg`); a folder to pass on needs one of its own (LGPL builds of https://github.com/BtbN/FFmpeg-Builds; the names and
checksums are those of the workflow):

```sh
b=https://github.com/BtbN/FFmpeg-Builds/releases/download/autobuild-2026-11-30-12-45
w=ffmpeg-n8.1.3-1018-g945159fc5b-win64-lgpl-8.1
l=ffmpeg-n8.1.3-1018-g945159fc5b-linux64-lgpl-8.1
wget "$b/$w.zip" "$b/$l.tar.xz"
echo "a38f0e8a61686838186ac51e7b81afe3e23a5950b5e9346b38114689da8e02bc  $w.zip
254dbd9798cfd2248168239121a3385f06c6d41919051ebe11a5317c2ac2af5e  $l.tar.xz" | sha256sum -c -
mkdir -p build/5Dx-Player-6.0.0-windows-x86_64/ffmpeg build/5Dx-Player-6.0.0-linux-x86_64/ffmpeg
unzip -j "$w.zip" "$w/bin/ffmpeg.exe" "$w/LICENSE.txt" -d build/5Dx-Player-6.0.0-windows-x86_64/ffmpeg
tar -xJf "$l.tar.xz" -C build/5Dx-Player-6.0.0-linux-x86_64/ffmpeg --strip-components=2 "$l/bin/ffmpeg"
```

Add the start files from `dist/` as the workflow does (its *Export* step).

Try the player from the project without exporting:

```sh
godot --path .                                     # the player on the screen
godot --path . -- "/home/me/Videos/reef 360.mp4"   # with a film
godot --path . -- --preview-headset                # the headset's pages in a window, the mouse points
godot --path . --xr-mode on -- --mode=pcvr         # in a headset on this computer (SteamVR, Monado ... runs)
godot --path . -- --client-id=VR-20 --server=ws://127.0.0.1:8080/ws/v1/device --key=<key>    # in a theatre
```

## 4. APKs for Meta Quest and Pico

### Android toolchain

OpenJDK 17 and the Android SDK packages of Godot 4.7's Android build:

```sh
sudo apt-get install -y openjdk-17-jdk-headless unzip
export ANDROID_HOME="$HOME/android-sdk"
mkdir -p "$ANDROID_HOME/cmdline-tools"
# command-line tools: the current file name is on https://developer.android.com/studio#command-tools
wget -O cmdline-tools.zip "https://dl.google.com/android/repository/commandlinetools-linux-13114758_latest.zip"
unzip -q cmdline-tools.zip -d "$ANDROID_HOME/cmdline-tools" && mv "$ANDROID_HOME/cmdline-tools/cmdline-tools" "$ANDROID_HOME/cmdline-tools/latest"
yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --sdk_root="$ANDROID_HOME" --licenses
"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --sdk_root="$ANDROID_HOME" \
    "platform-tools" "build-tools;36.1.0" "platforms;android-36" "cmake;3.10.2.4988404" "ndk;29.0.14206865"
```

Godot finds Java and the SDK through `JAVA_HOME` and `ANDROID_HOME`, or set them in *Editor →
Editor Settings → Export → Android*.

### OpenXR vendors add-on

```sh
wget -O vendors.zip "https://github.com/GodotVR/godot_openxr_vendors/releases/download/5.2.0-stable/godotopenxrvendorsaddon.zip"
echo "2a3958fff0de2dbdc4f1a036b5e4cfcea12ae7e45f8deebf4b45e5e9718c4e35  vendors.zip" | sha256sum -c -
unzip -q vendors.zip -d /tmp/vendors && cp -r /tmp/vendors/asset/addons/godotopenxrvendors addons/
```

It is a GDExtension, not an editor plug-in: nothing to switch on. The presets already have
*XR Mode = OpenXR*, Gradle build, arm64-v8a, the package `org.fivedx.player` (version 6.0.0, code 7), the permissions
for the network, for keeping awake and for the films in Movies and Download, and the Meta or Pico vendor switch.
Hand tracking (*Project Settings ▸ XR ▸ OpenXR ▸ Extensions*) is on, and optional for the headset.

### Signing and export

Godot signs debug exports with its own debug key (made on first use), or with the key in these
variables - the same key as the workflow's, so updates install over each other:

```sh
export GODOT_ANDROID_KEYSTORE_DEBUG_PATH=$PWD/player.keystore
export GODOT_ANDROID_KEYSTORE_DEBUG_USER=player
export GODOT_ANDROID_KEYSTORE_DEBUG_PASSWORD='…'
godot --headless --path . --import
mkdir -p build
godot --headless --path . --install-android-build-template --export-debug "Meta Quest (Android, OpenXR)" build/5Dx-Player-6.0.0-quest.apk
godot --headless --path . --export-debug "Pico 4 (Android, OpenXR)" build/5Dx-Player-6.0.0-pico.apk
```

`--install-android-build-template` makes the `android/` folder (in `.gitignore`) on the first
export. For a release export use `GODOT_ANDROID_KEYSTORE_RELEASE_PATH/_USER/_PASSWORD` and
`--export-release`. Install with `tools/provision_headset.sh` (INSTALL.md).

## 5. Tests and static checks

```sh
godot --headless --path . --import
godot --headless --path . --script res://tests/run_tests.gd                 # exit code 0 = all passed
godot --headless --path . --script res://tests/run_tests.gd -- --filter=formats
python3 -m pip install "gdtoolkit==4.5.0"
gdlint scripts tests addons/fivedx                                     # uses .gdlintrc
python3 tools/check_references.py .
shellcheck tools/provision_headset.sh tools/ci/install_godot.sh dist/linux/5dx-player-pcvr.sh
```

| Test file | Covers |
|---|---|
| `test_app_config.gd` | keys, types, validation, modes, the command line, `extra_scene`, the example file, joining and leaving a theatre, the viewer's own settings |
| `test_films.gd` | guessing a layout from names and shapes, what MP4 and Matroska files say, FFmpeg's description, the list of films and its file |
| `test_film_session.gd` | an own film from opening to its end, the next way of playing when one fails, going on where it was left |
| `test_theatre_finder.gd` | finding a theatre and its answers |
| `test_headset_pages.gd` | the pointer on the headset's panel, a press on a button, the film's part of the decoder's picture |
| `test_protocol.gd` | envelope, schema checks, HMAC vector of the Python reference, float precision |
| `test_clock_sync.gd` | offset/RTT with noisy and asymmetric samples, drift regression |
| `test_timeline.gd` | scheduled, looping, non-looping, resume; circular drift |
| `test_sync_controller.gd` | deadband, rate correction, hard resync and cooldown, loop boundary |
| `test_formats.gd` | nine layouts; which way of playing a PC and a headset take for which film; the fisheye mapping of mode dome |
| `test_motion_track.gd` | `.motion` files of the Python reference (zlib and raw), corruption, axes |
| `test_downloader.gd` | URLs, HTTP Range, SHA-256 |
| `test_media_cache.gd` | index, fingerprint check, truncated files, manifest clean-up and versions |
| `test_playback_controller.gd` | a whole show with a simulated decoder and clock |
| `test_play_link.gd` | the plug-in's `FiveDxLink`: hello, welcome, a hub that is away or refuses, reconnection |
| `test_fivedx_hub.gd` | the plug-in's `FiveDx` as the player uses it: project settings, the hub's messages as signals, answers and seat buttons, a lost hub |
| `test_prompt_model.gd` | a question: gaze, dwell, trigger, direct answers, the result |
| `test_seat_input.gd` | keys, game controller and headset controller buttons as seat buttons; each press once |

## 6. Updating the pinned versions

The versions are in the workflow (`env`) and in sections 2-4: Godot 4.7.2, FFmpeg 8.1.3 (release
`autobuild-2026-11-30-12-45`), the OpenXR vendors 5.2.0. To move to another release, change the URL and its SHA-256
together, and the Android SDK packages to those of the new Godot version (its
`platform/android/java/app/config.gradle`). The FFmpeg builds of the last day of a month are kept for two years: move on
before the end of 2028, and change THIRD_PARTY.md with it.

## 7. Verification record for release 6.0.0

6.0.0 is the first version its author ran. It was run in **Godot 4.6.3** (Ubuntu 26.10's own package; the workflow
uses 4.7.2) with the Compatibility renderer on Linux, on a computer without a graphics card.

| Check | Result |
|---|---|
| Import, the 91 unit tests (732 checks) | executed, all passed |
| `gdlint scripts tests addons/fivedx`, `tools/check_references.py`, `shellcheck` | executed, no problems |
| Every name of the engine the scripts use, against Godot 4.7's class reference | executed (compared) |
| Films in H.264, H.265, VP9, MPEG-4 and Theora through the FFmpeg program: the right picture at the right time, at other speeds, after jumps, over the seam of a repeating film | executed (numbered pictures read back from the screen) |
| All nine layouts, both eyes swapped and not, four directions, for FFmpeg, Theora and the headset's shader | executed (compared with the calculated picture: none wrong) |
| 4096 x 2048 at 30 pictures a second in full, 5760 x 2880 at 60 made smaller by itself | executed on two processor cores |
| Pages, list, layout chooser, settings, start film, *Visitors can only watch*, mode dome, the headset's pages with `--preview-headset` | executed and looked at |
| A theatre of 5Dx Editor 6.0.0: found, joined with the code, left; six programmes from MP4, 2D and 3D, within 15 ms; pause, black screens, stop, a server that went away and came back | executed |
| OpenXR with Monado's simulated headset: stereo, the pages, the pointer, *Start in the headset* | executed |
| An exported Linux program with an FFmpeg program in its folder `ffmpeg/` | executed (Ubuntu's template and FFmpeg 8.1.2) |
| The FFmpeg builds the workflow takes: checksums, licence, contents | read; **not run** |
| The workflow | read and parsed; **not run** (it runs on GitHub; it plays a film with the Linux and the Windows program it built) |
| The APKs; Android's decoder drawing into the player's picture (`texture`); hands; files in Movies and Download | **not executed**: written against Android's and Godot 4.7's documentation and source |
| A real headset, a PC VR headset, Windows, a dome | **not executed**: no such hardware here |

Before a show: run the workflow (all jobs green), then the checks of INSTALL.md section 6 on one headset and one PC.
