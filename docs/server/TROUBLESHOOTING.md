> The Control Server is part of 5Dx Editor: `5dx-server ...` and `5dx server ...` are the same command.
> Started from the Editor's Control Server window or with `5dx theatre up`, its configuration is `server.toml`
> in the theatre's folder and its data are in `server-data/` there ([../CONTROL_SERVER.md](../CONTROL_SERVER.md)).
> The examples below are those of a server PC that runs it as a service (§5 there): configuration
> `/etc/fivedx/server.toml`, data in `/var/lib/fivedx`, user `fivedx`, unit `fivedx-server`.

# Control Server — Troubleshooting

First steps for any problem:

```bash
sudo systemctl status fivedx-server
sudo journalctl -u fivedx-server -n 200 --no-pager
curl -s http://127.0.0.1:8080/api/v1/health
df -h /var/lib/fivedx
```

The **Audit log** page shows every command with its result and detail; the device tiles show each
device's last errors (click a tile).

## Server

| Symptom | Cause / fix |
|---|---|
| Service does not start, "Address already in use" | another process uses port 8080: `sudo ss -ltnp \| grep 8080`; change `server.port` (and every device's `server_url`) or stop the other service |
| "database schema version N is newer than this server" | the data directory was used by a newer server version; install that version or restore an older backup |
| "… secret.key is too short" | the secret file is damaged: restore it from a backup. Deleting it creates a new secret, which **changes every device key** |
| Web UI loads but shows no data / "connection lost" | browser cannot open the WebSocket (proxy/firewall); the UI falls back to polling. Allow WebSocket upgrades on port 8080 |
| Cannot sign in, "too many failed logins" | wait `security.login_lockout_seconds` (300 s) or reset the password with `5dx-server user passwd <name> --password-stdin` |
| Lost the only admin password | on the server: `printf '%s\n' 'New-passw0rd' \| 5dx-server user passwd admin --password-stdin` (ADMIN_GUIDE.md has the command's full form) |
| Disk full | `df -h /var/lib/fivedx` shows it early. Delete unused programmes (content is garbage-collected), move backups away, extend the disk. Uploads fail with 413/500 when space runs out |

## Devices

| Symptom on the dashboard / device | Cause / fix |
|---|---|
| Device never appears | wrong `server_url` (must be `ws://<server-ip>:8080/ws/v1/device`), firewall, or Wi-Fi isolation ("client isolation" on the access point must be off for the theatre SSID) |
| Audit log: `DEVICE_AUTH rejected`, device log "authentication rejected" (close 4401) | wrong device key, or the key belongs to another device id. Print the right one: `5dx-server device-key VR-07` |
| Close 4403 "disabled" / "not registered" | the device is disabled on the Devices page, or `auto_register = false` and the id is unknown |
| Close 4409 | two devices use the same id: the newer connection replaced the older one. Give each headset its own `client_id` |
| Close 4400 `UNSUPPORTED_PROTOCOL` | the device's software speaks another protocol or another major version of it (a player older than 5Dx Player 5.1.0 does): update the device or the server |
| Device flips between CONNECTED and OFFLINE | weak Wi-Fi, or the device sleeps (Quest proximity sensor — see 5Dx Player's TROUBLESHOOTING.md). Increase `devices.offline_timeout_s` only after fixing the radio link |
| Large drift on one headset | press SYNC ALL. Persistent drift: the headset cannot decode the video in real time (resolution/bit-rate too high for its decoder, or Theora on CPU), or it is overheating |
| Large drift on all headsets | server CPU overloaded or Wi-Fi saturated (downloads during the show). Prefetch content before shows; check `latency_ms` on the tiles |
| Platform ERROR | read the tile's errors (e.g. `link timeout`, `FAULT`); see [../TROUBLESHOOTING.md](../TROUBLESHOOTING.md). Never restart a faulted platform with guests aboard before a technician check |

## Programmes and show control

| Symptom | Cause / fix |
|---|---|
| Publish refused | open the validation report; fix every **fail**. Most common: `motion_video_match` (the motion file was made from another video file — regenerate it from the uploaded file), `motion_programme_id` (generated with another `--programme-id`), `motion_duration`, `player_support` (the video must be `.mp4` or `.ogv`) |
| Upload refused 415 | unsupported extension: video `.mp4/.m4v/.mov/.ogv`, motion `.motion` |
| Upload refused 413 | file larger than `content.max_upload_mb` |
| Upload refused 422 | the file is not a readable MP4/Ogg Theora (no video track, truncated) or not a valid `.motion` file |
| PLAY stays "preparing x/40 ready" | some devices are still downloading (large video, slow Wi-Fi) or failed. Tiles show PREPARING/ERROR. After `prepare_timeout_s` the show starts with the ready devices (`start_policy = "ready_devices"`); late devices join in sync |
| PLAY refused "no device became ready" | no connected device could prepare the programme: check device errors (storage full, unsupported format) |
| PAUSE/RESUME refused | not possible in the current state (e.g. RESUME while playing), or a programme switch is in progress — wait until PLAYING |
| Programme does not appear as a button | it is not published |
| Unpublish/delete refused (409) | the programme is playing; STOP first |

## Collecting information for support

```bash
sudo journalctl -u fivedx-server --since "2 hours ago" > fivedx-server.log
curl -s -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:8080/api/v1/audit?limit=500" > audit.json
curl -s -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8080/api/v1/devices > devices.json
curl -s -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8080/api/v1/system > system.json
```
