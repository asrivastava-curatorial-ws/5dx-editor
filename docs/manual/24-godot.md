# Make a game with Godot
<!-- part: Develop -->

A game made with Godot 4 can move every seat by itself, hear the riders' buttons, ask them questions and let it rain. A plug-in connects it to the interactive show. You write the game; the show looks after platforms, limits and devices.

<!-- svg: images/godot.svg -->

> [!NOTE]
> The plug-in is written for Godot 4.3 and newer. Its scripts, and the game in this chapter, were checked against Godot's own class reference, and the show's side was tested with a program that speaks as the plug-in does. They have not been run in Godot yet. If something is refused, send the red line from Godot's *Output*.

## Set it up: ten minutes

You need [Godot 4](https://godotengine.org), and an empty project in it.

### The show

1. *Show ▸ Interactive*, **Settings file…**: a complete example is there, with the seats `A1` and `A2`. **Run…** saves it, for example as `play.toml`.
2. Switch **Simulated platform** on, press **Start**. The session is in the *Lobby* and waits.

### The plug-in

3. In the Editor: *Show ▸ Interactive*, **Plug-in for a Godot game**. Choose the folder of your project, the one with `project.godot`. **Run**.
4. In Godot: *Project ▸ Project Settings ▸ Plugins*, switch **5Dx** on. From now on every script of the game knows the name `FiveDx`.
5. Does the show run on another computer? *Project Settings ▸ General*, switch *Advanced Settings* on, then *Fivedx ▸ Url*: `ws://192.168.10.2:47020/ws`. For the same computer nothing has to be changed.

### Does it work?

6. Make a new scene with a *Control* node as its root, attach the script `addons/fivedx/example/fivedx_example.gd`, and press `F6`.
7. It lists the seats. `Enter` starts the session, `H` sends "seat A1 was hit", `J` moves the seat directly, `Q` asks a question. In the Editor you see the platform move and the points change.

## A whole game: meteor run

One rider flies through a field of meteors. The seat leans into the bends, a hit pushes it back, and the show counts the points.

1. New scene, root *Node3D*. Copy the file `meteor_run.gd` into the project and attach it to the root. It is in `/opt/5dx-editor/share/docs/manual/files`; in the source under [docs/manual/files](files/meteor_run.gd).
2. Press `F6`. After the countdown the ship begins to fly. The arrow keys steer.
3. Open the seat page of `A1` on a phone (*Output ▸* **Open seats**): **B** and **C** steer too, **A** shoots.

<!-- code: files/meteor_run.gd -->

What to notice:

- There is no word about platforms in it. `rider` is a node inside the ship: when the ship accelerates, turns or stops, the seat does what fits.
- The game only says `hit`. The jolt and the five points are in the show's blocks, and can be changed there without touching the game.
- Button **A** goes to the show first. A block lets it through at most twice a second and sends `fire` to the game.
- The vote after twenty seconds comes from the blocks too. The game only listens for its result.

## What belongs where

| In the game | In the show's blocks |
|---|---|
| the world, the picture, the sound | how strongly a hit pushes, and for how long |
| when something happens | points and teams |
| where the vehicles fly | how often a button may do something |
| | questions, votes, and what follows from them |

The people at the venue can then tune the show, and the developer is not needed for it.

## Move a seat with the game

Put a node **FiveDxSeatMotion** inside each vehicle, or inside the rider's seat in it.

| Property | |
|---|---|
| `seat` | the seat it moves, `A1`. Empty: none |
| `rumble` | 0 to 1: rough ground, engine, turbulence. Set it from the game |
| `effects` | levels 0 to 1 for this seat: `{"wind": 0.5, "rain": 1.0}` |
| `rpm`, `rpm_max` | the engine, as a tone in the shaker |
| `rate_hz` | how often it sends, 50 |

- It works out the forces from the position of the node. Move the vehicle in `_physics_process`; a vehicle that is moved in `_process` makes the seat tremble.
- A vehicle that is put somewhere else at once, after a crash for example, gives one short jolt. The show keeps it inside the limits.
- Seats move only while the session runs. When the game is paused with `get_tree().paused`, they come to rest.
- Directions are right by themselves: Godot's −Z is forward, +X right, +Y up. If you send your own numbers with `FiveDx.motion`, they are the seat's: x forward, y __left__, z up.

## Say something to the show

| Call | What it does |
|---|---|
| `FiveDx.event("hit", "A1")` | something happened; the blocks *When an event arrives* begin. Names: letters, digits, `. _ : -` |
| `FiveDx.react("A1", Vector3(-2, 0, 1), 0.3, {"air": 1.0}, 0.5)` | moves a seat directly: push in m/s² (forward, left, up), seconds, effects, their seconds. `"all"`: everybody |
| `FiveDx.ask("Left or right?", ["Left", "Right"], 8.0, "vote")` | asks in headsets and on phones; `"each"`: everybody for themselves |
| `FiveDx.add_score("A1", 10.0)` | points |
| `FiveDx.set_state("level", 2)` | a value that all pages, games and blocks see |
| `FiveDx.start_session()`, `pause_session()`, `resume_session()`, `end_session()` | the session |
| `FiveDx.button("a", true, "A1")` | a button of your own, a controller for example, as the seat's button |
| `FiveDx.is_running()`, `FiveDx.phase`, `FiveDx.seats`, `FiveDx.seat_info("A1")` | how it stands |

## Hear something from the show

Connect them in `_ready`, as the example does.

| Signal | When |
|---|---|
| `connected(welcome)`, `disconnected(code, reason)` | the connection; it comes back by itself |
| `phase_changed(phase, info)` | `lobby`, `countdown`, `running`, `paused`, `results` |
| `input_received(seat, button, pressed)` | a button at a seat, on a phone or in a headset |
| `event_received(name, seat, info)` | a block *Tell the game* |
| `prompt_opened(prompt)`, `prompt_closed(result)` | a question; `result.winner` is the number of the answer, 0 is the first |
| `seats_changed(seats)`, `score_changed(seat, score, delta)` | names, teams, points |
| `state_changed(key, value)` | a shared value |
| `reaction(info)` | a seat is being moved: shake the camera with it |
| `hub_error(code, message)` | a message was refused, and why |

`addons/fivedx/README.md` in your project has the complete list.

## Several seats

| | How |
|---|---|
| One picture for all, several vehicles | one game; a **FiveDxSeatMotion** with its own `seat` in each vehicle |
| Each rider with a picture of their own | the game runs once for each rider, and is told its seat at the start, as below. Use `FiveDx.seat` in the script in place of a fixed name |
| In headsets | the same, as a VR game made with Godot's OpenXR. For Quest and Pico switch *Internet* on under *Permissions* in the Android export, or it cannot reach the show |
| Inside 5Dx Player | the Player is a Godot project itself, in the folder `player`. Put your scene into it, build it, and set `"extra_scene": "res://my_scene.tscn"` in the player's `config.json` |

```bash
./meteor-run.x86_64 -- --5dx-seat=A2 --5dx-url=ws://192.168.10.2:47020/ws
```

A game that speaks for one seat only can say so with `fivedx/role` = `headset`. It may then send events, buttons and motion of its own seat, but not give points, ask or start the session.

## A simulator without seats and points

One vehicle, and every platform does the same? Then you need neither the plug-in nor an interactive show. *Show ▸ Live ▸ More ▸* **Sender for your own game** writes one small script for Godot, Unity or Python. Attach it to the vehicle, and start a live show with the source *Open live format* ([chapter 10](10-live.md)).

## Test while you build

- __Without platforms:__ **Simulated platform** on. The page shows every seat's movement in words and in numbers.
- __Without riders:__ **Simulated players** press buttons and answer questions.
- __Without the game:__ *More ▸* **Send a message** sends one event by hand; so does the operator's page. **Simulated players** with **Also play the game** plays the game's part.
- __What is wrong:__ connect `refused` and `hub_error` to `print`, and look at the lines on *Output* in the Editor.

| You see | Reason |
|---|---|
| `Identifier "FiveDx" not declared` | the plug-in is not switched on (step 4) |
| *not connected to ws://…* | the show does not run, or the address or the firewall (port 47020) is wrong |
| *there is no seat …* | the name in the game and under `[[play.seats]]` in the settings file are different |
| *slow_down* | more than twenty messages a second. Send an event once, not in every frame. The motion does not count |
| the seat does not move | the session does not run, it is on hold, or `seat` is empty |
| it moves, but hardly | strength in the show (`+`), or `gain` in the settings file |
| nothing follows from an event | no block with this name: *Edit ▸ Interactive* shows what the blocks listen for |

## Other engines and languages

Everything goes over one WebSocket with short JSON messages, so any program can do it. `docs/PLAY_PROTOCOL.md` describes them; `fivedx_play.client` is a ready client for Python:

```python
from fivedx_play.client import PlayClient

with PlayClient("ws://192.168.10.2:47020/ws", role="game") as show:
    show.event("hit", seat="A1")
    show.motion("A1", accel=[1.2, 0.0, 0.0], speed=14.0)
    message = show.recv(timeout=0.1)      # {"type": "input", "button": "a", ...}
```
