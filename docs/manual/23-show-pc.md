# A show PC that runs by itself

In a theatre that opens every day nobody should have to start the Editor. The theatre can start with the computer: platforms, effects and films are then ready before anybody comes.

## One computer: the short way

Make the full show of [chapter 16](16-together.md#the-full-show) work first. Then let the computer do what **Start the theatre** does:

```bash
mkdir -p ~/.config/autostart
tee ~/.config/autostart/5dx-theatre.desktop >/dev/null <<'EOF'
[Desktop Entry]
Type=Application
Name=5Dx theatre
Exec=5dx theatre up
EOF
```

Switch on *Automatic login* for this user in the settings of Ubuntu, and *start after a power loss* in the BIOS. On Windows put a shortcut to `5dx.exe theatre up` into the folder that `Win+R`, `shell:startup` opens.

Start the computer again, press nothing, and open the theatre's web page from another one: every platform must be *Connected* and *Ready*. The Editor finds this theatre when you open it.

To undo it: `rm ~/.config/autostart/5dx-theatre.desktop`.

## Several computers: services

You need this when the platforms are on another computer than the films, or when no user may be logged in. The same program then runs as services of the system.

### The parts

| Service | What it does | Settings |
|---|---|---|
| Control Server | keeps the films, holds the clock, gives the commands | `server.toml` |
| Show service | drives platforms, DMX and shakers | `controller.toml`, the platform profiles, the patch |
| Stream | films for browsers | the folder with the films |

All of them are the program you have already: `5dx server serve`, `5dx controller run`, `5dx stream serve`.

### From trying to every day

1. Make the full show work on one computer. The theatre has then written `server.toml` and `controller.toml` into `5Dx/theatre`: they are your pattern.
2. Install the services. The files for that are in `deploy/systemd`; `INSTALL.md` has every command, section 4 for the show service, `docs/CONTROL_SERVER.md`, section 5, for the server.
3. A show service on another computer needs the address of the server, and a key for each of its platforms: *Theatre ▸ More ▸ Keys for devices…* The patch belongs to the computer that sends to the devices.
4. Start the computers again, press nothing, and look at the theatre's web page.

## Every day

1. *Venue ▸* **Is it ready?…** says *READY*, or what is missing.
2. The emergency stop works.
3. One programme without guests: watch the platforms and the drift.
4. After closing: **Back up…** once a week, to another disk.
