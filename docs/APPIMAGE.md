# The single-file AppImage

An AppImage is one executable file that carries the application and everything it needs. The
script in `packaging/appimage/` turns this package into

```
dist/5Dx-Editor-6.0.0-x86_64.AppImage      (about 380 MiB / 395 MB)
```

which is the complete `5dx` command — Editor with scene detection, extraction, Control Server, show
service and effects tools — on an x86_64 Linux computer **without Python, pip, Internet access or
administrator rights**. (On Ubuntu, Mint and Debian the `.deb` package is the simpler way: INSTALL.md §1.) Everything it needs is inside, the two scene models included; it opens no
network connection of its own. Half of it is the scene detection: two models (203 MB
before compression) and the library that runs them.

You need not build it: the workflow *Linux build* (`.github/workflows/linux-build.yml`) makes it, and the
package for Ubuntu, on GitHub for every version, tries both and attaches them to the release.

| Inside the AppImage | Source |
|---|---|
| Python 3.12.7 | python-build-standalone release 20241016 (relocatable CPython) |
| NumPy, SciPy, OpenCV (headless, with FFmpeg), PySide6/Qt 6, pyqtgraph, Pydantic, websockets, PyAV, miniaudio, pyserial | PyPI wheels, versions in `packaging/appimage/requirements.lock` |
| ONNX Runtime 1.28.0 (with FlatBuffers, Protocol Buffers, packaging), kaldi-native-fbank | PyPI wheels, same file. ONNX Runtime is deliberately a version **below 1.29** (§4) |
| Scene models: `scene.onnx` (picture, 176 MB), `concepts.npz`, `sound.onnx` (27 MB), `sound-labels.csv`, with `LICENSES.txt` and a manifest | built during the AppImage build by `packaging/models/build_models.py` from pinned downloads (docs/SCENE_DETECTION.md §5); in `site-packages/fivedx_extractor/models` |
| Qt X11 helper libraries (`libxcb-cursor`, `-icccm`, `-image`, `-keysyms`, `-render-util`, `-util`, `libxkbcommon`, `libxkbcommon-x11`) | Ubuntu 20.04 packages; often missing on minimal installations |
| 5Dx Editor with its fonts and icons, platform examples and example venue patches | this package |

Taken from the computer it runs on: glibc **2.34 or newer** (Ubuntu / Kubuntu 22.04+, Debian 12+,
Linux Mint 21+, Fedora 35+, RHEL/Rocky/AlmaLinux 9+; the Qt 6.12 wheels set this minimum). For the
Editor also OpenGL/EGL, the core X11/xcb libraries or Wayland, fontconfig/freetype and D-Bus —
present on every Linux desktop. The show service and the command-line tools need none of those.

## 1. Using it

```bash
sha256sum -c 5Dx-Editor-6.0.0-x86_64.AppImage.sha256
chmod +x 5Dx-Editor-6.0.0-x86_64.AppImage
./5Dx-Editor-6.0.0-x86_64.AppImage                          # the Editor
./5Dx-Editor-6.0.0-x86_64.AppImage ride360.mp4              # ... opening a video, project or .motion
./5Dx-Editor-6.0.0-x86_64.AppImage extract generate ride360.mp4 --projection 360 \
    --profile my-hexapod.toml --effects suggest --bass -o ride360.motion
./5Dx-Editor-6.0.0-x86_64.AppImage fx example-patch -o venue.toml
./5Dx-Editor-6.0.0-x86_64.AppImage fx check ride360.motion --patch venue.toml
./5Dx-Editor-6.0.0-x86_64.AppImage controller check-config -c controller.toml
./5Dx-Editor-6.0.0-x86_64.AppImage live run --source demo --window    # live mode, a made-up drive (docs/LIVE.md)
./5Dx-Editor-6.0.0-x86_64.AppImage live run -c live.toml              # ... from a game, a picture or sound
./5Dx-Editor-6.0.0-x86_64.AppImage stream serve /srv/programmes       # videos for any device on the network (docs/STREAMING.md)
./5Dx-Editor-6.0.0-x86_64.AppImage play run -c play.toml              # an interactive show (docs/PLAY.md)
./5Dx-Editor-6.0.0-x86_64.AppImage --version
```

