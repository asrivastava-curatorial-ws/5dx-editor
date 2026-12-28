# Troubleshooting

First steps:

```bash
5dx --version
5dx fx info programme.motion                                   # what is in the file
5dx fx check programme.motion --patch patch.toml               # what the venue does with it
5dx fx nodes --patch patch.toml --platforms PLATFORM-01,…      # effects through ESP32 boards: who answers
5dx controller check-config -c /etc/fivedx-motion/controller.toml
sudo systemctl status fivedx-motion
sudo journalctl -u fivedx-motion -n 200 --no-pager
```

On the Control Server dashboard, click a platform tile: state, fault reason, errors, link
counters, limiter activity, clock offset — and, with effects configured, the `effects` block
(EFFECTS_GUIDE.md §9).

## Installation and start

| Problem | Fix |
|---|---|
| `error: the Editor window needs the workstation packages` / `motion extraction needs …` | this installation has only the show service. `pip install ".[studio]"` in the package's folder (or use the AppImage) |
| "Could not load the Qt platform plugin xcb" (Linux, installed with pip) | install the XCB libraries listed in INSTALL.md §3, or use one of the packages |
| Editor on a remote/headless machine | use the command line (`5dx extract generate …`, `5dx fx …`), or X11 forwarding |
| Windows: `5dx` not found | activate the virtual environment (`…\Scripts\Activate.ps1`); allow scripts with `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| AppImage: an error about FUSE or `fusermount` | install `fuse3` (or `fuse`), or run with `--appimage-extract-and-run`, or extract once with `--appimage-extract` (APPIMAGE.md) |
| AppImage: `GLIBC_2.34 not found` | the distribution is older than the minimum (Ubuntu 22.04, Debian 12, RHEL 9); install with pip instead |
| `5dx` starts an earlier version | a link to an AppImage or to a Python environment is found first: `type -a 5dx` lists them; remove the old one ([MIGRATION.md](MIGRATION.md#installing-it)) |
| The window's letters look unlike the pictures in these documents | the fonts are missing from the installation (`fivedx_studio/gui/fonts`: Inter and JetBrains Mono); reinstall. The Editor then uses the system's own |

## Opening video, analysis, motion

| Message / symptom | Cause / fix |
|---|---|
| `cannot open … (unsupported container or codec)` | the decoder cannot read the file (e.g. ProRes RAW, some 10-bit HEVC). Make the delivery file first and **generate from the file you will upload**, e.g. `ffmpeg -i master.mov -c:v libx264 -crf 18 -pix_fmt yuv420p show.mp4` |
| `invalid frame rate` | variable/unknown frame rate; remux with ffmpeg (`-r 30`) |
| Wrong projection/stereo guessed | the guess uses only the aspect ratio; set it on the *Video* page or with `--projection/--stereo` |
| Almost no motion | static or handheld content is attenuated by design; dark or texture-less scenes give low confidence. Raise gains, or add motion by hand (USER_GUIDE.md, *Motion*) |
| Motion in the wrong direction | wrong projection/stereo/HFOV, or a mirrored video |
| Motion too strong / constantly limited | lower *Strength ▸ Everything* or *Character ▸ Strongest push* on the *Motion* page; check that the platform profile is the right one |
| Status line: "the safety margins were not fully reached everywhere" | the constraint stage stopped after its last pass with some values still above the *margin* (85 % of a limit by default), not above the limit. The *Check* page shows the actual use of every limit; PASSED is what counts. Lower the gain if you want more headroom |
| A manual gesture comes out smaller than drawn | the platform cannot follow it that fast: the constraint stage reduced it. Make it longer (drag its points apart) or smaller |
| Manual motion or a changed gain does not change the preview | the traces on the axis lanes are dashed until the motion is processed again — automatic after about half a second for programmes up to ten minutes, otherwise `Ctrl+R` (*Motion ▸ Update the motion now*) |
| The six axis lanes take all the room | click the heading **MOTION** (or press `M`) to fold them away; `E` folds the effect lanes |
| Motion across scene cuts | very soft transitions may not be detected as cuts; lower `cut_threshold` in a settings JSON, or set *Intensity* to 0 across the transition |
| Analysis is slow | reduce *Analysis width* (e.g. 480); long 8K files mainly cost decoding time |

## Sound track, bass track, suggestions

| Message / symptom | Cause / fix |
|---|---|
| "… has no sound track" | the video has no audio stream. Use *Bass from another file…* (click the lane **Sound · bass**) or `--fx` with a prepared effects file |
| "no audio decoder: install the 'av' Python package … or the ffmpeg program" | neither PyAV nor an `ffmpeg` program is available. `pip install av`, or `sudo apt install ffmpeg`, or use the AppImage (an AppImage built with `WITHOUT_PYAV=1` needs the `ffmpeg` program). With `--bass` this is an error before the analysis starts; with `--effects suggest` alone it is a note, and the suggestions are made from the picture |
| "the sound track has no low-frequency content worth a bass track" | below −50 dBFS after the low-pass: nothing to play on a subwoofer. That is a property of the sound mix |
| Bass of a 5.1 file is weak | with the `ffmpeg` program as decoder only the stereo mix-down is read; the LFE channel needs PyAV (in the AppImage and in `pip install ".[studio]"`) |
| *Suggest* finds no wind | no sustained forward motion of the camera was measured (pans, static shots). Draw the curve by hand |
| *Suggest* finds no strobe | no brief, strong brightening of the whole picture; a cut to a bright scene is deliberately not a flash |
| Exported file is large | the bass track: about 5 kB per second. Untick it for programmes that do not need it |
| "effects section too large for a .motion header" | more than 16 MiB, in practice a bass track of several hours: shorten or remove it |

## Scenes and drafted effects

| Message / symptom | Cause / fix |
|---|---|
| Effects page: "Scenes cannot be looked for here: the scene models are not installed …" | an installation from source without the model files. Build them once (INSTALL.md §3, *Scene models*), or use one of the packages, which contain them |
| "… the onnxruntime package is not installed" / "kaldi_native_fbank" | `pip install "onnxruntime<1.29" kaldi-native-fbank` (both are in `".[studio]"`) |
| "the model files in … are of another version" | models built for another release: build them again with this release's `packaging/models/build_models.py` |
| "scene detection is not available: …" / "scene detection failed: …" | a model file is damaged or could not be loaded; the analysis itself is complete. Rebuild the models; with the AppImage, check its checksum |
| "the sound was not analysed: …" | the picture was scored, the sound model failed (the message says why); rain and fire then count only when clearly seen |
| Rain / fog / fire in the video, but no cue was drafted | *Effects* page ▸ *Found in the video* shows what was seen, in seconds. Not seen: the scene is dark, short (under 2–3 s), behind the viewer in 360° video, or simply not recognised — add the cue by hand. Seen but no cue: the lane already had something on it (a second analysis fills only empty lanes; *Suggest effects again* replaces after asking) |
| A cue was drafted where nothing of the kind happens | a false alarm of the picture model (a fountain as rain, a sunset as fire …). Delete the cue. If it happens systematically with your material, switch *Look for effect scenes* off |
| Heat on every candle or fireplace | fire is fire to the model. Delete what is not wanted; the venue's limit keeps each activation short in any case |
| "Heard: sea, splash …" in a video without water | wind and ride noise sound like it to the sound model. Sound alone never drafts an effect |
| The same video gives slightly different cues on another computer | scores can differ in the last digits between processors; a passage right at the threshold may shift by a second |
| The analysis takes long | scene detection adds about 0.1 s per second of video on a small machine, plus the sound. Switch it off for motion-only work (`--no-scenes`, or the switch on the *Video* page) |
| Does the analysis send my video anywhere? | no. Both models run on this computer's processor; the program opens no network connection for it (APPIMAGE.md §4) |

## Effects through ESP32 boards

| Message / symptom | Cause / fix |
|---|---|
| `5dx fx nodes`: "no answer" | the board is off or at another address; the firmware on it has no effects part (a platform-only build does not open port 47002); a firewall on the PC drops UDP 47002; `port` in `[output.esp32]` differs from `FIVEDX_FX_UDP_PORT` |
| A board answers, but "nothing" / no DMX line listed | the firmware was built without `FIVEDX_HAS_DMX` / `FIVEDX_HAS_AUDIO` (ESP32_EFFECTS_LINK.md §3) |
| Platform status shows a board with `present: false`, yet no error | intended: missing hardware is left out silently. The devices on that board do not play; everything else does |
| The Editor's *Live* on the timeline or `5dx fx fire` reach no board, the show service does | they know no motion links: list every board in `[output.esp32.platforms]` |
| `theatre fixtures have no ESP32` (check-patch) | set `theatre = "<address>"` or `theatre_platform = "<platform id>"` in `[output.esp32]` |
| `with the esp32 output a theatre fixture is on universe 1 …` | theatre fixtures use `universe = 1` (the board's first DMX line) or `2` (its second) |
| Two fixtures "already used" on a board's line | the theatre's devices share a line with a platform's: their addresses overlap |
| Devices on a board flicker or go dark for a moment | DMX packets are lost (Wi-Fi, an overloaded switch): the board's `dmx_timeouts` counter rises when a whole second passes without data. Use a cable |
| Shaker sound crackles or drops out | `audio_underruns` / `audio_gaps` in `5dx fx nodes` or the platform status: network jitter larger than the board's buffer. Use a cable, or raise `FIVEDX_AUDIO_BUFFER_MS` (200 for Wi-Fi) |
| Shaker early or late against the motion | *Venue ▸ Shakers ▸ Set up…*, the boards' **Play earlier by** (`latency_offset_s` in `[output.esp32.audio]`; positive: earlier) |
| DMX devices do not react although the board reports frames | A / B swapped at the RS-485 driver, driver not enabled (DE), no termination, wrong start address or DMX mode at the device. Check the line with a DMX tester |
| "EMERGENCY STOP ACTIVE: outputs dark" on a board without an emergency-stop wire | `FIVEDX_ESTOP_PIN` points to a pin that floats low. Effects-only builds default to −1 (no input); wire the input or set −1 |
| Build fails: "pin used twice" (static assertion) | two functions were given the same GPIO in `config.h` / `platformio.ini`. On a WT32-ETH01 that moves a platform only one output pin (GPIO17) is free: DMX fits, audio needs a second board |
| Build of `src/main.cpp` fails in the UART or I2S calls | the firmware was checked against the declarations of ESP-IDF 4.4 and 5.1 but never compiled for a board here: please report the compiler message |

## Effects at the venue

| Message / symptom | Cause / fix |
|---|---|
| In the theatre the platform moves, but no device does | the card *Effects* on the page *Theatre* says why: no patch is chosen; *Switched off* (**Effects off**, `5dx theatre effects --on`); *This film has no effects* (export it with them); *They wait for the platform* (it has a fault: fog and flashes stay off with it) |
| A device flickers since the theatre runs it | a second sender: *Live* on the timeline, a live show or another computer. A device has one sender |
| The page says the patch was changed, but the running show keeps the earlier one | intended: a show is not interrupted. Start the theatre again after it, or save the patch again when nothing plays |
| Nothing happens, status `effects.error: disabled in the configuration` | `[effects] enabled = false` |
| `effects: ERROR in patch …` (check-config) / `effects.error` with a patch message | the patch has an error; the message names the fixture and key. The service runs motion only until it is fixed and restarted |
| `fixture X: universe 1 channel 10 already used by Y` | two fixtures overlap; with platform fixtures check `address_step` against the fixture's channel count |
| `fixture X: platform scope needs address_step, universe_step or addresses` | several platforms would share one address |
| `USB DMX output carries one universe; fixtures also use universes [...]` | a USB interface is one universe: move the fixtures or use a network node |
| `effects.programme_has_effects: false` | the programme on the server is a motion-only file. Export it from the Editor with its effects and upload it again |
| `effects.programme_error: …` | the effects section of the file is damaged; it is ignored and the motion plays. Export again; `5dx fx info file.motion` shows the same message |
| `effects.playing: false` while the platform runs | the platform is not in the playing state yet (engaging, paused), or the programme has no effects |
| A device does not react | `5dx fx fire <fixture> --patch …` and `5dx fx monitor` on a laptop in the same network: is the channel sent? Then universe/address at the node, the node's protocol (sACN / Art-Net), its universe numbering (Art-Net: `universe_base`), cabling, the device's DMX mode |
| Monitor shows nothing | wrong interface (`interface_ip` in the patch, `--bind` for the monitor), firewall (UDP 5568 sACN, 6454 Art-Net), multicast blocked by the switch (use `unicast = ["node address"]`) |
| A cue is cut short or missing | a limit of the venue: `effects.limited` in the status, `LIMITED` lines of `5dx fx check`, red marks in the Editor. Shorten the cue, or change the limit in the patch if the device allows it |
| Rain / heat / bubbles / snow stop after a few seconds | their default limits (EFFECTS_GUIDE.md §5): rain 5 s on and 5 s off, heat 6 s on and 10 s off, bubbles and snow 10 s on and 5 s off. Set the limits your devices and your room allow in `[fixtures.limits]` |
| A `bubbles` or `snow` fixture behaves differently after updating from 2.0 | these names have default limits now, for every limit value the patch does not set (MIGRATION.md) |
| Second water / fog cue never comes | it starts inside the pause (`min_off_s`) after the first one |
| Fog arrives late / fan is behind the picture | set the fixture's `lead_s` from a measurement |
| Strobe flashes slower than programmed | the venue's `max_rate_hz` (3 by default) — intended |
| The second of two lightning cues comes late or not at all | it starts sooner after the first flash than `max_rate_hz` allows (and, by default, inside the 1 s pause after an activation): move the cues apart, or make them one cue with a flash rate |
| `software flashes of up to … per second are uneven at … DMX frames per second` (check-patch) | a software flash is made of whole DMX frames. Use `flash = "fixture"` with the device's own rate channel, or a lower `max_rate_hz` |
| Effects of one platform missing | platform fixtures follow *their* platform: it is paused, faulted or not started. Theatre fixtures follow the reference platform |
| Flicker with two show-service processes | two processes send the same universe: give each universe to one process only (EFFECTS_GUIDE.md §4) |
| `output_errors` rising | sACN/Art-Net: no route to the node or the interface is down (it recovers by itself). USB: `USB DMX interface … is not open` — unplugged or no permission (group `dialout`); it is retried every 5 s |
| No bass | *Venue ▸ Shakers ▸ Set up…*: is it on, and does **Try it** sound? `effects.audio.error`: device name not found (`5dx fx devices`), no permission (group `audio`), `miniaudio` not installed (`pip install ".[show]"`); or the programme has no bass track (`5dx fx info`) |
| Bass late or early | *Venue ▸ Shakers ▸ Set up…*, **Play earlier by** (`latency_offset_s` in `[audio]`; positive: earlier) |
| Bass distorted | lower the levels there (`bass_gain_db`, `vibration_gain_db`); the output is soft-limited, so distortion usually comes after the PC (amplifier input, shaker excursion) |
| Devices stay on after the PC was switched off or unplugged | the device holds its last DMX value: set it to switch off on signal loss. This is a device setting, not something software can fix |

## Venue page, fixture library, venue check

| Symptom | Cause / fix |
|---|---|
| The tiles and the DMX grid stay empty: "The patch has errors: nothing to show" | the red lines under the device table say what; the simulation starts as soon as the patch is complete |
| A tile shows "held: maximum on-time" while the playhead rests on a cue | intended: the levels under a paused playhead are held, and a device held on for longer than its limit allows is cut off, as in the room |
| *Find boards* finds none | boards in another network segment (or behind a switch that drops broadcasts) are not reached: type the address. `5dx fx nodes ADDRESS` asks one board directly |
| Saved from the window, and the comments of my patch file are gone | the window writes the whole file; add devices with `5dx fx fixtures entry … --patch FILE` (it appends) to keep a hand-written file as it is |
| `fixtures entry`: "cannot be patched as a strobe" | the library does not say how fast the device flashes, or it cannot flash as slowly as the limit, and it has no dimmer we could switch instead: measure its rates and write its channels by hand (EFFECTS_GUIDE.md §4) |
| A device from the library does nothing, or the wrong thing | the device itself is in another DMX mode than the one chosen (its menu or DIP switches); or the library's file is wrong for this firmware of the device - correct the channel in the device's *Channels* |
| A hazer fogs but nothing moves the fog | its own fan channel was left at 0 (the note said so): give that channel a value, *static*, while the effect is on |
| `5dx fx ready`: "something is sending to it now - the test was left out" | intended while the show service or the Editor's *Live* runs; stop it to have the signal-loss test done |
| … "no Art-Net node answered the poll" | a node need not answer one, and another program on this PC may hold port 6454; look at the node's own display |
| … "0 of 20 headset(s) the server expects are connected" | the Control Server's configuration expects more devices than the venue has (`[devices] expected_vr_players`), or the headsets are off |
| … "is not known to the server" | `--platforms` names a platform whose controller never connected to the server, or has another id there |

## Editor: live output

| Symptom | Cause / fix |
|---|---|
| *Live* (above the timeline) asks for confirmation | it is about to send to real devices over the network, USB or ESP32 boards |
| Live, but nothing comes out | effects are sent only while **playing** (or with *Hold the levels while paused*) |
| *Fire* in the table of devices is grey and does nothing | not live |
| A strobe flashes only once while the playhead is held on its cue | intended for strobes flashed by this software (`flash = "software"`): one flash per place. Play the passage to see the rate |
| "sound: …" shows an error on the *Effects* page | no sound device, or the patch's `[audio] device` name does not match this computer |
| Timeline shows red marks | a limit would hold those cues off: the loaded venue patch's, or — without a patch — the default limit of that effect type (the *Check* page lists them) |
| The ESP32 table says "no answer: left out" | that board did not reply to the Editor (see the section on ESP32 boards above); the rest plays |

## Live show from a game or a picture (`5dx live`)

```bash
5dx live check -c live.toml          # what the configuration says, and whether it can run
5dx live monitor -c live.toml        # what arrives from the game, in plain words; nothing moves
5dx live sim --format forza --to SHOW-PC     # on another PC: plays the game's part, to prove the network path
```

| Symptom | Cause / fix |
|---|---|
| `waiting for the source`, 0 samples a second | nothing arrives: wrong address or port in the game, a firewall on the show PC, the game not in a session yet |
| Samples arrive, the platform stays still | held (Space releases), or a platform shows a fault (its reason is printed; clear the cause, press E) |
| Faults or jerks as soon as the live show starts | the show service is still running: two programs command the same boards. `sudo systemctl stop fivedx-motion` first |
| The platform moves the wrong way on one axis | the game's value is the other way round: `[axes]` (LIVE.md §4) — not the platform's calibration, if programmes play correctly |
| `no sound: …` in the report or the window | no sound device, or the sound library is not installed (`pip install ".[show]"`) |
| Server refuses a programme made of a session: `motion_video_match` or `motion_duration` | it was made without the video of the session: `5dx live convert --video` (LIVE.md §11) |
| `could not find where the video belongs in the session` | the picture does not turn as the vehicle did (a chase or fixed camera, another session): give `--offset` |

More: LIVE.md §14.

## Interactive show (`5dx play`)

```bash
5dx play check -c play.toml          # what the file says, the logic in words, whether it can run
5dx play status --key KEY            # what a running session is doing
5dx play send event hit --seat A1    # one event, as the game would send it
```

| Symptom | Cause / fix |
|---|---|
| `error: … controller.toml: No such file` at the first try | the example expects the venue's files. For one PC: `5dx play example-config --bench -o play.toml`, then `run --simulate` |
| `port 47020 cannot be opened … address already in use` | another `5dx play run` is still running, or another program has the port: `--port N` |
| A page says "reconnecting" | the hub is not running or not reachable from that device: same network? a firewall on the hub's PC (TCP 47020)? The pages come back by themselves |
| The operator page says "refused" | the key is not this run's key: without `operator_key` in the file a new one is made at every start (it is printed) |
| The game connects but nothing happens | the session is in the lobby (Start), or held (Space / Release). "Left out (not running)" on the operator page counts what arrived in between |
| A seat does not move | its motion is "off" or "gentle" (seat page, operator page), the seat is switched off, its platform shows a fault (the reason is on the operator page; clear it, then "Go on after the fault"), or the gain is low |
| An event arrives (it is in the log) but no block reacts | the event's name in the `on_event` block is another one; `5dx play check` writes the blocks out in words |
| `some were left out` / code `slow_down` | a program sends more than `max_events_per_s` messages a second. Telemetry belongs in `motion` messages or UDP, which are not counted |
| "Logic: …" on the operator page, blocks "dropped" | one signal ran through more than 400 blocks, or scores set off scores eight levels deep: a wire circle that grows. `5dx play check --strict` |
| A seat button on a board does nothing | `5dx fx nodes` must list the board with "seat buttons" (a firmware built with `FIVEDX_INPUT_COUNT`, e.g. `wt32-eth01-buttons`). The buttons answer an open question first: a-d are then answers, not `on_input` |
| … in a film | the board talks to the show service then: `buttons_to` in its `controller.toml`, the same platform ids in both files (PLAY.md §9); `5dx controller check-config` says where the buttons go |
| Film: `film: no Control Server` in the status line | `[play.film] server`, the account, the password file; a viewer account can follow the film, only an operator account can pause it or start a programme |
| Film: a question appears twice, or late | the hub's clock is the Control Server's: check `poll_s` (0.25 s by default) and the network. A cue is never repeated after a pause; if it is, please report it with the hub's log |
| Film: a block's pause does nothing | the account is a viewer ("needs an operator account" in the log), or the Control Server refused (a transition was in progress: the reason is in the log) |
| The headset shows no question | 5Dx Player with `play_url` and `seat` in its `config.json`; its diagnostics screen has a line "Interactive" |
| Windows: the build or a program fails | [WINDOWS.md](WINDOWS.md): nothing of it was run on Windows by the author; the workflow's log is what is needed |

More: PLAY.md §11 says what was tested.

## Streaming (`5dx stream`)

```bash
5dx stream check FOLDER --viewers 50 --network 800      # what the videos are, and what they ask of the network
5dx stream probe http://SERVER:8080/media/NAME --viewers 50    # from where the viewers are: does the network carry them?
5dx stream control status --url http://SERVER:8080 --key KEY   # the show, who is watching, how far off they are
```

| Symptom | Cause / fix |
|---|---|
| A device says it cannot play the video | its browser lacks the codec: `5dx stream prepare --transcode` makes H.264 with AAC, which plays everywhere |
| Devices show *loading* again and again | the network (usually the Wi-Fi) does not carry viewers × bitrate: fewer devices per access point, or a lower bitrate |
| Devices wait although the theatre plays (`--follow`) | the note on the page and in the server's status line says why: the account, the Control Server's address, or the programme's video is not among the served files |
| No VR button in a headset's browser | the page must come over https: `5dx stream cert`, then `--cert`, `--cert-key` |

More: STREAMING.md §9.

## Show service: server connection, actuator link, motion quality

| Symptom | Cause / fix |
|---|---|
| Platform never appears on the dashboard | wrong `server_url`, firewall, server down; reconnection is automatic |
| `server rejected authentication` | wrong key for this platform id: `5dx-server device-key PLATFORM-07` |
| `server unreachable for 10s: returning to neutral` | by design after `server_loss_timeout_s`; effects stop with it |
| ERROR `no reply from actuator controller` | bridge not powered/flashed, wrong IP/port, wrong `link_platform_id`, firewall dropping UDP 47000 |
| ERROR `communication with actuator controller lost` | cable, switch, bridge reset. Fix the cause, then STOP (manual recovery) |
| ERROR `no reply from actuator controller` although the board is on and its address is right | the board still has a firmware 1.x: it counts this program's packets as invalid and does not answer. Flash the firmware of this package (INSTALL.md, "ESP32 and Arduino firmware") |
| ERROR `actuator controller fault: TIMEOUT` | the link was silent for more than 200 ms during the show. (A `TIMEOUT` a bridge holds from the time before the program was started is reset at the start by the show service, `nudge` and `pose`) |
| ERROR `no reply from actuator controller`, an **Arduino** on a USB cable | the address lacks `board=arduino` (`serial:///dev/ttyACM0?board=arduino`): without it the PC speaks at an ESP32's 921600 baud and at once, while the Arduino is restarting - a Mega 2560 then stays in its boot loader until its port is opened again. Or the wrong port: `5dx controller ports`. An old Nano whose boot loader takes longer than 2 s: `…?board=arduino&settle=3` |
| an Arduino's servos lose their pulse for a second when the theatre or a command starts | an UNO, Nano or Mega restarts whenever a program opens its USB port; the firmware then puts the servos in the middle, where a platform that was stopped already is. A Leonardo or Micro does not restart |
| `serial address …: unknown board …` / `unknown option …` | the address is `serial://PORT?board=esp32` or `?board=arduino`, with `baud=` and `settle=` if needed (CLI.md, "A board on a USB cable") |
| `… is in use by another program` (a serial port) | the show service, the theatre or a serial monitor holds the port: one program per port |
| ERROR `… ESTOP` | the safety chain is open. Reset the hardware E-stop, then STOP on the dashboard |
| `driver "hydraulic" …: the kind of actuator is set with actuator = …` | `driver` is the link (`esp32`, `modbus_tcp`, `udp`) and `actuator` the kind (ACTUATORS.md §3) |
| ERROR `CONFIG: the board drives 6 actuators, the profile has 3` | the board's `FIVEDX_AXES` (or its output kind: valves or positions) does not fit the profile: build the firmware for the platform (ACTUATORS.md §4) |
| ERROR `actuator 2 does not follow its command: … mm off` | jammed or overloaded actuator, no pressure or air, a drive or amplifier off or in fault, a sensor wrongly scaled. Check that actuator, then STOP. Thresholds: `[supervision]` (ACTUATORS.md §5) — raise them only for a real, measured delay |
| ERROR `FEEDBACK` (ESP32) | a position sensor reads outside its valid range: wire, sensor supply, the 150 Ω resistor, `FIVEDX_SENSOR_RAW_*` |
| ERROR `SUPPLY` / `SUPPLY: the device is not ready` | the pressure switch, power unit or drive "ready" dropped while the platform moved |
| ERROR `DEVICE: the device reports a fault` | the PLC's or drive's own fault bit (`[modbus] fault_bit`): read its diagnostics |
| Modbus: `exception 2` (illegal address) | `[modbus]` register numbers are protocol addresses from 0: a PLC's 40001 is 0 |
| UDP device: status `UNSUPERVISED (no feedback)` | the device sends no positions back (`[udp] feedback`); the show service cannot see it — make sure it parks by itself |
| On/off seat chatters or hardly moves | `[onoff] on_level` / `off_level` (hysteresis), `min_dwell_s`; the speed comes from the flow-control valves |
| Platform moves in the wrong direction on one axis | geometry or drive direction wrong — stop and redo CALIBRATION.md §4 |
| Jerky motion, `loop_overruns` increasing | CPU overloaded: fewer platforms per process, faster computer. (The effects thread is separate and light; its own counter is `effects.overruns`) |
| Platform lags the picture | `latency_compensation_s` (CALIBRATION.md §5) |
| Server refuses the file: `motion_video_match` | the motion was made from a different video file than the one uploaded |
| Server refuses: `motion_programme_id` | wrong *Programme ID*; export again with the programme's number |

## Reporting a problem

Include `5dx --version`, `5dx fx info <file>`, the patch, the output of
`5dx controller check-config`, the relevant part of the service log, and for extraction
problems `5dx extract info <video>` and the settings JSON.
