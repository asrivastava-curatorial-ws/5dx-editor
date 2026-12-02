# 5Dx Player — Building, testing and exporting

The package is the complete Godot project. Two ways to build it, both with free and open-source
tools only (Godot, OpenJDK, the Android SDK command-line tools, the two add-ons below, gdtoolkit):

* **On GitHub** (section 1): the workflow `.github/workflows/build.yml` runs the tests and builds all
  four results. Nothing to install.
* **On your own computer** (sections 2-4): Godot 4.7.2 and, for the APKs, the Android SDK.

| Result | Preset | Add-on it needs |
|---|---|---|
| `5Dx-Player-5.1.0-quest.apk` | Meta Quest (Android, OpenXR) | OpenXR vendors (`addons/godotopenxrvendors`) |
| `5Dx-Player-5.1.0-pico.apk` | Pico 4 (Android, OpenXR) | OpenXR vendors |
| `5Dx-Player-5.1.0-windows-x86_64.zip` | Windows | FFmpeg (`addons/ffmpeg`) |
| `5Dx-Player-5.1.0-linux-x86_64.tar.gz` | Linux | FFmpeg |

The presets leave out what a build does not use: the APKs never contain `addons/ffmpeg`, the PC
programs never contain `addons/godotopenxrvendors`. Both add-ons can therefore stay installed in
one project. The interactivity plug-in (`addons/fivedx`) is part of the package and of every
build.

## 1. On GitHub

1. Put the project on GitHub, in one of two places:
   * **the folder `player/` of the Editor's repository** (the Editor is at its root). Leave this
     package's `.github` out: GitHub reads workflows at a repository's root only, and 5Dx
     Editor 5.1.0 brings the same workflow there as `.github/workflows/player-build.yml`. Its name
     is *5Dx Player build*, its tags are `player-v…` - the tags `v…` belong to the Editor;
   * **a repository of its own**, made of this folder: the workflow is *build*, its tags are `v…`.
2. *Actions → (the workflow) → Run workflow*, or push a tag: `git tag player-v5.1.0 && git push
   origin player-v5.1.0` in the Editor's repository (`git tag v5.1.0 && git push origin v5.1.0` in
   one of its own).
3. The run has three jobs that do not wait for each other:
   * **Static checks and unit tests**: gdlint, `tools/check_references.py`, shellcheck, then Godot
     4.7.2 imports the project and runs `tests/run_tests.gd`.
   * **Windows and Linux**: downloads the FFmpeg add-on (checked by SHA-256), exports both
     programs, checks that the FFmpeg libraries are next to them, **starts the Linux program** and
     checks that it found the add-on, then packs the zip and the tar.gz.
   * **Meta Quest and Pico**: installs the Android SDK packages, downloads the OpenXR vendors
     add-on (checked by SHA-256) and exports both APKs.
4. The results are the run's artifacts. For a tag, a fourth job makes a GitHub release with all of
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

The FFmpeg add-on (EIRTeam.FFmpeg; MIT, its FFmpeg libraries LGPL-3.0-or-later) comes ready-built
for Windows and Linux. In the project folder:

```sh
wget -O ffmpeg-addon.zip "https://github.com/EIRTeam/EIRTeam.FFmpeg/releases/download/autobuild-2026-10-07-13-22/eirteam-ffmpeg-84ea333.zip"
echo "4bfa0e6220e92a0a229ff77701195a89fbb22dc56b8766ae40467a1a31e5fe6f  ffmpeg-addon.zip" | sha256sum -c -
unzip -q ffmpeg-addon.zip -d .            # -> addons/ffmpeg
rm -f addons/ffmpeg/win64/*.a ffmpeg-addon.zip
godot --headless --path . --import
mkdir -p build/5Dx-Player-5.1.0-windows-x86_64 build/5Dx-Player-5.1.0-linux-x86_64    # the folders must exist
godot --headless --path . --export-release "Windows" "build/5Dx-Player-5.1.0-windows-x86_64/5Dx Player.exe"
godot --headless --path . --export-release "Linux" "build/5Dx-Player-5.1.0-linux-x86_64/5dx-player.x86_64"
```

Godot copies the add-on's libraries next to each program (`avcodec-60.dll` …,
`libavcodec.so.60` …): keep them together. Add the start files from `dist/` and
`config/config.example.json` as the workflow does (its *Export* step), or just copy a `config.json`
next to the program.

Try it from the project without exporting (a screen, Theora or - with the add-on - MP4):