Short command names through symbolic links:

```bash
mkdir -p ~/Applications ~/.local/bin
mv 5Dx-Editor-6.0.0-x86_64.AppImage ~/Applications/
for name in 5dx 5dx-extract 5dx-motion; do
  ln -sf ~/Applications/5Dx-Editor-6.0.0-x86_64.AppImage ~/.local/bin/$name
done
5dx fx info ride360.motion
5dx-motion check-platform my-hexapod.toml        # = 5dx controller check-platform my-hexapod.toml
```

Start-menu entry (FOSS tools such as AppImageLauncher or Gear Lever do this for you):

```bash
cd /tmp && ~/Applications/5Dx-Editor-6.0.0-x86_64.AppImage --appimage-extract '5dx-editor.*'
install -D -m 644 squashfs-root/5dx-editor.png ~/.local/share/icons/hicolor/256x256/apps/5dx-editor.png
sed "s|^Exec=.*|Exec=$HOME/Applications/5Dx-Editor-6.0.0-x86_64.AppImage %f|" \
    squashfs-root/5dx-editor.desktop | tee ~/.local/share/applications/5dx-editor.desktop
rm -rf squashfs-root
```

**FUSE.** An AppImage mounts itself with FUSE. The runtime used here is statically linked, so it
does not need `libfuse2`; it needs `/dev/fuse` and the `fusermount3` (or `fusermount`) program,
package `fuse3` (or `fuse`). Without FUSE (some servers, containers, locked-down systems):

```bash
./5Dx-Editor-6.0.0-x86_64.AppImage --appimage-extract-and-run --version   # unpacks to /tmp each start
./5Dx-Editor-6.0.0-x86_64.AppImage --appimage-extract                     # once, then:
./squashfs-root/AppRun --version
```

## 2. The show service from the AppImage

For a service, extract the image once — no FUSE mount to keep alive, faster start:

```bash
sudo install -d /opt/5dx-editor && cd /opt/5dx-editor
sudo /path/to/5Dx-Editor-6.0.0-x86_64.AppImage --appimage-extract >/dev/null     # -> squashfs-root/
sudo /opt/5dx-editor/squashfs-root/AppRun --version
```

Then follow INSTALL.md §4 for the user, directories, configuration and keys (use
`/opt/5dx-editor/squashfs-root/AppRun` wherever it says `/opt/fivedx-motion/venv/bin/5dx`),
and in `/etc/systemd/system/fivedx-motion.service` use the `ExecStart` line that is prepared as a
comment in `deploy/systemd/fivedx-motion.service`:

```ini
ExecStart=/opt/5dx-editor/squashfs-root/AppRun controller run -c /etc/fivedx-motion/controller.toml
```

Updating: extract the new AppImage next to the old directory, switch the directory name (or a
symbolic link) and restart the service.

## 3. Building it

Any x86_64 Linux; the build does not use the system Python.

```bash
sudo apt install curl binutils file squashfs-tools        # Debian / Ubuntu / Mint
sudo dnf install curl binutils file squashfs-tools        # Fedora / RHEL / Rocky

cd 5Dx-Editor
packaging/appimage/build-appimage.sh
ls -lh dist/
```

Internet is needed once, for about 1.2 GB of downloads (cached in `packaging/appimage/cache/`:
450 MB of Python, wheels and helper packages, 720 MB of model files). The script:

1. downloads (or takes from the cache) python-build-standalone, the AppImage runtime and the Qt
   helper packages, and **checks each against a pinned SHA-256**;
