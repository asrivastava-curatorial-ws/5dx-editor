# Edit, step 3: Effects

Wind, rain, fog, light, scent and vibration, one lane for each. The analysis has already made a draft; you throw out what does not fit and add what is missing.

The timeline shows the lanes; [chapter 6](06-timeline.md) explains how to work on them. The panel beside it has what follows here.

## Add an effect

<div class="beside">

![](images/panel-effects-1.jpg)

| | |
|---|---|
| ① | What this programme has so far |
| ② | One press adds a lane of that kind. The same list opens with **Effect** above the timeline |
| ③ | **Your own…** A device your venue has and nobody else, by its name in the venue's patch: `confetti`, for example |
| ④ | What was seen and heard in the film, in seconds |
| ⑤ | **Suggest effects again** makes the draft anew. It asks before it replaces anything |
| ⑥ | The bass track that will be in the file |
| ⑦ | **Its settings** opens the options of the sound lane. **From another file…** takes the bass from a separate mix: WAV, FLAC, MP3 or a film |

</div>

## What each effect does

| Effect | On the lane | Used for | It runs at most, unless your venue sets something else |
|---|---|---|---|
| *Wind* | level curve | fans | no limit; starts and stops softly |
| *Water spray* | cues | short bursts of mist | 2 s, then 1 s pause; 30 s in a show |
| *Rain* | cues | drops from above | 5 s, then 5 s pause; 40 s in a show |
| *Air blast* | cues | air jets | 1 s, then 0.3 s pause |
| *Fog* | cues | fog, smoke, haze | 5 s, then 10 s pause; 15 s in a minute |
| *Heat* | cues | warm air or a heat lamp | 6 s, then 10 s pause; 15 s in a minute |
| *Bubbles* | cues | bubble machine | 10 s, then 5 s pause; 60 s in a show |
| *Snow* | cues | snow machine | 10 s, then 5 s pause; 60 s in a show |
| *Strobe* | cues with a flash rate | lightning, explosions | 5 s, then 1 s pause; 3 flashes a second |
| *Scent* | cues with a cartridge number | one scent for each cartridge | 6 s, then 15 s pause |
| *Seat vibration* | level curve | bass shakers | no limit |
| *DMX channel* | level curve | light, anything not patched | __no limit at all__: not for fog, water or heat |

The limits belong to the venue, not to the file. A cue that asks for more is shortened when it plays; *Check* tells you beforehand.

## What the draft comes from

| Lane | Drafted when |
|---|---|
| *Wind* | the camera moves forward; faster is stronger |
| *Seat vibration* | the camera shakes, or the sound has much bass |
| *Air blast* | something knocks |
| *Strobe* | the whole picture flashes |
| *Rain* | rain is seen for 2 s, or half seen and clearly heard; as long as it rains |
| *Fog* | fog or smoke is seen for 3 s; a burst of 3 s, again every 20 s |
| *Heat* | fire is seen for 1 s; as long as the fire |
| *Bubbles*, *Snow* | seen for 3 s; as long as the scene |
| *Water spray* | splashing is seen, and heard if there is sound; half a second, again every 4 s |
| *Scent* | forest, sea or flowers are seen for 5 s; one burst from cartridge 1, 2 or 3 |

> [!NOTE]
> The models that see and hear these scenes make mistakes: a sunset as fire, a fountain as rain, ride noise as the sea. Look at every lane before a programme goes to an audience.

## Try them on the devices

<div class="beside">

![](images/panel-effects-2.jpg)

| | |
|---|---|
| ⑧ | The venue's patch in use: how the DMX goes out, and how many kinds of devices |
| ⑨ | **Load a patch…** takes a patch file. **Venue…** opens the page where a patch is made ([chapter 13](13-venue.md)) |
| ⑩ | **Sound only, no patch.** Bass and vibration on this computer's sound output, no DMX |
| ⑪ | **Platforms.** The platforms that have devices of their own, such as a fan for each |
| ⑫ | **Hold the levels while paused.** Keeps the level under the playhead on the device, to set a fan or a light by eye |
| ⑬ | How long and how strongly **Fire** switches a device on |
| ⑭ | Every device: its DMX address, its level, whether a limit holds it back, and **Fire** |
| ⑮ | Whether anything is being sent |

</div>

1. Clear the room of people who do not expect fog, water, heat, scent or flashing light.
2. Load the patch.
3. Press **Live** above the timeline (`Ctrl+L`). Before it sends to real devices the Editor asks. A red sign at the top of the window shows that it is on.
4. Click **Fire** beside a device: the quickest way to find out what is where.
5. Press `Space`. The effects run with the film, with the same limits and the same lead times as in the show.
6. **Blackout** (`Ctrl+B`) stops the film and switches everything off. **Live** again ends it.

With a patch for ESP32 boards a second table lists the boards and whether each one answers. A board that does not answer is left out; the rest plays.

## Effects in files

At the end of the panel:

| | |
|---|---|
| **Import effects (.fx.json or .motion)…** | Takes the effects of another programme into this one |
| **Export the effects (.fx.json)…** | Writes the effects alone, to use them again |
| **Check a file's effects against a venue…** | What a venue's limits do to a finished file |
| **Play a file's effects on the devices…** | Without motion and without the theatre |
| **Put effects into a motion file…** | Joins the two |
| **Copy the effects out of a motion file…** | The other way round |
| **Remove the effects from a motion file…** | Motion only |

## What works

- Use fewer and shorter effects than seem right at the desk. In a headset nobody sees them coming.
- Leave pauses. The second splash surprises nobody.
- Fans need half a second and fog needs several. The venue's patch sends them earlier; on the timeline put the cue where it should be __felt__.
- Water, rain and scent are remembered longer than they last.
- Try the programme with colleagues before the public.
