from __future__ import annotations

import io
import tarfile
from pathlib import Path

import pytest

from fivedx_server.cli import main
from fivedx_server.config import load_config
from fivedx_server.security import Role, hash_password, verify_password


def _write_cfg(tmp_path: Path) -> Path:
    cfg = tmp_path / "server.toml"
    cfg.write_text(
        f"""
[server]
data_dir = "{tmp_path / "data"}"
port = 9090
[playback]
start_lead_s = 2.5
[content]
stereo_containers = ["ogv"]
"""
    )
    return cfg


def test_config_loading_and_validation(tmp_path: Path) -> None:
    path = _write_cfg(tmp_path)
    cfg = load_config(path)
    assert cfg.server.port == 9090 and cfg.playback.start_lead_s == 2.5
    bad = tmp_path / "bad.toml"
    bad.write_text("[server]\nprot = 1\n")
    with pytest.raises(ValueError, match="unknown configuration key"):
        load_config(bad)
    bad.write_text("[playback]\nstart_policy = 'whatever'\n")
    with pytest.raises(ValueError):
        load_config(bad)


def test_password_hashing() -> None:
    stored = hash_password("correct horse")
    assert verify_password("correct horse", stored) and not verify_password("wrong", stored)
    with pytest.raises(ValueError):
        hash_password("short")
    assert Role.parse("operator") == Role.OPERATOR and Role.ADMIN > Role.TECHNICIAN


def test_cli_init_users_keys_backup_restore(tmp_path: Path, capsys, monkeypatch) -> None:
    cfg = str(_write_cfg(tmp_path))
    assert main(["-c", cfg, "init"]) == 0
    assert (tmp_path / "data" / "initial-admin-password.txt").exists()
    monkeypatch.setattr("sys.stdin", io.StringIO("operator-pass-1\n"))
    assert main(["-c", cfg, "user", "add", "op", "--role", "OPERATOR", "--password-stdin"]) == 0
    capsys.readouterr()
    assert main(["-c", cfg, "user", "list"]) == 0
    out = capsys.readouterr().out
    assert "op" in out and "OPERATOR" in out and "admin" in out
    assert main(["-c", cfg, "device-key", "VR-01", "PLATFORM-01"]) == 0
    keys = capsys.readouterr().out.strip().splitlines()
    assert keys[0].startswith("VR-01\t") and len(keys[0].split("\t")[1]) == 40
    assert keys[0].split("\t")[1] != keys[1].split("\t")[1]

    archive = tmp_path / "backup.tar.gz"
    assert main(["-c", cfg, "backup", "-o", str(archive)]) == 0
    with tarfile.open(archive) as tar:
        names = tar.getnames()
    assert {"fivedx.sqlite3", "secret.key", "backup-manifest.json"} <= set(names)

    # restore refuses to overwrite without --force, then restores into a fresh directory
    with pytest.raises(SystemExit, match="--force"):
        main(["-c", cfg, "restore", str(archive)])
    fresh = tmp_path / "fresh.toml"
    fresh.write_text(f'[server]\ndata_dir = "{tmp_path / "restored"}"\n')
    assert main(["-c", str(fresh), "restore", str(archive)]) == 0
    assert (tmp_path / "restored" / "secret.key").read_text() == (tmp_path / "data" / "secret.key").read_text()
    capsys.readouterr()
    assert main(["-c", str(fresh), "user", "list"]) == 0
    assert "op" in capsys.readouterr().out


def test_schema_command(tmp_path: Path) -> None:
    out = tmp_path / "schema.json"
    assert main(["schema", "-o", str(out)]) == 0
    assert '"5dx/1"' in out.read_text()
