# Edit: blocks and wires

An interactive show has rules: "when a seat is hit, push it back and take five points". You draw them as blocks with wires between them. No programming is needed.

This is the page *Edit ▸ Interactive* (`Ctrl+Shift+I`). Running the show is another page: *Show ▸ Interactive* ([chapter 11](11-interactive.md)).

![The rules of the example show](images/blocks.jpg)

| | |
|---|---|
| ① | Undo and redo; then new, open, save as |
| ② | **Run**: check this show, run it, try it with simulated players, connect a game, see the file as text |
| ③ | **Save** writes the blocks into the show's file, `play.toml`. Everything else in that file stays as it is |
| ④ | The kinds of blocks. Double-click one to add it |
| ⑤ | **Tidy** puts the blocks in columns, in the order things happen |
| ⑥ | **Show all** brings every block into the picture |
| ⑦ | Removes what is selected, as `Del` does |
| ⑧ | The drawing. Drag blocks to move them; the wheel zooms |
| ⑨ | Notes: what is missing or looks odd. A click on one shows its block |
| ⑩ | The rules in words. Read them once before a show |
| ⑪ | The settings of the selected block, and where its wires go |

## How it works

A *When* block starts a signal, *If* blocks let it pass or not, *Do* blocks act. A signal knows which seat it is about.

1. Double-click a block in the list.
2. Pull a wire from the dot on its right side to the next block. Or choose the next block under **Then** in the settings.
3. Set it up on the right.
4. **Save**, then **Run ▸ Check this show**.

| *When* | |
|---|---|
| **When an event arrives** | the game sends a word: `hit` |
| **When a button is pressed** | on the seat, on a phone or on a controller |
| **When the session changes** | begins, pauses, ends |
| **At a time** | once, at this second of the session or of the film |
| **Every so often** | again and again |
| **When a score is reached** | by a seat or a team |
| **When a shared value changes** | something everybody sees was set |

| *If* | |
|---|---|
| **Only if** | one seat, one team, a range of values, one answer |
| **By chance** | in so many percent of the cases |
| **Not too often** | at most once in this time |
| **Every n-th time** | the third hit, the tenth press |
| **Wait** | passes it on later |
| **All together** | when enough seats did it within the time |

| *Do* | |
|---|---|
| **Give points** | with a minus sign: take them |
| **Move and effects** | a push and a turn of the seat, and effects for a moment |
| **Set a shared value** | a text or a number for everybody |
| **Tell the game** | sends the game a word |
| **Ask** | a question with two to four answers, with one wire for each answer |
| **Film** | pauses, goes on, stops, or starts another programme |
| **Session** | ends, pauses or goes on |

*Only if*, *By chance*, *Not too often* and *All together* have two outputs: **then** when it passes, **else** when it does not.

## Whom it is about

| **For** | |
|---|---|
| `seat` | the seat of this signal |
| `team` | its whole team |
| `others` | everybody else |
| `all` | everybody |

## Two examples

__A button that shakes the neighbours, but not all the time.__ *When a button is pressed* (button `a`) → *Not too often* (5 s, per seat) → *Move and effects* (for `others`, push 0, 0, 1.5 for 0.3 s, effects `vibration = 1`).

__The audience chooses the way.__ *At a time* (60 s) → *Ask* ("Into the cave?", answers *Yes | No*, 15 s, count as `vote`). From output `a` a wire to *Tell the game* with `cave`, from `b` and `none` a wire to *Tell the game* with `road`.

> [!NOTE]
> A push is a request, not a position. It passes the limits of the platform like everything else, and a circle of wires must contain a block that takes time. A crowd that finds the button that shakes the seat will press it: put **Not too often** behind every button.