```sh
godot --path . -- --mode=flat --fullscreen=false --client-id=VR-20 --server=ws://127.0.0.1:8080/ws/v1/device --key=<key>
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
*XR Mode = OpenXR*, Gradle build, arm64-v8a, the package `org.fivedx.player` (version 5.1.0,
code 6), Internet/network/Wi-Fi/wake-lock permissions and the Meta or Pico vendor switch.

### Signing and export

Godot signs debug exports with its own debug key (made on first use), or with the key in these
variables - the same key as the workflow's, so updates install over each other:

```sh
export GODOT_ANDROID_KEYSTORE_DEBUG_PATH=$PWD/player.keystore
export GODOT_ANDROID_KEYSTORE_DEBUG_USER=player
export GODOT_ANDROID_KEYSTORE_DEBUG_PASSWORD='…'
godot --headless --path . --import
mkdir -p build
godot --headless --path . --install-android-build-template --export-debug "Meta Quest (Android, OpenXR)" build/5Dx-Player-5.1.0-quest.apk
godot --headless --path . --export-debug "Pico 4 (Android, OpenXR)" build/5Dx-Player-5.1.0-pico.apk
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
| `test_app_config.gd` | keys, types, validation, modes, the command line, `extra_scene`, the waiting screen's text, the example file |
| `test_protocol.gd` | envelope, schema checks, HMAC vector of the Python reference, float precision |
| `test_clock_sync.gd` | offset/RTT with noisy and asymmetric samples, drift regression |
| `test_timeline.gd` | scheduled, looping, non-looping, resume; circular drift |
| `test_sync_controller.gd` | deadband, rate correction, hard resync and cooldown, loop boundary |
| `test_formats.gd` | nine layouts; what a headset, a PC with the FFmpeg add-on and a build without it play; the fisheye mapping of mode dome |
| `test_motion_track.gd` | `.motion` files of the Python reference (zlib and raw), corruption, axes |
| `test_downloader.gd` | URLs, HTTP Range, SHA-256 |
| `test_media_cache.gd` | index, fingerprint check, truncated files, manifest clean-up and versions |
| `test_playback_controller.gd` | a whole show with a simulated decoder and clock |
| `test_play_link.gd` | the plug-in's `FiveDxLink`: hello, welcome, a hub that is away or refuses, reconnection |
| `test_fivedx_hub.gd` | the plug-in's `FiveDx` as the player uses it: project settings, the hub's messages as signals, answers and seat buttons, a lost hub |
| `test_prompt_model.gd` | a question: gaze, dwell, trigger, direct answers, the result |
| `test_seat_input.gd` | keys, game controller and headset controller buttons as seat buttons; each press once |

## 6. Updating the pinned versions

The versions are in `.github/workflows/build.yml` (`env`) and in sections 2-4: Godot 4.7.2, the
FFmpeg add-on release `autobuild-2026-10-07-13-22`, the OpenXR vendors 5.2.0. To move to another
release, change the URL and its SHA-256 together, and the Android SDK packages to those of the new
Godot version (its `platform/android/java/app/config.gradle`).

## 7. Verification record for release 5.1.0

5.1.0 is 2.0.0 under new names (CHANGELOG.md). What was done for it:

| Check | Result |
|---|---|
| `gdparse` on every `.gd` file (43), `gdlint scripts tests addons/fivedx` (gdtoolkit 4.5.0) | executed, no problems |
| `python3 tools/check_references.py .` | executed, 0 problems |
| Every `res://` path the project names exists; no earlier name is left in a script, a scene or the project files | executed |
| `shellcheck` on the three shell scripts | executed, clean |
| `addons/fivedx` byte for byte the plug-in of 5Dx Editor 5.1.0; PROTOCOL.md, the protocol's schema and the hub's test messages equal to the Editor's | executed (compared) |
| The test files under the new names: the `.motion` files (read by the Editor's reader, the damaged one refused) and the device's answer to the server's challenge (made by the Editor's function) | executed |
| The workflow file: YAML, and its bash blocks through `shellcheck` | read and parsed; **not run** (it runs on GitHub) |
| The checksums of the FFmpeg add-on and of the OpenXR vendors download | executed (the files downloaded for 2.0.0; their contents were read then and are the same files) |
| Godot 4.7.2: `--xr-mode on` in exported programs, OpenXR switched off on PCs by `xr/openxr/enabled.pc`, libraries copied next to the program, export option names | read in Godot's source for 2.0.0; none of it depends on a name |
| GDScript unit tests (`tests/run_tests.gd`) | **not executed** here: they run in the workflow's first job |
| Exports (APKs, Windows, Linux) | **not executed** here: the workflow does them |
| Playback on a headset, a PC, a PC VR headset, a dome | **not executed**: no Godot run, no hardware |

The new names - the autoload `FiveDx`, the settings `fivedx/…`, the package `org.fivedx.player`,
the user folder `5DxPlayer`, the first bytes of a `.motion` file - have therefore been checked as
text and by the tools above, not by a run in Godot.

Before a show: run the workflow (all jobs green), then the checks of INSTALL.md section 6 on one
headset and one PC.
