# The window

One bar at the top, one rail on the left, and the page you are working on. The numbers are the same on every page.

![The Effects page. Every page of the Editor is built in this way.](images/window.jpg)

| | | |
|---|---|---|
| ① | What is open | The name of the film, project or motion file. *changed* means: not saved yet |
| ② | **Edit**, **Show** | The two halves of the program: `Ctrl+1` and `Ctrl+2` |
| ③ | **Find anything** | `Ctrl+K`. Type a few letters of what you want |
| ④ | All functions | Everything the program can do, with a form for each ([chapter 15](15-functions.md)) |
| ⑤ | Help | `F1`. How to make a programme, the keys, and *About* |
| ⑥ | Preferences | The look, your folder, your platform |
| ⑦ | The menus | *File, Edit, Motion, Effects, Live, Server, View, Tools, Help* |
| ⑧ | The rail | The places of the chosen half. A small sign on a place says how it stands |
| ⑨ | The page | Its name, and below it what to do next |
| ⑩ | The coloured button | Always the usual next step |
| ⑪ | The film | At the playhead |
| ⑫ | The platform | In the pose it has at the playhead. The arrow points to the front |
| ⑬ | Five bars | How much of the platform's limits is in use at the playhead: speed, acceleration, jerk, reach and stroke |
| ⑭ | Play and edit | To the beginning, play, time, a new effect lane, undo, redo, snap, zoom out, whole programme, zoom in |
| ⑮ | The timeline | [Chapter 6](06-timeline.md) |
| ⑯ | The panel | What belongs to this page. When something is selected on the timeline, its numbers stand on top |
| ⑰ | The bottom line | What the program has just done or is doing. While it works: a bar and **Stop**. While functions run: how many |

## The places

| *Edit* | makes a programme | *Show* | runs one |
|---|---|---|---|
| *Start* | open something | *Overview* | what is running |
| *Video* | the film and its format | *Theatre* | films by code, headsets, platforms |
| *Motion* | the platform and its strength | *Live* | a show from a running game |
| *Effects* | wind, rain, fog, light, scent | *Interactive* | seats that take part |
| *Check* | limits and export | *Stream* | a film for phones and browsers |
| *Interactive* | the rules of an interactive show | *Venue* | the effect devices |
| | | *Platforms* | the motion platforms |

The signs on the rail:

| Sign | Meaning |
|---|---|
| green | done, or running as it should |
| blue | something was changed since the last check |
| orange | look here: a limit will shorten a cue |
| red | in *Edit*: outside a limit. In *Show*: running at this moment |

## Find anything

![Three letters, and Enter](images/finder.jpg)

`Ctrl+K` is the fastest way to everything: pages, menu entries, all functions and the files you used last. *fog* adds a fog lane, *backup* opens the backup of the theatre, *arduino* finds what has to do with it. Use `↑` and `↓` to choose, `Enter` to go, `Esc` to leave.

## The menus

The button with the three lines holds all menus. If you prefer them always in sight, press `Ctrl+M`. [Chapter 28](28-reference.md#the-menus) lists every entry.

![The menus behind the three lines; here the Effects menu](images/menu.jpg)

## A page in a window of its own

Every page of *Show*, the blocks, the functions and the settings files have a sign at the right end of their heading: two overlapping squares. It puts the page into a window of its own, for a second screen or beside the timeline. Closing that window brings the page back.

## Open, save, undo

- **Open…** (`Ctrl+O`) takes films (`mp4`, `m4v`, `mov`, `mkv`, `webm`, `ogv`, `avi`), projects (`.5dx`), finished motion files (`.motion`) and recorded live sessions (`.5dlive`). Dropping a file on the window does the same.
- `Ctrl+S` saves what is on the page: the project on the pages of *Edit*, the patch on *Venue*, the blocks on *Interactive*, the text on a settings file.
- A project keeps the format, the analysis, everything drawn by hand, the effects and the platform. The film itself stays outside.
- `Ctrl+Z` and `Ctrl+Shift+Z` undo and redo every change on the timeline.
- Before unsaved work would be lost, the Editor asks: **Save**, **Don't save** or **Cancel**.
- When you quit while functions are running, it asks too. The theatre is different: it keeps running when the Editor is closed, and the Editor finds it again.

## Preferences

![Preferences](images/preferences.jpg)

| | | |
|---|---|---|
| ① | Brightness | Dark or light. Changes at once |
| ② | Colour | Five colours for what is chosen and what to press next |
| ③ | Size | 90 to 150 %. Takes effect when the Editor is started again |
| ④ | Menu bar | The classic menus above the window |
| ⑤ | **Another folder…** | Where the theatre, your platforms and the results of functions go. Usual place: `5Dx` in your home folder. What is in the old folder stays there |
| ⑥ | Your platform | Every new programme starts with it: the one the Editor uses now, a file, or the program's own example |
| ⑦ | **Clear the list of recent files** | Only the list; the files stay |
