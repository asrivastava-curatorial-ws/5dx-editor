# Show: Overview and Theatre
<!-- part: Run a show -->

A theatre plays films by their code: platform, fans, fog, light, every headset and screen at the same moment. One computer can be the whole theatre.

## Overview

![What is running, and the way to start it](images/overview.jpg)

One card for each thing that can run, with how it stands and a button to start or stop it: ① the theatre, ② a live show, ③ an interactive show, ④ a stream, ⑤ the effects on the devices, ⑥ your platform. ⑦ lists every function that was started from the Editor and still runs, each with **Show** and **Stop**.

## Theatre

*Show ▸ Theatre* (`Ctrl+Shift+K`)

![The theatre while video 1 plays: a simulated platform, and the devices of the example patch](images/theatre.jpg)

| | |
|---|---|
| ① | *Server*: the part that keeps the films, the clock and the commands. Green when it runs |
| ② | *Motion*: the part that drives this computer's platforms |
| ③ | *Effects*: the venue's devices. Green: all is well. Orange: look at ㉓ |
| ④ | **Web page** opens the server's own page in the browser: users, the log of commands, every detail of a device |
| ⑤ | **More**: bring the platforms into step, accounts, keys, backup, logs |
| ⑥ | **Switch off** stops everything. While it is off the button is called **Start the theatre** |
| ⑦ | What is playing, and how far it is |
| ⑧ | The film to play, by its code |
| ⑨ | **Play**: all devices get ready, then start together three seconds later |
| ⑩ | **Pause** holds film and platforms where they are, the effects go off; **Resume** goes on |
| ⑪ | **Stop** ends the show; the platforms go to the middle |
| ⑫ | **Sync all** brings every device back onto the clock at once, when one has fallen behind |
| ⑬ | **Black screens**: every headset is black, the show goes on underneath. Press again for the picture |
| ⑭ | Removes the chosen film. Your own files stay |
| ⑮ | **Add a video…** |
| ⑯ | **Setup files for the players…** For many headsets and screens at once ([chapter 22](22-headsets.md#many-players-at-once)) |
| ⑰ | Every device: connected or not, what it does, which film, how far it is off the clock, what it says |
| ⑱ | How many headsets and screens this theatre has |
| ⑲ | The port of the server. Only while it is off |
| ⑳ | The password of the user `admin` for the web page, to the clipboard |
| ㉑ | Where this theatre keeps everything |
| ㉒ | **Choose…** the venue's patch: which device hangs where |
| ㉓ | How the effects stand, and which of them are on now |
| ㉔ | **Effects off**: all of them at once, also during a show. Film and platforms go on. Press again, and they are back |
| ㉕ | The test bench for the chosen platform. Switch the theatre off first |
| ㉖ | Another profile or another board |
| ㉗ | This computer no longer drives it |
| ㉘ | **Add…** a platform |

The theatre keeps running when the Editor is closed. The Editor finds it again.

### Add a platform

![](images/platform-dialog.jpg)

| | |
|---|---|
| ① | Its name on the server. Leave `PLATFORM-01` for the first |
| ② | Its profile: a file, or one of the **Examples** |
| ③ | Where its board is: **As the profile says**, **On a USB cable**, or **At another address (network)** |
| ④ | With a cable: the port and the kind of board. **Look again** after you have plugged it in |
| ⑤ | No board at all, to try things out |

### Add the effects

1. Make the patch on *Venue* and save it ([chapter 13](13-venue.md)).
2. Under *Effects* press **Choose…** and take it. The one that is open in the Editor stands at the top of the list.

From now on **Start the theatre** starts the devices too, and **Play** runs them with the film. What the card says:

| It says | That means |
|---|---|
| *Ready* | they begin with the next film that has effects |
| *They run with the film. Now: wind 62 %* | what is on at this moment |
| *Switched off* | **Effects off** is pressed |
| *This film has no effects* | its `.motion` file has none |
| *They wait for the platform* | the platform has a fault, or its emergency stop is in. Then fog and flashes stay off as well |
| *1 of 2 ESP32 boards answer …* | the others play |

A theatre without a platform can have effects as well. The devices then follow the film by themselves and stand in the list as `EFFECTS`.

### Let a headset or screen in

A player that wants to join shows four digits. As long as it waits, this stands at the top of the page:

![](images/join-card.jpg)

| | |
|---|---|
| ① | Compare the digits with those on the player |
| ② | Its name in this theatre. The first free one is filled in |
| ③ | It is in: it gets its name and its key, and fetches the films |
| ④ | It stays outside |

The player's side is in [chapter 22](22-headsets.md#join-a-theatre).

<!-- page -->
### Add a film

![](images/add-video.jpg)

| | |
|---|---|
| ① | The film: `mp4`, `m4v`, `mov` or `ogv` |
| ② | The `.motion` file made for it |
| ③ | Its code. It was set before the export: *Video ▸ Details ▸ Programme number* |
| ④ | Its title in the lists |
| ⑤ | The format of the picture. Look at it: it must be the one you chose on the *Video* page |
| ⑥ | On: it begins again until you press **Stop** |

The server checks that the two belong together: the checksum of the film, the length, the code. If something does not fit, it says what. A film under a code that is taken replaces the old one.

### A show, step by step

1. **Start the theatre.** Wait until every platform and headset is *Connected* and *Ready*, and the signs at the top are green.
2. Seat the people. Hands and feet inside; ask them to look ahead. Tell them about fog, water and flashes.
3. Choose the code, press **Play**. *Starting in 2.4 s* counts down.
4. Watch the devices. *Drift* is how far a device is off the clock; up to 40 ms is good.
5. **Stop**. Wait until every platform says *Stopped* before anybody leaves the seat.
6. At the end of the day: **Switch off**.

### Accounts, keys, backup

They are under **More**; each opens as a form.

| | |
|---|---|
| **Accounts ▸ Add…** | A name, a password, a role. Each role can do what the one before it can, and more: `VIEWER` looks, `OPERATOR` plays shows, `TECHNICIAN` looks after films and devices, `ADMIN` makes accounts and keys |
| **Keys for devices…** | The key of a platform or headset on another computer |
| **Back up…** | Films, motion files, accounts and settings in one `.tar.gz`. Works while the theatre runs |
| **Restore a backup…** | Only while the theatre is off |
| **Read a log…** | `server` or `controller`: what it wrote last |

### Two rules

- A board has one master. While the theatre runs, nothing else can use its platform: not the test bench, not a live show.
- A device has one sender. While the theatre runs with your patch, leave **Live** on *Edit ▸ Effects* off: two senders make a device flicker. The Editor asks before it lets you.
