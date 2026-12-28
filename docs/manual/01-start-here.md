# Start here
<!-- part: Begin -->

5Dx Editor works out from a film how a motion platform should move, when the fans should blow and when it should rain. You change what you like on one timeline, and the same program then runs the show.

<!-- svg: images/overview.svg -->

## What it does

Everything is in one window with two halves, chosen at the top.

- *Edit* turns a film into a programme. A programme is one file that ends in `.motion`; it holds the movement, the vibration, the bass and the effects.
- *Show* runs things: a theatre that plays programmes by number, a live show that follows a game, an interactive show with scores and votes, or a film for every browser in the room.

A second program, 5Dx Player, shows the picture: in headsets, on screens, on projectors and in domes. It also plays films of your own without any theatre ([chapter 22](22-headsets.md)).

All the work is done on your computer. No film, picture or sound is sent anywhere, and no network is needed.

> [!WARNING]
> __Before anything real moves__
>
> - A passed check compares numbers. It does not say that a platform is safe for people.
> - The stop is a switch in the power supply of the motors, or an emergency stop. It is never a button in this window.
> - The first run of any platform is without people, without load, and with a hand at that switch.
> - Fog, water, heat, scent and flashing light need a room that is ready for them and people who expect them.
> - No real board, platform, effect device, headset or game has been connected to this version yet ([chapter 27](27-tested.md)). Treat your first run with hardware as the first test there is.

## Install it

### Ubuntu 24.04 and later, Kubuntu, Linux Mint 22, Debian 13

```bash
cd ~/Downloads
sudo apt install ./5dx-editor_6.0.0_amd64.deb      # the ./ is needed
5dx                                                # or "5Dx Editor" in the menu
```

- Any PC with a desktop, four processor cores and 8 GB of memory will do; no graphics card is needed.
- The file has 350 MB and needs 900 MB on the disk. It brings its own Python, the libraries and the two models that recognise rain, fog and fire.
- Arduino and ESP32 boards on a USB cable work at once: no group to join, no new login.
- Projects, motion files and recorded sessions open with a double-click.
- A newer version is installed over it in the same way. `sudo apt remove 5dx-editor` removes the program; your films, your projects, the folder `~/5Dx` and your preferences stay.

> [!NOTE]
> If `5dx` still starts an older version, a link from an earlier installation comes first. `type -a 5dx` lists all of them. The one the earlier test sheet made is removed with `sudo rm /usr/local/bin/5dx`.

### Any other Linux

The AppImage from the project's *Releases* page is one file with everything in it.

```bash
chmod +x 5Dx-Editor-6.0.0-x86_64.AppImage
./5Dx-Editor-6.0.0-x86_64.AppImage
```

### Windows 10 and 11

Run `5Dx-Editor-6.0.0-windows-x64-setup.exe` from the *Releases* page. Windows may warn that the publisher is unknown: choose *More info*, then *Run anyway*. The Windows program is built by a workflow on GitHub and has not been tried on a Windows PC by hand; do the ten minutes below first.

From the source: `INSTALL.md` has the commands. You need Python 3.12 or newer.

## Your first ten minutes

No platform, no board and no headset are needed for any of this.

### See it move: one minute

1. Start *5Dx Editor*. On the first page press **See it move without a game or a video**.
2. A simulated platform drives a made-up lap, again and again. Watch the platform, the six bars beside it and the wind below.
3. Press **Hold**. The platform goes gently to the middle and waits. The same button, now **Go on**, lets it move again.
4. The `−` and `+` buttons make it weaker and stronger.
5. **End the show** brings the platform to rest, then stops.

### Make a programme from a film: five minutes

Take a film of one or two minutes in which the camera moves: a ride, a drive, a drone flight. A film from a tripod gives almost no motion.

