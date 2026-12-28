> The Control Server is part of 5Dx Editor: `5dx-server ...` and `5dx server ...` are the same command.
> Started from the Editor's Control Server window or with `5dx theatre up`, its configuration is `server.toml`
> in the theatre's folder and its data are in `server-data/` there ([../CONTROL_SERVER.md](../CONTROL_SERVER.md)).
> The examples below are those of a server PC that runs it as a service (§5 there): configuration
> `/etc/fivedx/server.toml`, data in `/var/lib/fivedx`, user `fivedx`, unit `fivedx-server`.

# Control Server — Administrator Guide

For administrators and technicians. Operators running shows only need OPERATOR_GUIDE.md.
All examples assume the server at `192.168.10.2:8080`. `5dx-server` CLI commands run on the
server host:

| Installation | How to run a CLI command |
|---|---|
| the theatre's folder (the Editor's window, `5dx theatre up`) | `5dx server -c ~/5Dx/theatre/server.toml <command>` |
| a service on a server PC | `sudo -u fivedx FIVEDX_CONFIG=/etc/fivedx/server.toml /opt/fivedx/venv/bin/5dx-server <command>` |

## 1. Roles

Roles are ordered; each includes the rights of the roles below it.

| Role | Can |
|---|---|
| VIEWER | see the dashboard, programmes, device status, system information |
| OPERATOR | + PLAY, PAUSE, RESUME, STOP, RESTART, SYNC ALL, BLACK SCREEN |
| TECHNICIAN | + create/edit programmes, upload video/motion, validate, publish/unpublish, label/enable/disable/forget devices, read the audit log, download content |
| ADMIN | + users, device keys, delete programmes |

Every REST endpoint except `/api/v1/health`, `/api/v1/time` and `/api/v1/protocol/schema` needs a
signed-in user with the listed role; device content downloads need the device's session token.

## 2. Users

Web UI: **Users** (ADMIN). CLI equivalents:

```bash
5dx-server user list
printf '%s\n' 'S3cure-passphrase' | 5dx-server user add alice --role OPERATOR --password-stdin
5dx-server user role alice TECHNICIAN
printf '%s\n' 'N3w-passphrase' | 5dx-server user passwd alice --password-stdin
5dx-server user disable alice      # signs her out everywhere
5dx-server user enable alice
```

* Passwords: at least 8 characters, stored as scrypt hashes.
* Sessions last `security.session_ttl_hours` (default 12 h). Signing out revokes the token.
* After `security.login_max_failures` (5) wrong passwords a username is locked for
  `security.login_lockout_seconds` (300 s).
* An administrator cannot demote, disable or delete their own account, so at least one ADMIN
  always remains. Changing a user's role or password, or disabling the user, ends their sessions.

## 3. Devices and device keys

Device ids: `VR-01` … `VR-20` for headsets and `PLATFORM-01` … `PLATFORM-20` for motion
platforms (prefixes and counts are configurable, `[devices]`). Each device authenticates with a
**device key** derived from the installation secret `/var/lib/fivedx/secret.key`:

```bash
5dx-server device-key VR-01 VR-02 PLATFORM-01      # prints "<id><TAB><key>" lines
```

The Web UI shows a single key under **Devices → Show key** (ADMIN). Keys never travel over the
network during authentication (HMAC challenge–response, see PROTOCOL.md §3).

* **VR headsets**: put the key into the headset's `config.json` (`client_id`, `server_url`,
  `device_key`). 5Dx Player has `tools/provision_headset.sh` that does this over adb.
* **Motion platforms**: put each key into the Motion Controller configuration
  (`device_key_file = "keys/PLATFORM-01.key"`, file mode 600).

Keep `secret.key` safe and backed up (BACKUP.md): if it is lost or replaced, **every** device key
changes and all devices must be re-provisioned.

Registration: with `devices.auto_register = true` (default) a device that authenticates is added to
the registry automatically. Set it to `false` to accept only devices already in the registry.

**Devices** page (TECHNICIAN): label a device (e.g. "Seat B4"), disable it (it is refused with
close code 4403 and shown as DISABLED), enable it again, or forget it (removed from the registry;
it re-registers when it next connects, unless auto-registration is off).

Offline detection: devices send a heartbeat every `devices.heartbeat_interval_s` (1 s); after
`devices.offline_timeout_s` (5 s) without any message a device is shown OFFLINE and dropped.

## 4. Programmes

A programme = one video + one `.motion` file + metadata. Programme ids are 1–9999 (PLAY 1 = id 1).

### 4.1 Workflow (Web UI: Programmes)

1. **Create**: id (optional, otherwise the next free one), name, projection (`flat`, `180`, `360`),
   stereo (`mono`, `sbs`, `ou`), loop on/off.
2. **Upload video**: `.mp4`/`.m4v`/`.mov` (H.264/H.265) or `.ogv` (Ogg Theora). The server stores it
   under its SHA-256 and reads duration, frame size and frame rate from the container.
3. **Generate motion** with the Motion Extractor **from the uploaded video file** and the
   programme id (`5dx-extract generate video.mp4 --programme-id 1 --profile platform.toml`).
4. **Upload motion** (`.motion`).
5. **Validate** — the report lists every check (pass / warn / fail).
6. **Publish** — only possible when no check fails. Publishing sends the new MANIFEST to every
   connected device; headsets and platforms start downloading in the background.