2. unpacks Python into `AppDir/usr/python`, builds this package's wheel, downloads the dependency
   wheels (binary wheels only, versions from `requirements.lock`) and installs everything **with
   `--no-index`** into that Python, then runs `pip check`;
3. refuses to go on if the installed ONNX Runtime contains a telemetry client (§4);
4. builds the two scene models with the bundled Python: downloads their published files (or
   takes them from the cache), checks each against a pinned SHA-256, converts the picture model,
   verifies it against a reference implementation, and puts the result into
   `site-packages/fivedx_extractor/models`. The `onnx` package this needs is installed into the
   build directory only, not into the image;
5. removes what is not needed at run time (test suite, Tk, IDLE, pip, headers; the parts of Qt that the
   Editor never loads - `packaging/trim.sh`, which also checks that nothing it needs is missing) and
   byte-compiles everything (the image is read-only);
6. adds the Qt helper libraries, `AppRun`, the desktop entry, the icon and the licence notes;
7. checks with `ldd` that every bundled library outside Qt resolves inside the AppDir and reports
   the newest glibc symbol any bundled binary needs;
8. packs the AppDir into a SquashFS image (zstd) behind the AppImage runtime, writes the
   `.sha256` file, then unpacks the result and tests it **in a network-less namespace**
   (`unshare -rn`): version, the controller and extraction commands, both example patches through
   `fx check-patch`, a live show and an interactive session with simulated platforms, the Control Server
   with a motion controller, a picture through the picture model and the sound model loaded, and the
   Editor's window off-screen, page after page, with the bundled fonts (`packaging/smoke-test.sh`,
   the same test as for the Ubuntu package).

Options (environment variables): `OFFLINE=1` (no network, cache only), `CACHE=…`, `WORK=…`,
`OUT_DIR=…` (default `dist/`), `SKIP_TEST=1`, `WITHOUT_PYAV=1` and `WITHOUT_MODELS=1` (§5),
`MODELS_DIR=…` (take ready-made model files from this folder instead of building them),
`MODELS_CACHE=…` (where the model downloads are kept; default `cache/models`),
`PACKER=appimagetool` (pack with appimagetool 1.9.0 instead of `mksquashfs`).

Rebuild without Internet: `OFFLINE=1 packaging/appimage/build-appimage.sh`. For an air-gapped
build machine copy `packaging/appimage/cache/` along with the package.

Downloading the inputs by hand (the script does this itself; names must match):

```bash
mkdir -p packaging/appimage/cache && cd packaging/appimage/cache
curl -fL -o 'cpython-3.12.7+20241016-x86_64-unknown-linux-gnu-install_only.tar.gz' \
  'https://github.com/astral-sh/python-build-standalone/releases/download/20241016/cpython-3.12.7%2B20241016-x86_64-unknown-linux-gnu-install_only.tar.gz'
curl -fL -o runtime-x86_64 https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64
U=http://archive.ubuntu.com/ubuntu/pool
for p in universe/x/xcb-util-cursor/libxcb-cursor0_0.1.1-4ubuntu1_amd64.deb \
         main/x/xcb-util-wm/libxcb-icccm4_0.4.1-1.1_amd64.deb \
         main/x/xcb-util-image/libxcb-image0_0.4.0-1build1_amd64.deb \
         main/x/xcb-util-keysyms/libxcb-keysyms1_0.4.0-1build1_amd64.deb \
         main/x/xcb-util-renderutil/libxcb-render-util0_0.3.9-1build1_amd64.deb \
         main/x/xcb-util/libxcb-util1_0.4.0-0ubuntu3_amd64.deb \
         main/libx/libxkbcommon/libxkbcommon0_0.10.0-1_amd64.deb \
         main/libx/libxkbcommon/libxkbcommon-x11-0_0.10.0-1_amd64.deb; do
  wget -nc "$U/$p"
done
cd -
```

