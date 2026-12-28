"""Command-line interface: 5dx-server <command>."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sqlite3
import sys
import tarfile
import tempfile
import time
from pathlib import Path

from . import PRODUCT_NAME, __version__
from .config import load_config
from .protocol import PROTOCOL_ID, PROTOCOL_VERSION, protocol_json_schema


def _ctx(args: argparse.Namespace):  # type: ignore[no-untyped-def]
    from .context import build_context

    return build_context(load_config(args.config))


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .app import create_app
    from .logging_setup import setup_logging

    cfg = load_config(args.config)
    setup_logging(cfg.server.log_level, cfg.server.log_format, cfg.server.log_file)
    app = create_app(cfg)
    uvicorn.run(
        app,
        host=args.host or cfg.server.host,
        port=args.port or cfg.server.port,
        log_config=None,
        ws_ping_interval=10,
        ws_ping_timeout=10,
        timeout_graceful_shutdown=5,
    )
    return 0


def _password(args: argparse.Namespace) -> str:
    if args.password_stdin:
        return sys.stdin.readline().rstrip("\n")
    first = getpass.getpass("Password: ")
    if first != getpass.getpass("Repeat password: "):
        raise SystemExit("passwords do not match")
    return first


def cmd_user(args: argparse.Namespace) -> int:
    from sqlalchemy import select

    from .db import SessionToken, User
    from .security import Role, hash_password

    ctx = _ctx(args)
    with ctx.db.session() as s:
        if args.user_cmd == "list":
            for u in s.scalars(select(User).order_by(User.username)):
                print(f"{u.id:4d}  {u.username:24s} {u.role:11s} {'enabled' if u.enabled else 'DISABLED'}")
            return 0
        user = s.scalar(select(User).where(User.username == args.username))
        if args.user_cmd == "add":
            if user is not None:
                raise SystemExit(f"user {args.username} already exists")
            role = Role.parse(args.role)
            s.add(User(username=args.username, password_hash=hash_password(_password(args)), role=role.name))
            print(f"created {args.username} ({role.name})")
            return 0
        if user is None:
            raise SystemExit(f"no such user {args.username}")
        if args.user_cmd == "passwd":
            user.password_hash = hash_password(_password(args))
            s.query(SessionToken).filter(SessionToken.user_id == user.id).delete()
            print("password updated")
        elif args.user_cmd == "role":
            user.role = Role.parse(args.role).name
            print(f"{user.username} is now {user.role}")
        elif args.user_cmd == "disable":
            user.enabled = False
            s.query(SessionToken).filter(SessionToken.user_id == user.id).delete()
            print("disabled")
        elif args.user_cmd == "enable":
            user.enabled = True
            print("enabled")
    return 0


def cmd_device_key(args: argparse.Namespace) -> int:
    from .security import SecretStore

    cfg = load_config(args.config)
    store = SecretStore(cfg.data_path)
    for dev in args.device_ids:
        print(f"{dev}\t{store.device_key(dev)}")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    from .app import ensure_initial_admin

    ctx = _ctx(args)
    path = ensure_initial_admin(ctx)
    print(f"data directory: {ctx.cfg.data_path}")
    print(f"database schema: {ctx.db.schema_version()}")
    if path:
        print(f"initial admin password written to {path}")
    return 0


def cmd_schema(args: argparse.Namespace) -> int:
    text = json.dumps(protocol_json_schema(), indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n")
    else:
        print(text)
    return 0


def cmd_check_config(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    print(f"configuration OK ({cfg.source_path or 'defaults'}); data_dir={cfg.data_path}")
    return 0


def cmd_backup(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    data = cfg.data_path
    db_path = data / "fivedx.sqlite3"
    if not db_path.exists():
        raise SystemExit(f"no database at {db_path}")
    out = Path(args.output or f"fivedx-backup-{time.strftime('%Y%m%d-%H%M%S')}.tar.gz").resolve()
    with tempfile.TemporaryDirectory() as tmp:
        snap = Path(tmp) / "fivedx.sqlite3"
        src = sqlite3.connect(db_path)
        dst = sqlite3.connect(snap)
        with dst:
            src.backup(dst)  # consistent online snapshot, safe while the server runs
        src.close()
        dst.close()
        manifest = {
            "product": PRODUCT_NAME,
            "version": __version__,
            "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "includes_content": not args.no_content,
        }
        (Path(tmp) / "backup-manifest.json").write_text(json.dumps(manifest, indent=2))
        with tarfile.open(out, "w:gz") as tar:
            tar.add(Path(tmp) / "backup-manifest.json", arcname="backup-manifest.json")
            tar.add(snap, arcname="fivedx.sqlite3")
            for name in ("secret.key", "show_state.json"):
                if (data / name).exists():
                    tar.add(data / name, arcname=name)
            if cfg.source_path:
                tar.add(cfg.source_path, arcname="config/server.toml")
            if not args.no_content and (data / "content").exists():
                for sub in ("videos", "motions"):
                    if (data / "content" / sub).exists():
                        tar.add(data / "content" / sub, arcname=f"content/{sub}")
    os.chmod(out, 0o600)
    print(str(out))
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    data = cfg.data_path
    archive = Path(args.archive)
    if (data / "fivedx.sqlite3").exists() and not args.force:
        raise SystemExit(f"{data} already contains a database; stop the server and use --force to overwrite")
    data.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as tar:
        names = tar.getnames()
        if "fivedx.sqlite3" not in names or "backup-manifest.json" not in names:
            raise SystemExit("not a 5Dx backup archive")
        members = [m for m in tar.getmembers() if not m.name.startswith("config/")]
        tar.extractall(data, members=members, filter="data")
    for wal in ("fivedx.sqlite3-wal", "fivedx.sqlite3-shm"):
        (data / wal).unlink(missing_ok=True)
    print(f"restored into {data}; restart the server")
    return 0


def build_parser(prog: str = "5dx-server") -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=prog, description=f"{PRODUCT_NAME} {__version__}")
    p.add_argument("-c", "--config", help="TOML configuration file (or env FIVEDX_CONFIG)")
    p.add_argument("--version", action="version", version=f"{__version__} (protocol {PROTOCOL_ID} {PROTOCOL_VERSION})")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("serve", help="run the control server")
    s.add_argument("--host", help="address to listen on instead of the settings file's")
    s.add_argument("--port", type=int, help="port instead of the settings file's")
    s.set_defaults(func=cmd_serve)

    s = sub.add_parser("init", help="create data directory, database and initial admin")
    s.set_defaults(func=cmd_init)

    u = sub.add_parser("user", help="manage users")
    usub = u.add_subparsers(dest="user_cmd", required=True)
    usub.add_parser("list", help="list the accounts")
    a = usub.add_parser("add", help="add an account")
    a.add_argument("username", help="the account's name")
    a.add_argument("--role", required=True, help="ADMIN | OPERATOR | TECHNICIAN | VIEWER")
    a.add_argument("--password-stdin", action="store_true", help="read the password from the standard input")
    pw = usub.add_parser("passwd", help="give an account a new password")
    pw.add_argument("username", help="the account's name")
    pw.add_argument("--password-stdin", action="store_true", help="read the password from the standard input")
    r = usub.add_parser("role", help="change what an account may do")
    r.add_argument("username", help="the account's name")
    r.add_argument("role", help="ADMIN | OPERATOR | TECHNICIAN | VIEWER")
    for name, text in (("disable", "lock an account"), ("enable", "unlock an account")):
        d = usub.add_parser(name, help=text)
        d.add_argument("username", help="the account's name")
    u.set_defaults(func=cmd_user)

    k = sub.add_parser("device-key", help="print provisioning keys for devices")
    k.add_argument("device_ids", nargs="+", help="device names, e.g. VR-01 PLATFORM-01")
    k.set_defaults(func=cmd_device_key)

    sc = sub.add_parser("schema", help="export the protocol JSON schema")
    sc.add_argument("-o", "--output", help="write it to this file instead of printing it")
    sc.set_defaults(func=cmd_schema)

    cc = sub.add_parser("check-config", help="validate the configuration file")
    cc.set_defaults(func=cmd_check_config)

    b = sub.add_parser("backup", help="online backup (database, secret, content) to .tar.gz")
    b.add_argument("-o", "--output", help="the .tar.gz file to write (default: a name with the date, in the current folder)")
    b.add_argument("--no-content", action="store_true", help="skip video/motion files")
    b.set_defaults(func=cmd_backup)

    rs = sub.add_parser("restore", help="restore a backup archive (server must be stopped)")
    rs.add_argument("archive", help="the backup (.tar.gz)")
    rs.add_argument("--force", action="store_true", help="overwrite the data that is there")
    rs.set_defaults(func=cmd_restore)
    return p


def main(argv: list[str] | None = None, prog: str = "5dx-server") -> int:
    args = build_parser(prog).parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