Uploading a new video or motion file to a published programme **unpublishes** it (revision +1)
until it is validated and published again. Unpublish and delete are refused while the programme
is playing. Content files no longer referenced by any programme are deleted automatically.

### 4.2 Validation checks

| Check | Fails when |
|---|---|
| `video_exists`, `video_checksum` | no video, file missing, or its SHA-256 no longer matches (disk corruption) |
| `duration` | the video cannot be probed or is too short |
| `projection_metadata`, `stereo_metadata` | invalid projection/stereo value |
| `player_support` | 5Dx Player cannot play this container for this layout: `.mp4` and `.ogv` are accepted (`content.mono_containers`, `content.stereo_containers`; 5Dx Player's VIDEO_FORMATS.md). While headsets with a player older than 6.0 are in use, set `stereo_containers = ["ogv"]` |
| `frame_layout` (warn only) | the frame aspect ratio is unusual for the layout (e.g. 360 mono not 2:1) |
| `motion_exists` | no `.motion` file (warn only if `content.require_motion = false`) |
| `motion_checksum`, `motion_format` | file missing/corrupted, or not a valid `.motion` 1.x file (header, sample block checksum) |
| `motion_video_match` | **the motion file was generated from a different video version**: the video SHA-256 recorded in the `.motion` header differs from the uploaded video |
| `motion_programme_id` | the motion file was generated for another programme id |
| `motion_duration` | motion and video durations differ by more than `content.duration_tolerance_s` (0.25 s) |
| `motion_validity` | NaN/inf samples, or peaks beyond the generic bounds `content.motion_max_translation_m` / `motion_max_rotation_rad` |
| `motion_profile_validation` (warn only) | the extractor did not record a passed validation against a platform profile |

The authoritative motion limits are those of each **platform profile** in the Motion Controller,
which enforces them at run time regardless of the file.

### 4.3 Video formats

Every layout - 2D, 3D SBS/OU, 180 and 360 - plays from `.mp4` (H.264 or H.265) on headsets and computers; `.ogv` (Ogg
Theora) plays too, on the processor. Details, resolutions and ffmpeg commands: `player/VIDEO_FORMATS.md`.

## 5. Show behaviour settings (`[playback]`)

| Key | Default | Meaning |
|---|---|---|
| `start_lead_s` | 3.0 | PLAY/RESTART start this far in the future (min 0.5). Must cover command delivery to every device |
| `command_lead_s` | 0.5 | PAUSE takes effect this far in the future |
| `resume_lead_s` | 1.0 | RESUME lead (headsets pre-seek during it) |
| `prepare_timeout_s` | 120 | how long PLAY waits for READY from every device |
| `start_policy` | `ready_devices` | `ready_devices`: start with the devices that are ready, others join late in sync; `all_ready`: refuse to start unless every connected device is ready |
| `transition_gap_s` | 3.0 | programme switch: pause between STOP and PREPARE so platforms can park |

## 6. Configuration reference

File: `/etc/fivedx/server.toml` (path from `-c` or `FIVEDX_CONFIG`). All keys are optional;
`config/server.example.toml` documents every key with its default. Check a file with
`5dx-server -c file.toml check-config`. Environment overrides: `FIVEDX_CONFIG`,
`FIVEDX_DATA_DIR`, `FIVEDX_PORT`, `FIVEDX_LOG_FORMAT`.

| Section | Keys |
|---|---|
| `[server]` | `host` (0.0.0.0), `port` (8080), `data_dir`, `log_level` (INFO), `log_format` (json \| text), `log_file` (optional rotating file, 20 MB × 5), `public_base_url` |
| `[security]` | `session_ttl_hours`, `login_max_failures`, `login_lockout_seconds`, `initial_admin_password` |
| `[devices]` | `heartbeat_interval_s`, `offline_timeout_s`, `expected_vr_players` (20), `expected_platforms` (20), `vr_prefix`, `platform_prefix`, `auto_register`, `joining` (players may ask to be let in), `finder_port` (UDP 47830) |
| `[playback]` | see §5, plus `default_loop` |
| `[content]` | `max_upload_mb` (8192), `duration_tolerance_s`, `require_motion`, `motion_max_translation_m`, `motion_max_rotation_rad`, `mono_containers`, `stereo_containers` |

Restart after changes: `sudo systemctl restart fivedx-server`.

## 7. Audit log

**Audit log** page (TECHNICIAN) or `GET /api/v1/audit`. Every operator command is recorded twice
for transitions (PLAY: `accepted` when issued, then `ok`/`error`/`cancelled` with the same
`request_id`), every other command once, plus logins, user and device changes, uploads,
validations and publications, and device connect/disconnect/authentication failures. Each entry:
request id, UTC timestamp, user (or device id), action, programme, result, detail, source IP. The
same `request_id` appears in the messages sent to the devices and in their STATUS
(`last_request_id`), so a command can be traced end to end.

## 8. Logs

The service logs to stdout/journald (`log_format = "json"`: one JSON object per line):

```bash
sudo journalctl -u fivedx-server -f
sudo journalctl -u fivedx-server --since "1 hour ago" | grep '"level": "WARNING"'
```

## 9. Time

The master clock is anchored to the host's wall clock once at start and then advanced by the
monotonic clock, so it never jumps while the server runs. Devices measure their offset to it
continuously (PROTOCOL.md §4); no NTP is needed on the devices. Keep the server host on NTP/chrony
anyway so that log and audit timestamps are correct.
