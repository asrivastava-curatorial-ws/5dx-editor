> The Control Server is part of 5Dx Editor: `5dx-server ...` and `5dx server ...` are the same command.
> Started from the Editor's Control Server window or with `5dx theatre up`, its configuration is `server.toml`
> in the theatre's folder and its data are in `server-data/` there ([../CONTROL_SERVER.md](../CONTROL_SERVER.md)).
> The examples below are those of a server PC that runs it as a service (§5 there): configuration
> `/etc/fivedx/server.toml`, data in `/var/lib/fivedx`, user `fivedx`, unit `fivedx-server`.

# Control Server — Data and Database

## Data directory

`server.data_dir` (default `/var/lib/fivedx`, owned by the service user, mode 0750):

| Path | Content |
|---|---|
| `fivedx.sqlite3` (+ `-wal`, `-shm`) | SQLite database (users, sessions, programmes, devices, audit log) |
| `secret.key` | installation master secret (64 hex digits, mode 0600). **All device keys are derived from it** |
| `show_state.json` | current show timeline and black-screen flag, restored after a server restart |
| `content/videos/<sha256>.<ext>` | programme videos, content-addressed by SHA-256 |
| `content/motions/<sha256>.motion` | motion files, content-addressed |
| `content/tmp/` | uploads in progress (removed when finished) |
| `initial-admin-password.txt` | only after the first start with a generated password; delete it after the first login |

Content files are immutable: a new upload creates a new file (new SHA-256); files no longer
referenced by any programme are deleted automatically.

## Database engine

* SQLite 3 through SQLAlchemy 2, one file, no separate database server.
* Pragmas on every connection: `journal_mode=WAL` (readers never block the writer; consistent
  online backups), `foreign_keys=ON`, `synchronous=NORMAL`.
* Schema version: table `schema_info` (one row). This server writes and expects **version 1**. A
  database with a newer version is refused at start (protection against running an older server on
  newer data). Future versions will migrate forward automatically at start and record the new
  version; take a backup before every update (BACKUP.md).

## Tables

### `users`

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `username` | varchar(64) unique | 3–64 of `A-Z a-z 0-9 _ . -` |
| `password_hash` | varchar(256) | scrypt (salt and parameters in the hash string) |
| `role` | varchar(16) | `ADMIN`, `TECHNICIAN`, `OPERATOR`, `VIEWER` |
| `enabled` | boolean | |
| `created_at`, `last_login_at` | datetime (UTC) | |

### `session_tokens`

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `token_hash` | varchar(64) unique | SHA-256 of the bearer token; the token itself is never stored |
| `user_id` | FK → users.id (cascade delete) | |
| `created_at`, `expires_at` | datetime (UTC) | expired rows are purged at each login |

### `programmes`

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK (1–9999, assigned or chosen) | the number used by PLAY |
| `name`, `description` | text | |
| `projection` | `flat` \| `180` \| `360` | |
| `stereo` | `mono` \| `sbs` \| `ou` | |
| `loop`, `published` | boolean | |
| `revision` | integer | +1 on every content or layout change |
| `video_sha256`, `video_filename`, `video_size`, `video_version` | | current video file; version +1 per upload |
| `video_duration_s`, `video_width`, `video_height`, `video_frame_rate`, `video_container` | | probed from the container at upload |
| `motion_sha256`, `motion_filename`, `motion_size`, `motion_version` | | current `.motion` file |
| `motion_duration_s`, `motion_sample_rate_hz` | | from the `.motion` header |
| `motion_video_sha256` | varchar(64) | video checksum recorded by the extractor — compared with `video_sha256` (motion–video match) |
| `motion_programme_id` | integer | programme id recorded in the `.motion` header |
| `validation_status` | `unknown` \| `passed` \| `failed` | reset to `unknown` by any change |
| `validation_report` | JSON text | list of `{check, status, detail}` |
| `validated_at`, `published_at`, `created_at`, `updated_at` | datetime (UTC) | |

### `devices`

| Column | Type | Notes |
|---|---|---|
| `id` | varchar(64) PK | `VR-01`, `PLATFORM-03`, … |
| `device_type` | `vr_player` \| `motion_controller` | |
| `label` | varchar(128) | e.g. seat number |
| `enabled` | boolean | disabled devices are refused (close code 4403) |
| `app_version`, `protocol_version` | | from the last REGISTER |
| `capabilities`, `hardware` | JSON text | from the last REGISTER |
| `first_seen`, `last_seen`, `last_address` | | |

Live status (connection, state, position, drift, errors) is kept in memory only; it is rebuilt
from the devices' messages within seconds after a restart.

### `audit_log`

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `request_id` | varchar(64), indexed | the same id travels with the command to every device |
| `timestamp` | datetime (UTC), indexed | |
| `user` | varchar(64) | user name, or device id for device events |
| `action` | varchar(64), indexed | `PLAY`, `STOP`, `LOGIN`, `VIDEO_UPLOAD`, `PROGRAMME_PUBLISH`, `DEVICE_CONNECT`, `DEVICE_AUTH`, … |
| `programme_id` | integer, nullable | |
| `result` | varchar(16) | `accepted`, `ok`, `rejected`, `error`, `cancelled` |
| `detail` | text | |
| `source` | varchar(64) | client IP address |

The audit log is append-only from the application's point of view. It grows by a few thousand
rows per show day; one year is typically well below 100 MB. To archive old rows, take a backup and
then, with the server stopped:

```bash
sudo -u fivedx sqlite3 /var/lib/fivedx/fivedx.sqlite3 \
  "DELETE FROM audit_log WHERE timestamp < date('now','-365 days'); VACUUM;"
```

## Inspecting the database

Read-only inspection is safe while the server runs (WAL mode):

```bash
sudo apt install -y sqlite3
sudo -u fivedx sqlite3 -readonly /var/lib/fivedx/fivedx.sqlite3 \
  "SELECT id, name, published, revision, validation_status FROM programmes;"
sudo -u fivedx sqlite3 -readonly /var/lib/fivedx/fivedx.sqlite3 \
  "SELECT timestamp, user, action, programme_id, result, detail FROM audit_log ORDER BY id DESC LIMIT 20;"
```

Do not modify the database by hand while the server is running; use the Web UI, the API or the
CLI.
