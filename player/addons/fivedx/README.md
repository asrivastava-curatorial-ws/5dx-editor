# 5Dx - Godot 4 add-on

Connects a Godot 4 game to the interactive hub of **5Dx Editor** (`5dx play run`):
events and scores, questions, the seats' buttons, and every seat's own motion and effects.

Written for Godot 4.3 or newer. It was checked for syntax (gdtoolkit); it has **not been run in
Godot** by its author - please report what does not work.

## Set-up

1. This folder belongs at `addons/fivedx` in your project
   (`5dx play addon -o MY_PROJECT` writes it there).
2. *Project > Project Settings > Plugins*: switch on **5Dx**. It adds the autoload `FiveDx`.
3. *Project Settings > General > Fivedx*: set `url` to the hub, e.g.
   `ws://192.168.10.2:47020/ws` (the address `5dx play run` prints as "game"). Or start the game
   with `-- --5dx-url=ws://192.168.10.2:47020/ws`.
4. Try it: attach `example/fivedx_example.gd` to an empty `Control` node and run the scene.

## The game's side in a few lines

```gdscript
func _ready() -> void:
    FiveDx.input_received.connect(_on_button)        # a seat's buttons (board, phone, headset)
    FiveDx.phase_changed.connect(_on_phase)          # lobby, countdown, running, paused, results
    FiveDx.event_received.connect(_on_event)         # events the hub's blocks send ("tell the game")

func _on_player_hit(seat: String) -> void:
    FiveDx.event("hit", seat)                        # the blocks decide: points, a jolt, effects ...

func _on_button(seat: String, button: String, pressed: bool) -> void:
    if button == "a" and pressed:
        fire(seat)
```

| Call | What it does |
|---|---|
| `FiveDx.event(name, seat = "", value = 0.0)` | something happened; the hub's logic blocks react |
| `FiveDx.react(seat, push, seconds, effects, effect_seconds, turn)` | moves a seat directly (`"all"`: every seat and the room) |
| `FiveDx.motion(seat, telemetry)` | a seat's telemetry by hand; the node `FiveDxSeatMotion` does it for a moving node |
| `FiveDx.ask(text, choices, seconds, mode, seat, correct, points)` | a question in the headsets and on the phones |
| `FiveDx.set_state(key, value)` | a value everybody sees |
| `FiveDx.add_score(seat, points)` | points |
| `FiveDx.start_session()`, `pause_session()`, `resume_session()`, `end_session()` | the session |
| `FiveDx.seats`, `FiveDx.teams`, `FiveDx.state`, `FiveDx.phase`, `FiveDx.prompt` | what the hub last said |

Signals: `connected`, `disconnected`, `refused`, `phase_changed`, `seats_changed`, `score_changed`,
`event_received`, `input_received`, `prompt_opened`, `prompt_closed`, `state_changed`,
`results_received`, `reaction`, `hub_error`, `message_received`.

## A seat that moves with the game

Add a `FiveDxSeatMotion` node as a child of each vehicle (or attach the script to it) and set its
`seat`. It sends what a passenger would feel; the hub makes the platform's motion of it, inside the
platform's own limits. Directions: the theatre uses x forward, y left, z up; the node converts from
Godot's axes.

Nothing a game sends can move a platform beyond its limits: a push is an acceleration that goes
through the Editor's cueing and the platform's limiter. Seats move only while the session runs.

## Roles

`fivedx/role`: `game` (the default: may speak for every seat) or `player` / `headset` with
`fivedx/seat` (speaks for that seat only - a game instance per seat). If the hub has a
`game_key`, put it into `fivedx/key`.

Licence: MIT, as 5Dx Editor.
