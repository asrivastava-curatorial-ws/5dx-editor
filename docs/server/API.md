> The Control Server is part of 5Dx Editor: `5dx-server ...` and `5dx server ...` are the same command.
> Started from the Editor's Control Server window or with `5dx theatre up`, its configuration is `server.toml`
> in the theatre's folder and its data are in `server-data/` there ([../CONTROL_SERVER.md](../CONTROL_SERVER.md)).
> The examples below are those of a server PC that runs it as a service (§5 there): configuration
> `/etc/fivedx/server.toml`, data in `/var/lib/fivedx`, user `fivedx`, unit `fivedx-server`.

# Control Server — REST and WebSocket API (v1)

Base URL: `http://<server>:8080`. JSON in and out (UTF-8) unless stated. The device protocol
(`/ws/v1/device`) is specified separately in [PROTOCOL.md](../PROTOCOL.md). The interactive OpenAPI
description is served by the running server at `/api/docs` (machine-readable: `/api/openapi.json`).

## Authentication

```bash
TOKEN=$(curl -s -X POST http://192.168.10.2:8080/api/v1/auth/login \
  -H 'Content-Type: application/json' -d '{"username":"alice","password":"S3cure-passphrase"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
curl -s -H "Authorization: Bearer $TOKEN" http://192.168.10.2:8080/api/v1/playback/state
```

* Send the session token as `Authorization: Bearer <token>`. Tokens expire after
  `security.session_ttl_hours`.
* Role required per endpoint: **V** VIEWER, **O** OPERATOR, **T** TECHNICIAN, **A** ADMIN (higher roles
  include lower ones), **—** no authentication.
* Errors: `{"detail": ...}` with 400 (bad request), 401 (not signed in / bad token / bad
  credentials), 403 (role too low), 404, 409 (conflict, e.g. command not possible now, validation
  failed, programme in use), 413 (upload too large), 415 (unsupported file type), 422 (invalid
  body or unreadable file), 429 (login locked), 500.

## Endpoints

### Auth and users

| Method | Path | Role | Body / query | Result |
|---|---|---|---|---|
| POST | `/api/v1/auth/login` | — | `{"username","password"}` | `{"token","username","role","expires_at"}` |
| POST | `/api/v1/auth/logout` | V | — | revokes the token |
| GET | `/api/v1/auth/me` | V | — | `{"id","username","role"}` |
| POST | `/api/v1/auth/password` | V | `{"current_password","new_password"}` (≥ 8 chars) | ends all sessions of the user |
| GET | `/api/v1/users` | A | — | list of users |
| POST | `/api/v1/users` | A | `{"username","password","role"}` | 201, user |
| PATCH | `/api/v1/users/{id}` | A | `{"role"?, "enabled"?, "password"?}` | user |
| DELETE | `/api/v1/users/{id}` | A | — | `{"result":"ok"}` |

User object: `{"id","username","role","enabled","created_at","last_login_at"}`.

### Programmes

| Method | Path | Role | Body / query | Result |
|---|---|---|---|---|
| GET | `/api/v1/programmes` | V | `?published=true\|false` | list of programmes |
| GET | `/api/v1/programmes/{id}` | V | — | programme |
| POST | `/api/v1/programmes` | T | `{"programme_id"?: 1..9999, "name", "description"?, "projection": "flat"\|"180"\|"360", "stereo": "mono"\|"sbs"\|"ou", "loop"?: true}` | 201, programme |
| PATCH | `/api/v1/programmes/{id}` | T | any of `name, description, projection, stereo, loop` | programme; changing projection, stereo or loop unpublishes it (409 while it is playing) |
| DELETE | `/api/v1/programmes/{id}` | A | — | 409 while in use |
| PUT | `/api/v1/programmes/{id}/video?filename=show.mp4` | T | raw file body (`application/octet-stream`) | programme; unpublishes |
| PUT | `/api/v1/programmes/{id}/motion?filename=show.motion` | T | raw file body | programme; unpublishes |
| POST | `/api/v1/programmes/{id}/validate` | T | — | `{"programme_id","passed","checks":[{"check","status","detail"}]}` |
| GET | `/api/v1/programmes/{id}/validation` | V | — | last validation report |
| POST | `/api/v1/programmes/{id}/publish` | T | — | programme; 409 with the checks if validation fails |
| POST | `/api/v1/programmes/{id}/unpublish` | T | — | programme; 409 while in use |

Upload example (files of several GB are streamed to disk, hashed on the way, then probed):

```bash
curl -s -X PUT -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/octet-stream' \
  --data-binary @rollercoaster_360.mp4 \
  "http://192.168.10.2:8080/api/v1/programmes/1/video?filename=rollercoaster_360.mp4"
curl -s -X PUT -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/octet-stream' \
  --data-binary @rollercoaster_360.motion \
  "http://192.168.10.2:8080/api/v1/programmes/1/motion?filename=rollercoaster_360.motion"
curl -s -X POST -H "Authorization: Bearer $TOKEN" http://192.168.10.2:8080/api/v1/programmes/1/validate
curl -s -X POST -H "Authorization: Bearer $TOKEN" http://192.168.10.2:8080/api/v1/programmes/1/publish
```