1. Press `Ctrl+1` for *Edit*, then **Open a video…** on the *Start* page. You can also drop the file on the window.
2. The *Video* page opens. Look at **Projection** on the right: **Flat** for an ordinary film, **360°** for a full sphere. It is guessed from the shape of the picture, and a flat film that is exactly twice as wide as high is taken for 360°.
3. Press **Analyse the video**. The line at the bottom shows how far it is. A film of 32 seconds took 40 seconds on a small computer with two cores.
4. The *Motion* page opens by itself. Press `Space`: the film, the platform and the timeline run together.
5. Press **Next: effects**. Every coloured block is a cue, every line with dots is a level. Click one: its numbers stand on the right. Drag it, or press `Del` if it does not fit.
6. Press **Next: check**. Green means inside the limits. Orange means that a limit will shorten something; the red marks on the timeline show where.
7. Press **Export .motion…** and save the file beside the film.
8. Press `Ctrl+S` to save the project, so that you can change it later.

### Play it as a theatre does: two minutes

1. Open *Show ▸ Theatre* (`Ctrl+Shift+K`).
2. Under *Motion platforms* press **Add…**. Press **Examples**, choose *Electric ▸ Example electric hexapod*, switch on **No board: simulated actuators**, press **OK**.
3. Press **Start the theatre**. The signs *Server* and *Motion* turn green, and `PLATFORM-01` shows *Connected*.
4. Press **Add a video…**. The film and the `.motion` file you have just exported are filled in. Look at **Picture**: it must be the format you chose in step 2 above. Press **Add**.
5. Press **Play**. After three seconds the platform is *Running*, on the same clock as every headset and screen would be.
6. Press **Stop**, then **Switch off**.

With a real platform only step 2 is different: there you say which board it has ([chapter 19](19-first-platform.md)). Fans, fog and light join when you choose the venue's patch under *Effects* ([chapter 16](16-together.md#the-full-show)).

## Check that it works on this computer

The ten minutes above are the best test. This one takes a minute, in a terminal, and needs no film. Behind each command stands what it must say:

```bash
mkdir -p ~/5dx-test && cd ~/5dx-test
5dx stream test-video --seconds 20 -o test.mp4                  # wrote test.mp4 ...
5dx extract generate test.mp4 --effects suggest --bass          # validation PASSED ...
5dx live run --source demo --simulate --no-sound --seconds 8    # running ... and a speed
```

## Where your files are

| What | Where |
|---|---|
| Your films, projects (`.5dx`) and programmes (`.motion`) | where you save them |
| The theatre: its videos, settings, logs | `~/5Dx/theatre` |
| Your own platforms | `~/5Dx/platforms` |
| The Editor's preferences | `~/.config/5dx/editor.json` |
| Documents, examples and the firmware for the boards | `/opt/5dx-editor/share` |

On Windows the first three are in your user folder (`%USERPROFILE%\5Dx`), the preferences in `%APPDATA%\5Dx`, the documents beside the program. *Preferences ▸ Your folder* puts `5Dx` somewhere else.

A project does not contain the film. It remembers where the film is and its checksum. Keep the two together: a project beside its film still opens after the folder was moved.

## Where to go from here

| You want to | Read |
|---|---|
| make a good programme | chapters [2](02-window.md) to [7](07-check.md), in this order |
| know what to buy, and how to connect it | [18 The hardware](18-hardware.md) |
| move six servos on the table | [19 A first platform](19-first-platform.md) |
| run film, motion and effects together | [16 At the same moment](16-together.md) |
| watch a film in a headset or on a screen, or show one in an exhibition | [22 5Dx Player](22-headsets.md) |
| run the theatre with headsets | [9 Theatre](09-theatre.md), then [22 5Dx Player](22-headsets.md#join-a-theatre) |
| let a racing game move the seat | [10 Live](10-live.md), and [17 how it works](17-live-inside.md) |
| connect fans, fog and light | [13 Venue](13-venue.md), then [21 Effect devices](21-effect-devices.md) |
| ask the audience questions | [8 Blocks and wires](08-blocks.md), then [11 Interactive](11-interactive.md) |
| make a game of your own | [24 Make a game with Godot](24-godot.md) |
| find a button or a command, or help | [28 Reference](28-reference.md), [26 When something does not work](26-trouble.md) |
