# How do I …?
<!-- part: Look up -->

Short answers to the things people want to do. The words in bold are what stands on the buttons.

## Making a programme

__… make the ride stronger, or calmer?__ *Motion*, slider **Everything**. One passage: lane *Intensity*.

__… stop the platform from swaying to the side?__ *Motion*, slider **Left / right** to 0.

__… add a jolt at the exact moment?__ Stop at the picture, *Motion ▸* **Jolt**. The arrow keys move the playhead picture by picture.

__… have motion drawn by hand only?__ *Video*: switch **Motion from the camera's movement** off, analyse, then draw.

__… keep my effects when I analyse again?__ They are kept: only empty lanes get a draft. To be sure, *Motion ▸ More ▸* **Analyse the video again, leave the effects as they are**.

__… silence one effect for a test?__ Click the sign at the head of its lane. It stays in the file and does not play. Click again to have it back.

__… make rain last longer?__ Drag the right edge of the cue. If red appears below it, the venue's limit cuts it: make two cues with a pause, or raise **Longest time on** of that device on *Venue*, if the device and the room allow it.

__… use a better bass than the film's own?__ *Effects ▸* **From another file…** takes a WAV, FLAC or MP3 of the same length.

__… use the effects of one film in another?__ *Effects ▸ Effects in files ▸* **Export the effects (.fx.json)…** in the first, **Import effects…** in the second.

__… make the same film for another platform?__ Open the project, choose the platform on *Motion*, press `Ctrl+R`, check, and export under another name. Everything drawn by hand and all effects stay.

__… change something in a finished file when the project is lost?__ Open the `.motion` file. Its effects can be changed, its motion cannot.

__… replace the film by a better copy?__ Analyse the new copy and export again. A motion file belongs to exactly one file.

__… make many files in one go?__ In a terminal:

```bash
cd ~/Videos/rides
for f in *.mp4; do
  5dx extract generate "$f" --projection 360 --stereo mono --effects suggest --bass
done
```

Give each its own number with `--programme-id`, or change it later on the *Video* page.

## Running shows

__… play films one after the other?__ Give each its own code. On *Theatre* choose the next one and press **Play**: the running film ends, and the next starts for all together.

__… start a film from a phone or tablet?__ Open the theatre's web page there: `http://` and the address of the computer, then `:8080`. Make an account with the role `OPERATOR` for it.

__… let a film run again and again?__ Switch **Again and again** on when you add it.

__… bring in a headset or screen?__ A new one: *Theatre*, **Join** on the player, then **Let it in** in the Editor. One that is switched on late joins by itself.

__… run fans, fog and light with the film?__ *Theatre*: under *Effects* press **Choose…** and take the venue's patch. **Start the theatre** and **Play** do the rest ([chapter 16](16-together.md#the-full-show)).

__… stop only the fog and the flashes?__ **Effects off** on *Theatre*. Film and platforms go on; press it again, and the effects are back.

__… just watch a film?__ With 5Dx Player, without a theatre: [chapter 22](22-headsets.md#watch-your-own-films).

__… stop everything at once?__ The emergency stop. In the window: **Stop** on *Theatre*, **End the show** on *Live* and *Interactive*, **Blackout** for the effects you try out from the timeline.

__… run without a platform?__ Add none. Headsets, screens, streams and effects work without one.

__… drive two or more platforms?__ On *Theatre* press **Add…** for each: `PLATFORM-01`, `PLATFORM-02`. Each has its own board and may have its own profile.

__… see what happened yesterday?__ *Theatre ▸ More ▸* **Read a log…**, or the *Audit log* on the web page.

## Platforms and devices

__… find out which port my board has?__ *Tools ▸ Motion platform ▸ USB ports and boards…*

__… find out which wire is which actuator?__ *Platforms*, press **1** to **6** ([chapter 14](14-platforms.md#test-a-platform)).

__… find out which fan is which?__ *Effects ▸ Live*, then **Fire** beside each device.

__… know a device's DMX address again?__ *Venue ▸ More ▸* **Check it and list its DMX addresses**.

__… move everything to another computer?__ Copy the folder `5Dx` and your films. Install the program there. For the theatre alone, **Back up…** and **Restore a backup…** do it.

__… use my own words for an effect?__ *Effects ▸* **Your own…**, then a device on *Venue* with the same word under **Used for**.

## The window

__… find a button I saw yesterday?__ `Ctrl+K` and a few letters of it.

__… get more room for the timeline?__ Fold lanes with `M` and `E`, or drag the line above it.

__… make the letters bigger?__ *Preferences ▸ Size*, then start the Editor again.

__… have the show on a second screen?__ The sign at the right end of its heading.
