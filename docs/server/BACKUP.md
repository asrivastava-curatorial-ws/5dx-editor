> The Control Server is part of 5Dx Editor: `5dx-server ...` and `5dx server ...` are the same command.
> Started from the Editor's Control Server window or with `5dx theatre up`, its configuration is `server.toml`
> in the theatre's folder and its data are in `server-data/` there ([../CONTROL_SERVER.md](../CONTROL_SERVER.md)).
> The examples below are those of a server PC that runs it as a service (§5 there): configuration
> `/etc/fivedx/server.toml`, data in `/var/lib/fivedx`, user `fivedx`, unit `fivedx-server`.

# Control Server — Backup and Restore

## What must be backed up

| Item | Why |
|---|---|
| `fivedx.sqlite3` | users, programmes, device registry, audit log |
| `secret.key` | **all device keys are derived from it** — without it every headset and platform must be re-provisioned |
| `show_state.json` | last show timeline |
| `content/videos`, `content/motions` | programme media (large; can be re-uploaded from the production archive if you skip them) |
| `/etc/fivedx/server.toml` | configuration |

A backup archive (`.tar.gz`) contains `backup-manifest.json` (product, version, date, whether
content is included), a consistent snapshot of the database made with SQLite's online-backup API
(safe while the server runs and while shows play), `secret.key`, `show_state.json`, the
configuration and, unless `--no-content`, the content files.

Backups contain the master secret: store them like keys (root-only, encrypted media off site).

## Taking backups

```bash
S="sudo -u fivedx /opt/fivedx/venv/bin/5dx-server -c /etc/fivedx/server.toml"
sudo install -d -m 0700 -o fivedx -g fivedx /var/backups/fivedx
$S backup -o /var/backups/fivedx/fivedx-backup-$(date +%Y%m%d-%H%M%S).tar.gz                # full backup
$S backup --no-content -o /var/backups/fivedx/fivedx-backup-$(date +%Y%m%d-%H%M%S).tar.gz   # without videos / motion files
```

Without `-o` the archive is written to the current folder as `fivedx-backup-YYYYmmdd-HHMMSS.tar.gz`.
Old archives are not removed: delete them yourself, or with a line like
`ls -1t /var/backups/fivedx/fivedx-backup-*.tar.gz | tail -n +15 | xargs -r rm --` (keeps the newest 14).
For a theatre in a folder: `5dx server -c ~/5Dx/theatre/server.toml backup`.

### Daily backup with a systemd timer

```bash
sudo tee /etc/systemd/system/fivedx-backup.service >/dev/null <<'EOF'
[Unit]
Description=5Dx Control Server backup
[Service]
Type=oneshot
User=fivedx
WorkingDirectory=/var/backups/fivedx
ExecStart=/opt/fivedx/venv/bin/5dx-server -c /etc/fivedx/server.toml backup --no-content
EOF
sudo tee /etc/systemd/system/fivedx-backup.timer >/dev/null <<'EOF'
[Unit]
Description=Daily 5Dx backup
[Timer]
OnCalendar=*-*-* 03:30:00
Persistent=true
[Install]
WantedBy=timers.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now fivedx-backup.timer
```

(Make a full backup with content after every programme change.)

### Off-site copy

```bash
sudo rsync -a /var/backups/fivedx/ backup-user@nas.local:/backups/fivedx/
# or to a USB disk
sudo rsync -a /var/backups/fivedx/ /media/usb-backup/fivedx/
```

## Restoring

```bash
sudo systemctl stop fivedx-server                                           # restoring during a show stops the show
sudo mv /var/lib/fivedx /var/backups/fivedx/pre-restore-$(date +%Y%m%d-%H%M%S)  # nothing is deleted
sudo install -d -m 0750 -o fivedx -g fivedx /var/lib/fivedx
sudo -u fivedx /opt/fivedx/venv/bin/5dx-server -c /etc/fivedx/server.toml restore /var/backups/fivedx/fivedx-backup-20261102-033000.tar.gz
sudo systemctl start fivedx-server && curl -s http://127.0.0.1:8080/api/v1/health
```

`restore` checks that the file is a 5Dx backup and refuses a data directory that already holds
a database (`--force` replaces it).

The configuration in the archive (`config/server.toml`) is not restored: `/etc/fivedx/server.toml`
stays as it is. Compare and copy it by hand if needed:

```bash
tar -xzf fivedx-backup-20261102-033000.tar.gz -O config/server.toml | diff - /etc/fivedx/server.toml
```

For a theatre in a folder (`5dx theatre down` first):

```bash
5dx server -c ~/5Dx/theatre/server.toml restore --force fivedx-backup-20261102-033000.tar.gz
```

## Disaster recovery (new server hardware)

1. Install the same version of 5Dx Editor on the new host ([../CONTROL_SERVER.md](../CONTROL_SERVER.md) §5)
   with the same IP address (or update every device's `server_url`).
2. Restore the latest full backup as above.
3. If the backup had no content: re-upload the programme videos and motion files (same files ⇒ same
   checksums ⇒ programmes stay valid), validate and publish.
4. Devices reconnect with their existing keys (restored `secret.key`).

## Test your backups

At least once per season: restore the latest backup on a spare machine or a VM, sign in, check the
programme list, `GET /api/v1/health`, and that a device key printed there matches a headset's
configuration.
