> The Control Server is part of 5Dx Editor: `5dx-server ...` and `5dx server ...` are the same command.
> Started from the Editor's Control Server window or with `5dx theatre up`, its configuration is `server.toml`
> in the theatre's folder and its data are in `server-data/` there ([../CONTROL_SERVER.md](../CONTROL_SERVER.md)).
> The examples below are those of a server PC that runs it as a service (§5 there): configuration
> `/etc/fivedx/server.toml`, data in `/var/lib/fivedx`, user `fivedx`, unit `fivedx-server`.

# Control Server — Operator Guide

How to run shows from the dashboard. You need an OPERATOR (or higher) account. The dashboard works
on a desktop, a laptop or a tablet: open `http://<server>:8080/` and sign in.

> **Safety first.** The dashboard is not an emergency stop. Every motion platform must have a
> hardware emergency-stop circuit within reach of the attendant that cuts actuator power
> independently of any software. Use the hardware E-stop for any emergency — not STOP, PAUSE or
> BLACK SCREEN.

## 1. The Show page

| Area | Shows |
|---|---|
| Status bar | current programme (number · name), playback state (IDLE, PREPARING, PLAYING, PAUSED, STOPPED), current time, programme position / duration with progress bar, loop counter, last command and its result |
| Programme buttons | one button per **published** programme; the selected one has an amber frame, the running one a green dot |
| Commands | PLAY, PAUSE, RESUME, STOP, RESTART, SYNC ALL, BLACK SCREEN |
| VR players | one tile per headset VR-01 … VR-20 |
| Motion platforms | one tile per platform PLATFORM-01 … PLATFORM-20 |

Device tiles: state badge, programme, position, drift (ms), round-trip latency (ms) and time since
the last heartbeat. Click a tile for all details (clock offset, versions, errors, IP address).
Each group header shows how many devices are connected/running and the largest |drift|.

| Tile colour | Meaning |
|---|---|
| green bar | PLAYING (headset) / RUNNING (platform) |
| blue bar | ready: READY, IDLE, STOPPED |
| amber bar | in transition or attention: PREPARING, SCHEDULED, PAUSED, ENDED, … |
| red bar | ERROR or FAULT — open the tile to read the error |
| dimmed | DISCONNECTED (offline for more than the offline timeout) |
| drift amber / red | \|drift\| above 40 ms / above 100 ms |

Platform states: READY (idle at neutral, waiting), RUNNING (engaging, playing or paused on the
programme), STOPPED (returning to or at neutral/park), ERROR (fault — needs a technician).

## 2. Commands

All commands are scheduled on the theatre's master clock, so every device acts at the same moment.

| Command | What happens |
|---|---|
| **PLAY** | Select a programme, press PLAY. If another programme is running you confirm a **switch**: every device stops, platforms park, the new programme is prepared on all devices, then starts together. The status shows "preparing programme N: x/40 ready". Playback starts 3 s (configurable) after every device is ready. The programme loops until STOP (if its loop setting is on). |
| **PAUSE** | Pauses video and motion 0.5 s later at exactly the same programme position on every device. Platforms hold their pose (or go neutral, depending on the platform configuration). |
| **RESUME** | Continues from the paused position 1 s later; headsets pre-position during that second. |
| **STOP** | Asks for confirmation; stops the programme on every device; platforms return smoothly to neutral; headsets show black. |
| **RESTART** | Restarts the current programme from the beginning, 3 s later, on every device. |
| **SYNC ALL** | Sends the authoritative timeline to every device with "force": each device re-measures its clock and re-aligns immediately (a controlled seek where needed). Use it if one or more devices show large drift. |
| **BLACK SCREEN** | Toggles black on every headset (and mutes the sound, by default). The programme and the platforms **continue** underneath; press again to show the picture. Use it e.g. while seating guests during a running loop. It is not an emergency function. |

A command that is not possible (e.g. RESUME while not paused) is refused with an explanation in a
message at the bottom of the screen. Every command is written to the audit log with your name.

## 3. Show procedure

**Before the first show of the day**

1. Check the server: the Show page loads, the clock runs.
2. Switch on the motion platforms (after the technician's daily checks) and the headsets.
3. Wait until all expected tiles are connected (group header "20/20 connected"), headsets READY,
   platforms READY. Investigate any red tile before guests board.
4. Optionally run one programme without guests and watch drift and platform motion.

**Each show**

1. Seat and secure the guests (restraints!). Headsets on; ask guests to look forward.
2. Select the programme, press **PLAY**. Watch the status: PREPARING → PLAYING.
3. During the show watch for red/dimmed tiles and drift values.
4. To end: **STOP**. Wait until all platforms show STOPPED (neutral) before guests leave the seats.

**Late headset**: a headset that connects or finishes downloading after the start joins the running
programme in sync automatically (no restart for the others).

## 4. When something goes wrong

| You see | Do |
|---|---|
| One headset DISCONNECTED | Check that it is switched on and in range of the Wi-Fi. It keeps playing the programme on its own clock while disconnected and re-syncs automatically when it comes back. |
| One headset with large drift (red) for more than a few seconds | Press **SYNC ALL**. If it persists, ask a technician (headset may be overloaded or its video file corrupted — it will re-download). |
| Headset ERROR "not ready" | The programme could not be loaded on that headset (download failed, storage full, unsupported format). Start the show anyway (it will play on the others); tell a technician. |
| Platform ERROR / FAULT | The platform stopped itself and returned to a safe position. Do not restart it with guests on board until a technician has checked it. |
| PLAY stays in PREPARING | Some device has not answered READY. After `prepare_timeout` the show starts with the ready devices (default policy). Check the tiles for PREPARING/ERROR. |
| The dashboard stops updating (status dot next to your name not green) | Your browser lost the server. Devices keep running the programme. Check the tablet/laptop network, then reload the page. |
| Any danger to people | **Hardware emergency stop.** Then STOP on the dashboard. |

## 5. End of the day

1. **STOP** if anything is still playing; wait for all platforms STOPPED.
2. Switch off platforms (technician procedure) and headsets; put headsets on charge.
3. Sign out.
