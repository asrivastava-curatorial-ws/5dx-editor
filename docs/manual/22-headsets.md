# 5Dx Player: headsets and screens

The picture comes from a second program, 5Dx Player. It runs in Meta Quest and Pico headsets, and on Windows and Linux computers for a screen, a projector, a dome or a PC headset.

- __Alone__ it plays your own films: flat, 180° or 360°, in 2D or 3D, from ordinary MP4 files. It needs no theatre, no account and no Internet.
- __In a theatre__ it gets its films over the network and plays them in step with the platforms, the effects and all other players.

## Get it

The Player is in the folder `player/` of the project. A workflow on GitHub builds it; the results are on the *Releases* page under a tag that begins with `player-v`.

| For | Take | Then |
|---|---|---|
| Windows | `5Dx-Player-6.0.0-windows-x86_64.zip` | unpack it and start `5Dx Player.exe`. If Windows warns: *More info*, *Run anyway* |
| Linux | `5Dx-Player-6.0.0-linux-x86_64.tar.gz` | unpack it and start `./5dx-player.x86_64` |
| a headset on such a computer | the same folder | start SteamVR or Meta Quest Link first, then `5Dx Player - PC VR.bat` (Linux: `5dx-player-pcvr.sh`) |
| Meta Quest 3, 2 | `5Dx-Player-6.0.0-quest.apk` | below |
| Pico 4 | `5Dx-Player-6.0.0-pico.apk` | below |

Keep the unpacked folder together: the program in its folder `ffmpeg` decodes the films.

### Put it on a headset, once

1. Switch on the headset's developer mode: for a Quest in the Meta Horizon app on the phone (with a free developer account), for a Pico by tapping *Software version* seven times.
2. Connect it to the computer with its cable, put it on, and allow *USB debugging*.
3. On the computer:

```bash
sudo apt install -y adb
adb install -r ~/Downloads/5Dx-Player-6.0.0-quest.apk
```

It is then among the headset's apps; on a Quest under *Unknown sources*.

If `adb` says `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, an earlier build with another key is still there. Remove it with `adb uninstall org.fivedx.player`, then install again.

## Watch your own films

![The first page: the films of this device](images/player-films.jpg)

| | |
|---|---|
| ① | *Films*: this page |
| ② | *Theatre*: join one, or leave it |
| ③ | *Settings* |
| ④ | Whether this player belongs to a theatre, and stands in contact with it |
| ⑤ | **Add a folder…** All films in it are listed from then on, also those that come later |
| ⑥ | **Open a film…** (`Ctrl+O`). It plays, and stays in the list. You can also drop films or folders on the window |
| ⑦ | A film. A click plays it |
| ⑧ | How the film is stored, as far as the player knows |
| ⑨ | More: play it from the start, let it play when the player starts, take it out of the list |

__Films for a headset__ go into the headset's own folder *Movies* or *Download*. Connect the cable, allow access in the headset, and it appears on the computer like a USB stick. Then press **Look again** in the headset. The first time the player asks whether it may see them: **Allow**.

### While a film plays

![The controls](images/player-controls.jpg)

| | |
|---|---|
| ① | Back to the list. The player remembers where you were |
| ② | How this film is stored: next section |
| ③ | The time line. Drag it, or click a place |
| ④ | The sound: off and on, and how loud |
| ⑤ | From the start |
| ⑥ ⑧ | Ten seconds back, ten seconds on |
| ⑦ | Play, hold |
| ⑨ | Again and again |
| ⑩ | Look straight ahead again |
| ⑪ | Full screen, or a window |

The controls vanish while the film runs. Move the mouse and they are back.

### If the picture is doubled or bent

A film for VR holds a whole sphere, a half one, or two pictures for the two eyes in one frame. Many files do not say which. The player looks into the file, then at its name, then at the shape of the picture, and is mostly right. If not, press ② or `F` and choose:

<div class="beside wide">

![](images/player-layout.jpg)

| | |
|---|---|
| ① | The nine ways to store a film. The change is seen at once |
| ② | If near things look far away, left and right are the wrong way round |
| ③ | Let the player guess again |

</div>

The choice is remembered for that film. With a name such as `Reef_360_TB.mp4` or `Coaster 180 SBS.mp4` every player gets it right at once: `360` or `180`; `SBS` for side by side, `TB` or `OU` for one above the other.

### In the headset

<div class="duo">

![The same pages stand in front of you](images/player-headset.jpg)

![A film, and its controls](images/player-headset-film.jpg)

</div>

The pages stand in front of you like a large tablet. Point at something with a controller and pull the trigger. Without controllers, use a hand: point, and pinch thumb and first finger.

| You want to | Mouse and keyboard | Headset |
|---|---|---|
| see the controls | move the mouse | pull the trigger beside them; `B` or `Y` |
| hold, go on | click the picture; `Space` | `A` or `X` |
| go ten seconds back, on | `←` `→`; a minute with `Shift` | the thumbstick to the side |
| change the sound | `↑` `↓`; `M` is mute | the thumbstick up, down |
| look around in a 180° or 360° film | drag the picture; `+` `−` or the wheel to go nearer | turn your head |
| look straight ahead again | `0` | hold the Meta or Pico button |
| make a flat film larger, smaller | `F11`, a double click | **+** and **−** in the controls |
| play again and again | `L` | the button in the controls |
| say how the film is stored | `F` | the button in the controls |
| go back | `Esc` | **Films** in the controls |
| see what the player does | `F3` | hold both grips for three seconds |

### Settings

![](images/player-settings.jpg)

| | |
|---|---|
| **Again and again** | A film starts over at its end |
| **Go on where I stopped** | A film that was left in the middle goes on there |
| **When the player starts, it shows** | The list, or a film you chose with ⑨ on its card |
| **Visitors can only watch** | With such a film only: see [an exhibition](#one-film-for-an-exhibition) |
| **Films in full screen** | Every film fills the screen at once |
| **Start in the headset** | The player starts again, in the headset of this computer. SteamVR, Meta Quest Link or Monado has to run already |
| **Largest picture** | *Automatic* keeps the film's own size, and makes it smaller only if the computer cannot keep up |
| **The graphics card decodes** | *Automatic* uses it for very large films only. Try *Always* if a film jerks |
| *Folders* | Where the list looks. The cross takes a folder out again |

In a headset there are **Pause when the headset is taken off**, and the width and the distance of the screen for flat films instead of the ones for a computer.

## Join a theatre

The theatre runs ([chapter 9](09-theatre.md)), and the player is in the same network.

1. In the player open *Theatre*. After a moment it lists the theatres it has found. Press **Join**. If it finds none, type the address that stands on the Editor's *Theatre* page.
2. The player shows four digits.
3. The Editor shows the same four digits on its *Theatre* page. Press **Let it in**.

<div class="duo">

![In the player: join …](images/player-join.jpg)

![… and wait to be let in](images/player-code.jpg)

</div>

![In the Editor, at the top of the page Theatre](images/join-card.jpg)

Compare the digits ①. The name ② is the first free one; you can choose another. **Let it in** ③, or **Refuse** ④.

The player keeps this. When it is switched on tomorrow, it connects by itself. **Leave the theatre** on the same page ends it.

### What happens then

1. The player appears under *Devices* as *Connected*.
2. It fetches every film of the theatre by itself and keeps it. You never copy films.
3. **Play** starts all players, platforms and effects together. The show appears on the player by itself, whatever is open there. It runs from the player's own copy; if the network fails, it goes on.
4. Between shows visitors see one dim line. Hold `Esc`, or the menu button in a headset, for a second to open the player's pages.

### Many players at once

Setup files do the same without touching the players one by one. On the *Theatre* page set **VR players**, press **Setup files for the players…**, check the address, press **Write them**. The files `VR-01.json`, `VR-02.json` … are then in `5Dx/theatre/players`; every player gets its own.

- __A computer:__ copy the file into the player's folder and call it `config.json`.
- __A headset__, connected by its cable:

```bash
cd ~/5dx-editor/player                          # the player's folder in the project
tools/provision_headset.sh -f ~/5Dx/theatre/players/VR-01.json \
    -a ~/Downloads/5Dx-Player-6.0.0-quest.apk