Programme object (abridged):

```json
{"programme_id": 1, "name": "Rollercoaster", "description": "", "projection": "360", "stereo": "mono",
 "loop": true, "published": true, "revision": 3, "duration_s": 182.4,
 "video": {"sha256": "…", "filename": "rollercoaster_360.mp4", "size": 734003200, "version": 2,
           "duration_s": 182.4, "width": 5760, "height": 2880, "frame_rate": 30.0, "container": "mp4"},
 "motion": {"sha256": "…", "filename": "rollercoaster_360.motion", "size": 1048680, "version": 2,
            "duration_s": 182.4, "sample_rate_hz": 100.0, "video_sha256": "…", "programme_id": 1},
 "validation": {"status": "passed", "report": [{"check": "motion_video_match", "status": "pass", "detail": "…"}],
                "validated_at": "2026-11-02T10:15:00Z"},
 "published_at": "…", "created_at": "…", "updated_at": "…"}
```

### Playback (show control)

| Method | Path | Role | Body | Result |
|---|---|---|---|---|
| GET | `/api/v1/playback/state` | V | — | show snapshot (below) |
| POST | `/api/v1/playback/play` | O | `{"programme_id": 1}` | command result (`accepted`; the transition completes asynchronously) |
| POST | `/api/v1/playback/pause` | O | — | command result |
| POST | `/api/v1/playback/resume` | O | — | command result |
| POST | `/api/v1/playback/stop` | O | — | command result |
| POST | `/api/v1/playback/restart` | O | — | command result |
| POST | `/api/v1/playback/sync` (alias `sync_all`) | O | — | command result |
| POST | `/api/v1/playback/black_screen` | O | `{"enabled": true\|false}` (omit to toggle) | command result |

Command result: `{"request_id","action","result": "accepted"|"ok","detail","programme_id","timestamp","user"}`;
a refused command returns 409 with the same object (`result: "rejected"`).

Show snapshot:

```json
{"server_time": 1793640216.07, "programme_name": "Rollercoaster", "position_s": 12.48, "loop_count": 0,
 "black_screen": false, "transition_active": false, "phase_detail": "",
 "timeline": {"timeline_id": 7, "state": "PLAYING", "programme_id": 1, "epoch": 1793640203.59,
              "position_s": 0.0, "duration_s": 182.4, "loop": true, "start_at": 1793640203.59,
              "server_time": 1793640216.07},
 "last_command": {"request_id": "…", "action": "PLAY", "result": "ok", "detail": "started at master …; ready 40/40", "…": "…"}}
```

### Devices

| Method | Path | Role | Body | Result |
|---|---|---|---|---|
| GET | `/api/v1/devices` | V | — | `{"vr_players": [...], "motion_platforms": [...]}` live status |
| GET | `/api/v1/devices/registry` | T | — | registered devices (first/last seen, versions, capabilities) |
| PATCH | `/api/v1/devices/{id}` | T | `{"enabled"?, "label"?}` | device; disabling disconnects it |
| DELETE | `/api/v1/devices/{id}` | T | — | forgets the device |
| GET | `/api/v1/devices/{id}/key` | A | — | `{"device_id","device_key"}` (audited) |

Live device entry: `device_id, device_type, label, enabled, registered, connection
(CONNECTED|DISABLED|OFFLINE), state, programme_id, timeline_id, position_s, expected_position_s,
drift_ms, latency_ms, clock_offset_ms, last_heartbeat_s, status_age_s, app_version, address,
errors[], details{…all other STATUS fields reported by the device…}`.

### System

| Method | Path | Role | Result |
|---|---|---|---|
| GET | `/api/v1/health` | — | `{"status":"ok"\|"degraded","product","version","protocol","uptime_s","devices_connected"}` |
| GET | `/api/v1/time` | — | `{"master_time","protocol"}` |
| GET | `/api/v1/protocol/schema` | — | JSON Schema of the device protocol |
| GET | `/api/v1/system` | V | versions, data directory, configuration file, storage, device and playback settings |
| GET | `/api/v1/audit` | T | `?limit=100&offset=0&action=PLAY&user=alice` → `{"total","entries":[{"id","request_id","timestamp","user","action","programme_id","result","detail","source"}]}` |

### Content distribution

`GET /content/v1/{video|motion}/{sha256}` — used by headsets and motion controllers. Accepts the
device session's `content_token` (`Authorization: Bearer …` or `?token=`), or a TECHNICIAN
session token. Supports HTTP `Range` (resumable downloads, 206 Partial Content). Responses carry
`ETag: "<sha256>"` and `X-Content-SHA256`.

## Operator WebSocket

`ws://<server>:8080/ws/v1/operator?token=<session token>` (any signed-in user). The server pushes
`{"type":"state","show":<show snapshot>,"devices":<devices>}` twice per second and closes the
socket with code 4401 when the token becomes invalid. The dashboard uses it and falls back to
polling the REST endpoints when the socket is unavailable.