The expected SHA-256 values are in `build-appimage.sh` (`INPUTS`, `RUNTIME_PIN`, `X11_DEBS`); a file that does
not match is renamed to `*.rejected` and the build stops. The AppImage runtime is published as
"continuous", which upstream replaces now and then: when the pinned file is gone, the script takes the last
release with a date instead (`RUNTIME_RELEASE`, pinned as well). To use a newer one, check it and build with
`RUNTIME_SHA256=<its sha256>`.

The model downloads for an air-gapped build machine: on a connected computer run

```bash
python packaging/models/build_models.py --cache packaging/appimage/cache/models --out /tmp/scene-models
```

(needs Python with NumPy and `pip install onnx`). It fills the cache with the five input files —
their URLs and SHA-256 values are at the top of the script — and `/tmp/scene-models` then holds
ready-made models that `MODELS_DIR=/tmp/scene-models` can use as well.

## 4. Proving that it works offline

```bash
unshare -rn ./5Dx-Editor-6.0.0-x86_64.AppImage --appimage-extract-and-run fx example-patch | head -3
```

runs it in a network namespace without any interface. If unprivileged user namespaces are
disabled (Ubuntu 24.04 restricts them through AppArmor), use `firejail --net=none …`, or pull the
network cable. The same works for a whole analysis with scene detection:

```bash
unshare -rn ./5Dx-Editor-6.0.0-x86_64.AppImage --appimage-extract-and-run \
    extract generate ride.mp4 --effects suggest --bass -o ride.motion
```

