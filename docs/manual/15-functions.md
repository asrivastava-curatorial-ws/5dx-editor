# All functions and settings files

Everything the program can do in a terminal can be done here with a form. And every settings file can be written as text, with the mistakes shown at once.

## All functions

The sign `>_` at the top, or `Ctrl+Shift+F`

![The check of a programme against the usual limits](images/functions.jpg)

| | |
|---|---|
| ① | The search also finds words from the explanations |
| ② | All functions, by subject |
| ③ | The settings. What the Editor has open is filled in: the film, the motion file, the platform, the patch, the theatre. *needed* means that it does not work without |
| ④ | **Run** (`Ctrl+Enter`). A function that runs until you end it has **Start** |
| ⑤ | The same as a command, and the sign to copy it |
| ⑥ | What it says. Good news is green, bad news red |

- Rarer settings are behind **More settings**.
- The folder beside a field offers what is open, the examples and the files on your disk.
- A function that keeps running has **Stop**, and its keys as buttons. **Stop** ends it properly: a platform goes to rest first.
- Files it has written and pages it opens are buttons too: **Open in the Editor**, **Show the folder**, **Open operator**.
- Several can run at once. The line at the bottom of the window says how many; a click shows them.
- They end with the Editor, which asks first.

The most used ones are on the pages where you need them. [Chapter 28](28-reference.md#all-functions-and-their-commands) lists all of them with their commands.

## Settings files

*Tools ▸ Settings files*, or **Settings file…** on a page

![The settings of a live show](images/settings.jpg)

| | |
|---|---|
| ① | **New** begins with a complete example in which every line is explained, filled in with your platform |
| ② | **Open…** and **Save as…** |
| ③ | **Save** (`Ctrl+S`) |
| ④ | **Example beside it**: every setting there is, beside your file |
| ⑤ | **Insert a file's path** at the cursor, written as the file needs it |
| ⑥ | Search, in your file and in the example |
| ⑦ | **Save and check**: the program reads the file and says what it understood. Beside it: what the file is for |

A mistake in the writing is shown at the bottom with its line: *Line 12: …*

| File | What it is for |
|---|---|
| `live.toml` | a live show: game, directions, strength, effects, platforms |
| `play.toml` | an interactive show: seats, teams, limits, film, and the blocks |
| `patch.toml` | the venue: output and devices |
| `platform.toml` | a motion platform |
| `analysis.json` | every number of the analysis and the motion |
| `controller.toml` | the show service that drives platforms and effects without the Editor |
| `server.toml` | the Control Server |

A line that begins with `#` is a remark. To use a setting, take the `#` away. A name that is not known is an error, so a typing mistake does not stay unnoticed.
