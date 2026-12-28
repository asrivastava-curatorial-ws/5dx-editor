# Show: Interactive

Every seat is somebody: it has its own movement, a score, a team, buttons and questions. A game says what happens, or the show runs on blocks alone.

*Show ▸ Interactive*. The rules are made in *Edit ▸ Interactive* ([chapter 8](08-blocks.md)).

![A session with two seats, while a question is open](images/interactive.jpg)

| | |
|---|---|
| ① | How the session stands, and its title |
| ② | Its port, and how many programs and phones are connected |
| ③ | Time of this session, sessions so far, reactions, seats connected |
| ④ | **Start** begins with a countdown |
| ⑤ | **Pause** and **Resume** |
| ⑥ | **End**: the results are shown |
| ⑦ | **Reset**: back to the lobby, scores to zero |
| ⑧ | The seats: team, score, what they feel, whether a phone or headset is connected |
| ⑨ | The question that is open, and how many have answered |
| ⑩ | The platforms |
| ⑪ | What happened last |
| ⑫ | **Hold**: nothing moves until you press it again |
| ⑬ | Weaker and stronger |
| ⑭ | **End the show** |
| ⑮ | To the blocks |
| ⑯ | The show's file as text: seats, teams, limits, film, network |

## Try it alone: five minutes

1. Press **Settings file…**. A complete example is there, with two seats on the Editor's platform. Press **Run…** and save it, for example as `play.toml` in your folder `5Dx`.
2. You are back on *Interactive*. Switch on **Simulated platform** and press **Start** at the bottom left.
3. Press **Simulated players**, switch on **Also play the game**, press **Start**.
4. Choose **Show** at the right, then press **Start** in the session. After a countdown the two players press buttons, are hit and lose points. After twenty seconds they are asked "Which way?".
5. **End** shows the result, **End the show** stops everything.

## Phones, operator, scoreboard

Choose **Output** at the right. Three buttons open the pages in the browser:

| Page | For |
|---|---|
| **Open seats** | a phone or tablet at each seat: name, score, four buttons, questions, and how strongly this rider wants to be moved |
| **Open operator** | you, on a tablet: everything of the page above, a test push for each seat, a question to ask everybody. Its address has a key; do not hand it out |
| **Open scoreboard** | a screen in the room |

<div class="duo phone">

![The page at a seat, on a phone](images/play-seat.jpg)

![The scoreboard](images/play-scoreboard.jpg)

</div>

The devices must be in the same network. If a page does not open, the computer's firewall must let port 47020 through.

## A game made with Godot

**Plug-in for a Godot game** writes the plug-in into the folder of your project. The game then says what happens with one line, and hears the buttons of the seats:

```gdscript
FiveDx.event("hit", "A1")                   # seat A1 was hit; the blocks do the rest
FiveDx.input_received.connect(_on_button)   # a button at a seat or on a phone
```

[Chapter 24](24-godot.md) is about this: from the empty project to a whole game. Other engines do the same over a WebSocket.

## Questions inside a film

The theatre plays the film; the interactive show runs beside it with **Logic only** switched on, and asks. The film can wait for the answer, go on, or change to another programme. The settings file needs the address and an account of the Control Server; `docs/PLAY.md`, section 9, has a complete example.

## The riders' comfort

- Every rider can choose full, gentle or no movement on the seat page, and switch off water or flashing light.
- The operator can do it for them, and can switch a seat off.
- A push has upper limits in the show's file, and the platform's own limits apply as always.
- Nothing moves in the lobby, in the countdown, or while held.
