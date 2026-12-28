# The Editor — user guide

Start it from the menu, or with `5dx` in a terminal. `5dx ride.mp4`, `5dx ride.5dx` and `5dx ride.motion`
open a video, a saved project or an existing motion file directly.

![The first page: a programme from a video, or one of the shows](images/editor-start.png)

## The window

The window has two parts, chosen at the top: **Edit** (`Ctrl+1`) makes a programme, **Show** (`Ctrl+2`)
runs one. The rail on the left has the places of the chosen part.

| Edit | |
|---|---|
| **Start** | open something, or choose what you want to do; the files used last |
| **Video** | the film, its format, what is worked out from it |
| **Motion** | the platform, how strongly it moves, drawing movements by hand |
| **Effects** | wind, rain, fog, light, scent, seat vibration; trying them on the devices |
| **Check** | the limits of the platform and the venue, and the export |
| **Interactive** | the logic of an interactive show as blocks and wires |

| Show | |
|---|---|
| **Overview** | what is running, and starting it |
| **Theatre** | the Control Server: videos by code, headsets, platforms, the show |
| **Live** | a show from a running game's telemetry, a picture or sound |
| **Interactive** | running an interactive show; the plug-in for a Godot game |
| **Stream** | a film for the phones, headsets and browsers on the network |
| **Venue** | the devices, their DMX addresses and limits |
| **Platforms** | ready-made platforms and yours; the bench to test one |

A sign at a place shows how it stands: green - done; orange - look here (a limit shortens a cue); red - outside a
limit, or live at this moment.

* **Find anything** (`Ctrl+K`): type a few letters of what you want - a page, a menu entry, any of the program's
  functions, a recent file - and press Enter. "fog" adds a fog lane, "backup" opens the server's backup.
* The three lines at the top right (☰) hold **all menus**: File, Edit, Motion, Effects, Live, Server, View, Tools,
  Help. If you prefer them always in sight: `Ctrl+M`, or the preferences.