```

## One film for an exhibition

A headset or a screen that shows one film to every visitor, and nothing else. No theatre is needed.

1. Put the film on the device and look at it once, so that it is stored the right way.
2. Press the three dots ⑨ on its card, then **Play it when the player starts**.
3. In *Settings* switch on **Visitors can only watch**, and on a computer **Films in full screen**.
4. Start the player again. The film runs, again and again; it cannot be held, left or changed. Visitors can look around.

In a headset the film waits when it is taken off, and begins anew for the next visitor. To come back to the pages, hold `Esc` or the menu button for five seconds.

> [!TIP]
> Let the computer start the player by itself: on Windows a shortcut in the folder that `Win+R`, `shell:startup` opens; on Ubuntu the program *Startup Applications*. Headsets for business have a kiosk mode that does the same.

## A dome

Start the player with `"5Dx Player.exe" -- --mode=dome`, or write `"mode": "dome"` into its `config.json`. A 180° or 360° film becomes the round picture a dome projector needs. The arrow keys turn it, `Page Up` and `Page Down` tilt it, `+` and `−` change its angle. `F3` shows the numbers; `player/CONFIGURATION.md` says where to write them down.

## What it plays

| | Computer | Headset |
|---|---|---|
| Files | MP4, MOV, MKV, WebM, AVI, TS and more | MP4, MOV, MKV, WebM, TS |
| H.264 | yes | yes, up to 4096 × 2048 |
| H.265 | yes | yes; for larger pictures, on a Quest 3 up to 8192 × 4096 |
| AV1 | yes | Quest 3 only |
| Ogg Theora (`.ogv`) | yes | yes, on the processor: small pictures only |

For a theatre use MP4: it takes `mp4`, `m4v`, `mov` and `ogv`. These two commands make a film that every player plays:

```bash
# up to 4096 x 2048
ffmpeg -i film.mov -c:v libx264 -crf 18 -pix_fmt yuv420p -g 60 -c:a aac -b:a 192k film.mp4
# larger, for 180 and 360 degrees in 3D
ffmpeg -i film.mov -c:v libx265 -crf 20 -pix_fmt yuv420p -tag:v hvc1 \
       -g 60 -c:a aac -b:a 192k film.mp4
```

> [!NOTE]
> Convert a film before you analyse it in the Editor. The motion file belongs to exactly one file.

## The network

- The computer of the theatre keeps the same address, by cable.
- An access point of its own for the headsets, 5 GHz, without *client isolation* and without a login page.
- The computer's firewall lets the players in: `sudo ufw allow 8080/tcp`, `sudo ufw allow 47830/udp` for finding the theatre, and `sudo ufw allow 47020/tcp` for an interactive show. Windows asks by itself: allow private networks.