**Nothing reports home.** The program itself opens network connections only where you configure
them (Control Server, ESP32 boards, DMX). One bundled library needs a remark: **ONNX Runtime**,
which runs the scene models. From version 1.29 its Linux builds contain a client that sends usage
events to Microsoft and is on by default (the package's own `Privacy.md`). The image therefore
contains version 1.28.0, whose library has no such client — the build stops if it finds one —
and `AppRun` sets `ORT_DISABLE_TELEMETRY=1` in addition, the documented off-switch of the newer
versions. To see for yourself that an analysis makes no network system call at all:

```bash
./5Dx-Editor-6.0.0-x86_64.AppImage --appimage-extract >/dev/null
strace -f -e trace=network -o net.txt squashfs-root/AppRun extract generate ride.mp4 --effects suggest -o ride.motion
grep -c 'AF_INET' net.txt        # prints 0
```

## 5. Licences

The AppImage redistributes the components listed in [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md);
each package's licence is in its `*.dist-info` folder inside
`usr/python/lib/python3.12/site-packages`, Python's in `usr/python/lib/python3.12/LICENSE.txt`,
the Debian copyright files in `usr/share/doc/`, and `usr/share/doc/5Dx-Editor/` lists all
installed packages.

Three points matter if you pass the file on to others:

* **Qt** (LGPLv3) is linked dynamically; its libraries are separate files a user can replace.
* **PyAV** bundles FFmpeg libraries that include GPL-licensed encoders (x264, x265). The GNU GPL
  therefore applies to that part of the image when it is distributed. `WITHOUT_PYAV=1
  packaging/appimage/build-appimage.sh` builds an image without it (about 30 MiB smaller): the
  Editor then reads sound tracks through an `ffmpeg` program installed on the computer
  (`sudo apt install ffmpeg`; stereo mix-down only, no separate LFE channel). Without that program
  there is no bass track and no sound-based suggestion — `--bass` says so and stops — and
  everything else is unchanged. The show service never uses PyAV.
* **The scene models** are redistributed under the licences their publishers state (MIT for the
  picture model's repository, Apache-2.0 for the sound model); `LICENSES.txt` next to them holds
  the texts and where each file comes from (THIRD_PARTY_LICENSES.md, *The scene models*).
  `WITHOUT_MODELS=1` builds an image without them: no scene detection, everything else unchanged.
  With both options the image is about half as large.

## 6. What was tested

**6.0.0.** The build script was run from beginning to end, online, with ready-made scene models - and with
Ubuntu's own Python 3.12 in the place of python-build-standalone, because the environment this was written in does
not run programs downloaded from the Internet. The result, about 375 MiB, was unpacked and passed the whole smoke test of
§3 without a network. Not tried here are therefore the two parts that come from elsewhere: python-build-standalone
together with this version, and the AppImage runtime. The workflow on GitHub builds with the real Python and runs
the same smoke test before the file is attached to a release.

**5.1.0** is the last image that was built here with the real Python: on Ubuntu 24.04 (container, x86_64) with the
default `mksquashfs` packer and **without network access** (`OFFLINE=1` inside `unshare -rn`, every input from the
cache): 463 MiB (all of Qt was in it), newest glibc symbol 2.34. Its **contents** were tested after unpacking with
`unsquashfs`:

* the build's own smoke test without network (above), including a picture through the picture
  model and an interactive session of two simulated seats with simulated players;
* the models are inside with their licence file and manifest; the bundled ONNX Runtime is 1.28.0
  and its library contains no telemetry client; `onnx`, the build tool, is not inside;
* an analysis with scene detection under `strace`: not one network system call;
* the 85-second test film of docs/SCENE_DETECTION.md §3 in a network-less namespace: rain, heat,
  fog, snow and bubbles cues where they belong, and the same cues as from a source installation;
* the eight end-to-end tests with the image's Python and `AppRun` as the `5dx` command —
  `integration/run_effects_integration.py` (extraction with suggestions and bass track, the Control
  Server, the show service with two simulated platforms and a venue patch, real sACN on the
  loopback interface, every DMX frame compared), `integration/run_esp32_integration.py` (three
  platforms, effects and bass through boards that are the firmware's own code),
  `integration/run_live_integration.py` (a live show from a simulated game over UDP, two
  simulated boards, real sACN; the recorded session made into a programme for a video of it, which
  the Control Server accepts), `integration/run_stream_integration.py` (the stream server with
  fifty simulated viewers and four browsers on one clock, and a second one following the Control
  Server's show; this script runs with the computer's own Python),
  `integration/run_play_integration.py` (the interactive mode: a game session with seat boards
  that are the firmware's own code, and questions inside a film with the Control Server and the
  show service), `integration/run_actuator_integration.py` (electric, hydraulic and pneumatic
  platforms on their links), `integration/run_theatre_integration.py` (the theatre of one
  computer: `5dx theatre`, a servo platform, two simulated headsets) and
  `integration/run_arduino_integration.py` (the Arduino firmware as a program behind a
  pseudo-terminal) — all checks passed;
* the interactive hub's pages in a browser (headless Chromium) with `AppRun` as the command: two
  phones, the operator page and the scoreboard through a session, the hub restarted in between;
* `5dx-motion` / `5dx-extract` symbolic-link dispatch; the show service, live mode with
  telemetry, the stream server, the fixture library, the venue check and the interactive mode load
  neither Qt, OpenCV, SciPy, PyAV nor ONNX Runtime;
* the fixture library and the venue check (docs/VENUE.md): a device of the library added to a
  patch, a simulated board found and asked - READY, its DMX line seen to go dark by itself - and
  NOT READY once the board is switched off;
* the Editor on X11 (Xvfb, Qt `xcb` platform) with the bundled helper libraries: window, fonts,
  a video opened and analysed in one step with the bundled models, effects drafted, the check,
  a cue played to a (captured) live output, export; the venue with two devices of the
  fixture library simulated at the playhead, the patch saved and the venue check run; the
  example show's blocks drawn, a block added and wired, and saved;
* live mode on X11 (Xvfb): the live window grabbing a part of the screen in which another window
  pans a picture — frames grabbed, the turning rate found with the right sign, the picture shown
  delayed, a simulated platform following — and `5dx live calibrate` finding its test pattern
  in the grabbed screen. A real desktop, a Wayland session and a capture card were not tested.

The small variant (`WITHOUT_PYAV=1 WITHOUT_MODELS=1`) **was not built for this
version**. It was built last for version 3.3.0 and then checked for: its smoke test, no PyAV and no models inside, a bass track and the motion-based
suggestions through the computer's `ffmpeg` program together with a note that the scene models
are missing, the fixture library, and the error message of `--bass` when there is no `ffmpeg`
program either. Each of
the two options alone, `MODELS_DIR`, and the show-PC-only variant of §7 were not built.

**Not executed in the test environment:** the AppImage runtime itself (the FUSE mount on
double-click, `--appimage-extract-and-run`) and the `PACKER=appimagetool` variant — the
environment's policy did not allow running those downloaded binaries. The runtime is the standard
upstream type-2 runtime and the packing is the documented AppImage layout (runtime followed by the
SquashFS image), the same as for the earlier AppImages. Check once on your machine:

```bash
./5Dx-Editor-6.0.0-x86_64.AppImage --version                            # FUSE mount
./5Dx-Editor-6.0.0-x86_64.AppImage --appimage-extract-and-run --version # without FUSE
```

Both must print `6.0.0`.

## 7. Changing what goes into the AppImage

| Change | How |
|---|---|
| Python package versions | edit `packaging/appimage/requirements.lock`, build (online), re-test |
| Python version | `PY_VERSION`, `PBS_RELEASE` and the SHA-256 in `build-appimage.sh` |
| Older distributions (glibc < 2.34) | Qt is the reason for 2.34: lock `pyside6-essentials`/`shiboken6` to an older release whose Linux wheel is tagged `manylinux_2_28`, build, check the glibc line in the output |
| No scene detection (203 MB less before compression) | `WITHOUT_MODELS=1` |
| Another ONNX Runtime | edit `requirements.lock`, but stay below 1.29 unless you have checked the newer version's telemetry (§4): the build refuses a library that contains the client |
| Other scene descriptions | edit `packaging/models/concepts.json` and build (docs/SCENE_DETECTION.md §5) |
| A small image for show PCs only | set `EXTRAS="[show]"` and `BUNDLE_X11_HELPERS=0` in `appimage.conf` and build with `WITHOUT_MODELS=1`: no Qt, OpenCV, SciPy, PyAV, ONNX Runtime. The Editor and extraction then answer with a clear message; skip the build's smoke test, which starts the Editor (`SKIP_TEST=1`). This variant was not built for the release; the Motion Controller 1.0 image of that kind was 68 MiB |
| ARM64 (aarch64) | not covered: needs the aarch64 Python build, `runtime-aarch64` and arm64 helper packages; install with pip on ARM show PCs |

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| `missing build tool: mksquashfs` | install `squashfs-tools` |
| `checksum mismatch for runtime-x86_64` | only with `RUNTIME_SHA256`: the file at upstream is not the one you named (without it the script falls back to a dated release by itself) |
| `… is not in … (OFFLINE=1)` | the cache is incomplete; build once with network access, or copy the cache |
| `No matching distribution` during the build | a version in `requirements.lock` has no wheel for Python 3.12/x86_64; choose one that has |
| an error about FUSE or `fusermount` when starting | install `fuse3` (or `fuse`), or use `--appimage-extract-and-run` / `--appimage-extract` |
| `GLIBC_2.34 not found` | the distribution is older than the minimum; see §7 or install with pip |
| Editor: `could not load the Qt platform plugin "xcb"` | start with `QT_DEBUG_PLUGINS=1` to see the missing library; on Wayland try `QT_QPA_PLATFORM=wayland` |
| no sound device found by the show service | the AppImage uses ALSA / PulseAudio / PipeWire of the host through miniaudio; the service user needs group `audio` and no other program may hold the device exclusively |