* The other signs at the top right: [all functions](#all-functions), help (`F1`: how to; keys and mouse), and the
  [preferences](#preferences).
* Every page of *Show*, the blocks, the functions and the settings files can stand **in a window of their own** - on a
  second screen, beside the timeline: the sign at the right end of the page's heading. Closing that window brings
  the page back.
* A file dropped on the window is opened.

Work is saved as a **project** (`Ctrl+S`, `.5dx`): settings, the analysis, what was found in the video, the movements
drawn by hand, the effects. The project refers to the video by path and checksum; keep them together (a project next
to its video still opens after the folder was moved). Before unsaved changes would be lost, the Editor asks. `Ctrl+Z` /
`Ctrl+Shift+Z` undo and redo every change to motion drawn by hand and effects.

# Edit: make a programme

Four steps, from the top of the rail down. The coloured button at the top right always is the usual next thing to
do. The film, the platform and the timeline stay the same through all steps; what is beside them changes. You can go
back to any step at any time, and a video that has only been analysed is already a complete programme.

## 1 · Video

![The Video page: the film and its format, the platform at rest, and what will be worked out](images/editor-video.png)

**Open a video** (`Ctrl+O`): MP4, MOV, MKV, WebM, OGV, AVI … The Editor reads its size, frame rate and length and
computes the SHA-256 of the file. That checksum goes into the `.motion` file; the Control Server uses it to check that
motion and video belong together, so always work from the **final** video file - a re-encoded file is another file.

**Format.** The VR format is *guessed* from the shape of the picture (2:1 → 360° mono, 4:1 → 360° side by side, …,
anything else → flat). **Look whether it is right** before the analysis; it must be what the programme is set to on
the server. For a flat film, the width of view matters: 75° is an ordinary camera, 100 to 120° an action camera.

**Analyse the video.** One press, and the Editor does on this computer, without any network:

| Stage | What happens |
|---|---|
| picture | The video is decoded once. Image features are followed from frame to frame, scene cuts are found, the camera's rotation and movement are estimated for every frame, and the brightness is measured |
| scenes | Once a second a picture is shown to the picture model, which scores it for rain, fog or smoke, fire, bubbles / underwater, snow, forest, sea, flowers and splashing water; afterwards the sound model listens to the sound track for rain, thunder, fire, explosions, splashing, sea, bubbling and wind ([SCENE_DETECTION.md](SCENE_DETECTION.md)) |
| sound | The sound track is read: waveform, the bass track for subwoofers and shakers |
| motion | Camera motion becomes perceptual cues - turns, banking, acceleration, vibration, knocks - with washout and tilt coordination ([MOTION_ALGORITHM.md](MOTION_ALGORITHM.md)). Then the platform's profile is applied: smoothing to what it can follow, and local reduction wherever position, speed, acceleration, jerk or an actuator's limit would be exceeded. Timing is kept; only the strength is reduced where necessary |
| effects | Every effect lane that is still empty gets a draft ([below](#what-the-analysis-drafts)) |
| check | Every limit of the profile is checked |

**Stop**, in the line below, ends it; everything is then as it was before. On the two-core machine this was tested on,
a 127-second 360° video took about four minutes (of which looking for scenes was half a minute); a desktop PC with more
cores is faster. A video without sound is fine: the parts that come from the sound are left out.

Analysing again later (after changing the format) repeats everything **except** what you have made: a lane you have
put something on is kept as it is, only empty lanes are drafted again. One `Ctrl+Z` takes a draft back.

**What to work out** switches two parts off: the motion from the camera (for a programme that is drawn by hand), and
looking for scenes (a little faster; then only wind, vibration, air blasts and strobe are drafted).

| Details | |
|---|---|
| Programme number | the code on the Control Server (PLAY 1 = number 1); written into the file |
| Motion samples per second | 50 to 200; 100 is usual |
| Width for the analysis | the picture is looked at in this width: 640 is usual, more is slower and rarely better |
| All settings of the analysis… | every setting of the analysis, the motion and its limits as text, also those without a field here |

Format, width of view and width for the analysis take effect with the next analysis.

## 2 · Motion

![The Motion page: a lane for each axis; the platform and the strength on the right](images/editor-motion.png)

| Card | |
|---|---|
| **Platform** | the profile of your platform (from the motion technician; the same file the show service uses), or one of the [ready-made ones](#platforms) |
| **Strength** | everything, each axis, and all turning together: 1 is as analysed |
| **Character** | *Lean into long accelerations*: a slow tilt lets the passenger feel an acceleration that lasts longer than the travel allows. The largest lean, the strongest push, how soon the platform returns to the middle, shaking and knocks, fading in and out |
| **Draw by hand** | ready-made movements at the playhead: jolt, drop, lift and hold, shake, bank, nose up / down, launch, brake, swerve, turn |

Every number changes the motion at once: half a second after the last change, the motion is worked out and limited
again, and the lanes show the result (programmes longer than ten minutes: **Update the motion**, `Ctrl+R`).

| Film | Suggestion |
|---|---|
| Roller coaster, rides, racing | as it is; less *Everything* if the check shows much limiting |
| Flight, drone | lean on; *All turning* 0.6 to 0.8; little shaking |
| Walking, handheld documentary | strongly calmed by design - the motion will be subtle; consider motion by hand |
| Many cuts | the motion fades across cuts; nothing is made up across an edit |
| Static camera | nothing automatic; draw the motion by hand |

**Seven lanes**: **Intensity**, and one for each axis - surge (forward / back), sway (left / right), heave (up / down),
roll (tilt left / right), pitch (nose up / down), yaw (turn left / right).

Each axis lane shows, as a faint trace, **what the platform does on that axis**; the full height of the lane is the
axis' travel in the profile, and the number in the lane's heading is the position at the playhead. What you draw on the
lane is **added** to it: ±100 % is the full travel of the axis.

* Double-click a lane to add a point; drag points; curves ease between points, so the platform starts and stops gently.
* The ready-made movements are sized so that a typical electric platform can follow them almost unchanged; drag their
  points to shape them.
* **Automatic motion** in a lane's options is how strongly the motion from the video moves this axis: 1 as analysed,
  0 not at all (the axis then carries only what you draw). It is the same number as under *Strength*.
* Directions: surge + forward, sway + left, heave + up, roll + right side down, pitch + nose down, yaw + nose left.

**Intensity** scales the automatic motion over time: 100 % is unchanged, 0 % rests the platform for a passage (titles, a
calm scene, a moment when visitors should look at something else), up to 200 % emphasises one.

Whatever is drawn is applied *before* the platform's limits, so it passes the same limits and the same check as the
automatic motion. Shortly after each change the motion is worked out again by itself; until then the traces are dashed.
Fast vibration is not for the platform - use the *Seat vibration* lane (bass shakers).

**Play** (Space) runs video, platform, curves and timeline together. The platform is drawn in its pose, its actuators
coloured by how close they are to their ends; the five bars below it show how much of the limits is in use at the
playhead. **Curves** (`C`) shows translation, rotation and the use of the limits over the whole programme, with the
kinds of motion as coloured bands.

## 3 · Effects

![The Effects page: the effect lanes; a fog cue is chosen and its numbers stand on the right; the red mark under the rain is the part a limit will cut](images/editor-effects.png)

One lane per effect. A press on an effect under **Add an effect** (or **+ Effect** above the timeline, or the Effects
menu) adds a lane:

| Type | Double-click adds | Notes |
|---|---|---|
| Wind | a curve point | continuous level; fans need time — the venue patch sends it early |
| Water spray | a cue (0.4 s) | keep bursts short |
| Rain | a cue (4 s) | overhead drops for as long as it rains in the picture |
| Air blast | a cue (0.25 s) | |
| Fog / smoke | a cue (3 s) | fog needs seconds to arrive and minutes to clear |
| Heat (fire) | a cue (3 s) | warm air or a heat lamp for fire scenes |
| Bubbles | a cue (5 s) | |
| Snow | a cue (5 s) | |
| Strobe / lightning | a cue (1 s) with a flash rate | flashes start at the start of the cue; a 0.15 s cue is one flash. The venue caps the rate (3 per second unless assessed otherwise). The lane's option sets the rate of new cues |
| Scent | a cue (4 s) with a cartridge number | one lane per scent is easiest: set the cartridge in the lane's options |
| Seat vibration | a curve point | appears under *Vibration and sound* |
| DMX channel | a curve point | a raw channel (universe, channel in the lane's options): house lights, anything unpatched. No limit is applied to it |
| Your own… | a cue | any name the venue patches |

Hold **Alt** while double-clicking to add the other kind (a curve point on a cue lane, a cue on a curve lane). A lane
outputs the larger of its curve and its cues; with several lanes of one type the largest wins.

**Sound · bass** shows the video's sound (grey) and its bass (pink). The low end of the sound (below 120 Hz by default,
mono, 2 kHz) is put into the `.motion` file and played at the venue through subwoofers or bass shakers, on the same
timeline as the motion - independent of the headsets' own sound. A 5.1 file's LFE channel is used as well. *From another
file…* takes it from a separate mix (WAV, FLAC, MP3, a video); *Bass track in the file* switches it off. A two-minute
programme adds about half a megabyte to the file.

**Seat vibration** is a level curve for a synthesised rumble on the same shakers, drafted from camera shake and the
low-frequency energy of the sound. *Scale…* in the lane's options makes a whole lane stronger or weaker.

### What the analysis drafts

**Found in the video** says what was seen and heard, in seconds.

The draft writes to the first lane of each type and only if that lane is
empty. *Effects ▸ Suggest effects from the video again* (or **Suggest effects again** on the *Effects* page)
drafts all of them anew and asks before it replaces anything.

| Lane | From | Draft |
|---|---|---|
| wind | the camera's forward speed in ride, vehicle and flight passages | a level curve |
| vibration | camera shake and the low-frequency energy of the sound | a level curve |
| air | impact-like motion events | one blast each |
| strobe | where the picture flashes briefly (lightning, explosions) | a cue with 3 flashes a second |
| rain | rain seen for at least 2 s (or half-seen and clearly heard) | a cue for as long as it rains, at 60 to 100 %: the more rain is heard, the stronger (70 % for a video without sound) |
| fog | fog, mist or smoke seen for at least 3 s | a 3 s burst when the scene starts, again every 20 s |
| heat | fire seen for at least 1 s (or half-seen while fire or an explosion is heard) | a cue for as long as the fire |
| bubbles | bubbles or an underwater scene seen for at least 3 s | a cue for the scene, at 80 % |
| snow | falling snow or a snow landscape seen for at least 3 s | a cue for the scene, at 70 % |
| water | splashing water seen for at least 1 s (and, if the video has sound, heard) | a 0.5 s burst, again every 4 s while it lasts |
| scent | forest, sea or flowers seen for at least 5 s | one 3 s burst when the scene begins, with cartridge 1 (forest), 2 (sea) or 3 (flowers); the same scent not again within 90 s |

Scene ends are moved onto a scene cut if one is within 0.6 s. Treat the draft as a first
suggestion — delete what does not fit, and add what the models missed.

### Try them on the devices

The card **Try them on the devices** sends the effects of the timeline to the venue while you edit.

* **Load a patch…** - the theatre's patch file ([EFFECTS_GUIDE.md](EFFECTS_GUIDE.md)). **Venue…** opens the
  [Venue page](#venue), where a patch is made.
* **Live** (above the timeline, `Ctrl+L`) connects the Editor to the devices of the patch. It uses the same engine as
  the show service - the same lead times, the same limits - so what you see is what the theatre will do. A red sign at
  the top of the window shows that it is on; a press on it ends it.
* While **playing**, effects are sent in step with the picture; while paused, everything is off.
* **Hold the levels while paused** keeps the levels under the playhead on the devices - to set a fan speed or a light by
  eye. Limits still apply. A strobe that this software flashes gives one flash where the playhead stands, and however
  fast the playhead is dragged, its flashes stay as far apart as the venue's ceiling demands.
* **Fire** in a device's row switches it on for the time and level set above the table - the quickest way to find out
  what is where. The table shows every device's level, its DMX values and whether a limit is holding it off.
* With a patch whose output is **ESP32 boards**, a second table lists the boards: which platform (or the theatre's
  devices) each serves, its address, what it has (a DMX line, a sound output) and whether it answers. A board that does
  not answer is left out; the rest plays. The Editor knows no motion links, so list every board's address in the patch
  (`[output.esp32.platforms]`).
* **Blackout** (`Ctrl+B`) stops playing and switches everything off at once.

Without a venue patch, Live is a **sound-only preview**: the bass track and the seat vibration play on this computer's
sound output (use headphones or a subwoofer - laptop speakers do not reproduce 45 Hz), and no DMX is sent.

Live drives real devices. Clear the room of people who do not expect fog, water, heat, scent or flashing light; the
Editor asks before it goes live on a network, USB or ESP32 output. No devices on your desk? *Tools ▸ Effects and DMX ▸
Watch the DMX that arrives* shows it on any PC of the effects network, and *Simulated ESP32 board* stands in for a board.

## 4 · Check and export

![The Check page: the motion against the platform's limits, the effects against the venue's, and what goes into the file](images/editor-check.png)

**Motion against the platform's limits.** Every quantity with its value and its limit. PASSED means "inside the limits
set in the profile" - not "safe for passengers" (README.md).

**Effects against the limits of the devices.** Every device may be on only so long, needs a pause afterwards, and may
run only so much in a show; a strobe may flash only so fast. The check plays the programme through these limits on paper
and marks in **red under a cue** the part that a limit will cut. A click on a row goes to the place.

* Without a venue patch the **default limits** are used - the ones a device gets when its venue sets nothing else (table
  in [EFFECTS_GUIDE.md](EFFECTS_GUIDE.md)).
* With the theatre's patch loaded, the check uses that venue's own limits and devices, and also says which effects have
  no device there.

The check also runs by itself a moment after every edit. Nothing has to be "fixed" - the show runs either way, and the
limits are applied at playback whatever the file asks for - but a cue that is cut is a cue the audience does not get.

**Export .motion…** (`Ctrl+E`) writes one file: the motion and, in its header, the effects and the bass track. *In the
file* says beforehand what that will be. **What next** offers the usual next things: add it to the theatre on this
computer (under its code, together with its video), a dry run on a simulated platform, and whether the file suits another
platform. *Effects only (.fx.json)…* writes the effects alone - to use a set of cues again, or to hand them to someone
else; *Effects ▸ Effects in files* reads them back.

## The timeline

Everything a programme does is on one timeline, in three groups: motion, vibration and sound, effects. A click on a
group's heading (or `M` for the motion lanes, `E` for the effect lanes) folds the group away and shows it again.

**Click a lane** and its options appear on the right: what the lane is, the limit that applies to it, and what can be
set. Click a cue or a curve point and the same place shows its exact numbers.

| Do | How |
|---|---|
| move the playhead | click or drag in the ruler; click on empty lane space; ← → (one frame, Shift: ten); Home, End |
| see a lane's options | click the lane or its heading |
| add | double-click a lane (Alt: the other kind); right-click for a menu |
| move a cue | drag it; several selected cues move together |
| lengthen / shorten | drag the left or right edge |
| level of a cue | drag the dot at the top centre of a selected cue, or ↑ ↓ |
| fade in / out | drag the squares at the top corners of a selected cue |
| move a curve point | drag (Shift: only up/down or only sideways) |
| select several | drag a rectangle over empty space; Ctrl+click adds or removes |
| copy / cut / paste / duplicate | Ctrl+C / X / V (at the playhead) / D |
| delete | Del |
| nudge | ← → (Shift: coarse) |
| switch an effect lane off | a click on its sign in the heading, or *Plays* in its options |
| make a whole effect lane stronger or weaker | *Scale…* in the lane's options |
| fold a group away | click its heading; `M` motion lanes, `E` effect lanes |
| zoom | Ctrl+wheel, `+` `−`, the whole programme `F`; Shift+wheel scrolls along time |
| snapping | cues and points snap to the playhead, to other cues, to scene cuts (red marks in the ruler) and knocks (orange marks), and to whole video frames when zoomed in. The magnet (`S`) switches it; hold Alt to move freely |

The cue's shape on the lane is what is sent: height = level, sloped ends = fades. With several cues selected, level,
fades and the parameter apply to all of them.

## Changing the effects of an existing motion file

Open a `.motion` file that was made earlier (any version). Its motion is shown on six lanes but cannot be changed; effect
lanes can be added, edited, checked and tried as above. *Video ▸ Attach a video for the preview…* adds the picture and
the waveform (scenes are only looked for when a video itself is opened and analysed). The export writes a new file with
bit-identical motion; exporting with all effects removed gives back the original file, byte for byte. Upload the new file
to the Control Server in place of the old one.

## A programme from a live session

A game, a simulator or any experience that sends telemetry can be recorded while it runs
(`5dx live run … --record`, or R in the live window — [LIVE.md](LIVE.md) §11). The result is a
`.5dlive` file, and the Editor opens it like any other file:

1. choose the platform first (*Motion ▸ Platform*) and set the programme number (*Video ▸
   Details*) — the motion is fitted to and checked for that platform;
2. open the `.5dlive` file. The Editor asks for the **video of the session** — a screen or
   360° capture made while it ran. A programme belongs to a video: the Control Server accepts the
   motion file only together with the video it was made for, so without one (*No video*) the
   result can be looked at and tried here, but not published. Where the video begins in the
   session is found by comparing the picture with the recording; if that fails, the status line
   says so and the video is taken to begin with the session (`5dx live convert --offset`
   sets it by hand);
3. the Editor makes the programme — motion with the same perceptual cueing as for a video, but
   from measured accelerations and rotations instead of an estimate; the session's wind,
   vibration, air blasts, rain … as effect lanes; the shakers' sound as bass track — writes it
   next to the session as a `.motion` file and opens that, with the video attached for the
   preview;
4. from here it is the previous section: the motion is shown and fixed, the effects are yours to
   change; then *Check*.

Opening the same session again asks whether to open the programme already made (with your changes
to its effects) or to make it again. For other strengths, a part of the session only, or another
kind of vehicle: `5dx live convert` has `--gain`, `--start` / `--end`, `--offset` and `--kind`
([CLI.md](CLI.md)).

# Show: run it

## Overview

![The overview: what is running, and starting it](images/show-overview.png)

One card for each thing that can run - the theatre, a live show, an interactive show, a stream, the effects on the
devices, the platform - with how it stands and a button to start or stop it. Below, everything that was started from the
Editor and still runs.

## Theatre

![The theatre: two videos under their codes, video 1 playing on a platform and on the venue's devices](images/editor-server.png)

The theatre on this computer: **Start the theatre** starts the Control Server and the motion controller, **Add a
video…** takes a video and its `.motion` file (what was just exported is offered), **Play** sends its code to every
headset and platform. A platform's board on a USB cable is chosen here, with its port and its kind - ESP32 or Arduino.

Under *Effects* the venue's patch is chosen once. Its fans, fog, light and shakers then run with every film that has
effects, from the same button; the card says which are on at this moment, and **Effects off** darkens all of them at once
while film and platforms go on.

It all is in [CONTROL_SERVER.md](CONTROL_SERVER.md); a first test with one board: [FIRST_TEST.md](FIRST_TEST.md).

## Live

![A live show: what the game sends, what the platform does, the effects, and the operator's buttons](images/show-live.png)

A running game or simulator sends its telemetry; the platform and the effects follow as it happens
([LIVE.md](LIVE.md)). Choose the source - the game - and press **Start**. The page then shows the speed, the engine, how
often the game sends, the seat's movement in words, the platform in 3D, all six axes, the effects, and every platform
with its state.

* **Hold** brings the platforms gently to the middle and lets them wait; **−** and **+** change the strength; **Record**
  records the session, from which a [programme](#a-programme-from-a-live-session) can be made; **End the show** brings the
  platforms to rest first. After a fault of a platform's board, *Go on after the fault* appears.
* *Watch what it sends* shows a game's telemetry without moving anything - the first thing to do with a new game.
* *Games and sources* lists what is supported and what to switch on in the game.
* No game at hand? **Demonstration** moves a simulated platform with a made-up drive; *Made-up drive* (under *More*)
  sends one in a game's own format.
* *Simulated platform* leaves every device out of it. *Output* shows what the show writes, as in a terminal.
* **Settings file…** opens `live.toml`: everything that has no field here - several platforms, directions, effects.
* **In a window of its own…** runs a settings file in the live window, for a second screen, or with the game's picture in
  it.

## Interactive

An interactive show has two pages. In *Edit*, its logic is drawn as **blocks and wires** (`Ctrl+Shift+I`) - "when a seat is
hit, push it back and take five points", "at one minute, ask everybody" - and saved into the show's `play.toml`. In
*Show*, it is run: the session, every seat with its team, score and movement, questions and answers, the platforms; start,
pause and end it, hold the platforms.

![Blocks and wires of an interactive show](images/editor-interaction.png)

*Plug-in for a Godot game* writes the add-on into a game's project; *Simulated players* try everything without anybody in
the seats. It is all described in [PLAY.md](PLAY.md).

## Stream

Offers the video that is open to phones, tablets, computers and headsets: **Stream it** shows the address the viewers open
and the operator's page. *Stream videos* does the same for any files and folders, with all settings
([STREAMING.md](STREAMING.md)).

## Venue

![The venue: patch, devices and DMX with the film](images/editor-venue.png)

The patch of the venue (`Ctrl+Shift+D`): where the DMX goes out, which device hangs where. Real devices come from the
fixture library; what they do and all DMX channels are shown with the film - simulated, without any hardware, or while Live
what really goes out. **Set up…** beside *Shakers* chooses the sound output that plays the bass and the seat vibration.
*Is it ready?…* checks boards, network and the Control Server's devices ([VENUE.md](VENUE.md)).

## Platforms

![The platforms: the examples, the platform in 3D with its pose, and the test bench](images/platforms.png)

Choose a platform on the left (`Ctrl+Shift+P`) - from six micro servos on an Arduino to a hydraulic ride ([all of
them](PLATFORM_PROFILES.md#the-examples)) - and drag the sliders: the 3D view shows the pose, and the line below them says
whether every actuator can reach it.

**Test it** moves it, by default on a simulated board: **1 … 6** move one actuator a little and back, **All, one after the
other** goes through them, **Move there and back** goes to the pose of the sliders gently, stays three seconds and goes
back. The view shows what the top plate should do meanwhile. With a real board, choose *A board on a USB cable* (its port
and kind) or *on the network* (its address) first. The platform then moves: no rods the first time, nobody on it, a hand
near the switch. The board can have only one master: switch the theatre off before testing its platform.

**Use in the Editor** makes programmes for this platform. An example is first copied, with the chosen board, to your own
folder `5Dx/platforms` in your home folder; that copy is yours to change (**Edit…**) and appears under *My platforms*.
**Add to the theatre…** makes it one of the platforms the Control Server's shows move.

# All functions

![All functions on the left, the chosen one with its settings, and what it says below](images/tools.png)

*Tools ▸ All functions…* (`Ctrl+Shift+F`), or the sign `>_` at the top: everything `5dx` can do in a terminal
([CLI.md](CLI.md)) - no terminal needed.

* On the left, all functions in plain words. The search also finds the words of their explanations and their options.
* On the right, the chosen one with a field for each of its settings. What the Editor has open is filled in: the video, the
  exported `.motion` file, the platform, the venue patch, this computer's Control Server. The rarer settings are behind
  **More settings**. The folder next to a file's field offers what is open in the Editor and the platform examples.
* The same thing as a command stands next to **Run**, to be copied into a script or a note.
* What it says appears below, good and bad news in colour. A function that runs until it is stopped has **Stop** - which
  ends it properly: a platform goes to rest first - and its keys as buttons. Pages it opens (the operator's page, the
  scoreboard) and files it has written are buttons too. Several functions run at the same time; the line at the bottom of
  the window shows how many. They end with the Editor, which asks first.

The most used ones are in the menus and on the pages where the work is:

| Where | What is there |
|---|---|
| File | what is in a video, a motion file, a recorded session; a motion file from a video in one go |
| Motion | all settings of the analysis; platform examples and test; check or dry-run a motion file |
| Effects ▸ Effects in files | check a file against a venue, play it on the devices; put effects into a file, copy or remove them |
| Live, Interactive, Stream (pages) | run, watch, check, and everything around them; *More* has the rarer ones |
| Theatre ▸ More | accounts, keys for devices, backup, logs |
| Venue ▸ More | DMX address list, blackout, the DMX that arrives here, the ESP32 boards, sound outputs, example patches |
| Blocks ▸ Run | check the show, run it, simulated players, messages, the plug-in |

## Settings files

*Tools ▸ Settings files* opens a live show, an interactive show, a venue patch, a platform profile, the analysis settings,
the show service or the Control Server as text. **New** begins with a complete example in which every setting is explained,
already filled with the Editor's platform; **Example beside it** puts it beside your file. A mistake in the writing is shown
with its line at once, **Save and check** lets the program read the file and say what it understood, and the buttons next to
it run it.

# Preferences

`Ctrl+,` or the wheel at the top right. The look changes at once, the size with the next start.

| | |
|---|---|
| Brightness, colour, size | dark or light; five colours; 90 to 150 % |
| Menu bar | the classic menus always above the window (`Ctrl+M`) |
| Your folder | where the theatre, your platforms and what functions write go: `5Dx` in your home folder, or another one |
| Your platform | every new programme starts with it |

They are kept in one small file (its place is shown there), together with the files used last. Nothing is sent anywhere.

# Comfort and care

Effects are stronger in a headset than on a screen: the visitor cannot see them coming. Use fewer
and shorter effects than seems right at the desk, leave pauses, and try the programme with
colleagues before the public. Water, rain and scent in particular are remembered longer than they
last. The safety notes in README.md apply to every effect.
