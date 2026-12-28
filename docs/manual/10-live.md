# Show: Live

A running game or flight simulator sends what the vehicle does, and the platform, the fans and the shakers follow within a few hundredths of a second. No file is made beforehand.

*Show ▸ Live*

![Before the show: the source on the left, nothing running on the right](images/live-form.jpg)

| | |
|---|---|
| ① | **Run**: the show itself |
| ② | **Watch what it sends**: shows the game's values in words. Nothing moves |
| ③ | **Check the settings**: whether the settings make sense, before anything starts |
| ④ | **Games and sources**: what is supported, and what to switch on in each game |
| ⑤ | **More**: the made-up drive, programmes from recordings, delay of a picture, sound inputs, a sender for your own game |
| ⑥ | **Settings file…** opens `live.toml` as text: every setting there is |
| ⑦ | **In a window of its own…** runs a settings file in a window for a second screen, or with the game's picture in it |
| ⑧ | **Demonstration**: a made-up drive on a simulated platform |
| ⑨ | A settings file, if you have one. Fields below it go before what the file says |
| ⑩ | The game. A note tells you what to switch on in it |
| ⑪ | The port. Empty is the usual one of that game |
| ⑫ | The address of the game's computer or console. Only Assetto Corsa and Gran Turismo 7 need it |
| ⑬ | Strength, 0 to 2. Begin with 0.3 |
| ⑭ | The platform to move. The Editor's platform is filled in |
| ⑮ | **Simulated platform**: leaves every device out of it |
| ⑯ | **Start** (`Ctrl+Enter`) |
| ⑰ | The same as a command, to copy |

## The show

![A live show with the telemetry of Forza](images/live.jpg)

| | |
|---|---|
| ① | How it stands, and the source |
| ② | How old the newest value is |
| ③ ④ | Speed and engine |
| ⑤ | How often the game sends. 60 a second is good |
| ⑥ | How much of the motion is shown: 0 % while held or paused, 100 % when it runs |
| ⑦ | What the seat should feel, in words |
| ⑧ ⑨ | The platform and its six axes |
| ⑩ | The effects of this moment |
| ⑪ | Every platform. A fault is shown in red, with its reason |
| ⑫ | **Hold** (`Space`): gently to the middle, and wait. Press again to go on |
| ⑬ | Weaker and stronger |
| ⑭ | **Record** (`R`): a programme can be made of it later |
| ⑮ | **End the show**: to rest, then stop |
| ⑯ | **Show** has the instruments, **Output** what it says as text |

After a fault of a board **Go on after a fault** appears. Look first whether everybody is clear.

| The state says | Meaning |
|---|---|
| *Running* | follows the game |
| *Resuming* | fades in, over two and a half seconds |
| *Held by the operator* | you pressed **Hold** |
| *Source stalled* | no fresh values for a quarter of a second: everything fades to rest by itself |
| *Source paused* | a menu, a replay or a pause in the game |

## The first time with a game

1. Press **Games and sources** and do in the game what it says. The game must send to the address of this computer.
2. Choose **Watch what it sends**, the game under **Source**, and **Start**. Drive. Compare what you do with what it says:

| Do this in the game | It must say | If it says the opposite, write under *Directions* |
|---|---|---|
| accelerate hard | *speeding up* | `surge=-1` |
| a long left bend | *pushed left (left turn)* and *nose turning left* | `sway=-1`, `yaw=-1` |
| drive over a crest | *lifted*, then *pressed into the seat* | `heave=-1` |
| brake so that the nose dips | *nose going down* | `pitch=-1` |
| a right bend in a soft car | *rolling right* | `roll=-1` |

3. **Run** with **Simulated platform** on. Watch the platform in the picture.
4. **Run** on the real platform with strength 0.3, nobody on it.
5. Only then raise the strength, and only then let somebody sit on it.

The directions are checked once for each game, because most makers do not publish them. They are under **More settings**, in the field **Directions**.

> [!WARNING]
> Switch the theatre off before a live show on the same platform: a board has one master.

## Games

| Source | Games | Usual port |
|---|---|---|
| Forza | Forza Motorsport (2023), 7, Horizon 4, 5, 6 | 5300 |
| F1 | F1 23, 24, 25 | 20777 |
| Codemasters | DiRT Rally 1 and 2, DiRT 4, GRID (2019) | 20777 |
| Project CARS 2 | Project CARS 2 and 3, Automobilista 2 | 5606 |
| Assetto Corsa | the first one, not Competizione | 9997 |
| OutSim | Live for Speed | 4123 |
| BeamNG | BeamNG.drive | 4444 |
| X-Plane | X-Plane 10, 11, 12 | 49005 |
| FlightGear | FlightGear | 47011 |
| Gran Turismo 7 | experimental | 33740 |
| Open live format | your own Unity, Unreal or Godot experience | 47010 |

**More ▸ Sender for your own game** writes a small program for Godot, Unity or Python that sends the open format, and the protocol file for FlightGear.

## No telemetry? A picture or sound

- **Screen, capture card or video stream**: the movement is worked out from the moving picture. It is rougher and later than telemetry. The settings are in the settings file, and a window shows the picture a third of a second late, in step with the platform.
- **Sound only**: the low tones go to the shakers, sudden thumps become small jolts.

Grabbing the screen works in an X11 session, not in Wayland. `docs/LIVE.md` explains both in detail.

## From a recording to a programme

1. Press **Record** during the show, or give a file under **More settings ▸ Record to**. The result ends in `.5dlive`.
2. Make a film of the same session with a screen recorder, if the programme is for the theatre.
3. On *Edit ▸ Motion* choose the platform, on *Edit ▸ Video* the programme number.
4. Open the `.5dlive` file. The Editor asks for the film, finds the place where it begins, and makes the programme.
5. Change the effects, check, export.

Without a film the programme can be looked at and tried, but the theatre does not take it: there every programme belongs to a film.
