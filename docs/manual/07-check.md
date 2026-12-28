# Edit, step 4: Check and export

The Editor plays the programme on paper: the motion against the limits of the platform, the effects against the limits of the devices. Then you write one file.

![Check and export](images/check.jpg)

| | |
|---|---|
| ① | **Check again.** It also runs by itself a moment after every change |
| ② | **Export .motion…** (`Ctrl+E`) |
| ③ | The motion: every quantity, its value, its limit |
| ④ | The effects: every device, how long it is on, and where a limit steps in. A click on a row goes there |
| ⑤ | The same as text, to copy |
| ⑥ | What will be in the file |
| ⑦ | **Effects only (.fx.json)…** writes the effects alone |
| ⑧ | **Add it to the theatre**, together with its film |
| ⑨ | **Dry run**: plays the file on a simulated platform |
| ⑩ | **Another platform**: does this file suit it? |

## Motion: passed or failed

**Passed** means that every number is inside the limits of the platform's profile. The Editor brings the motion inside them by itself, so it is nearly always passed.

**Failed** names the quantity in red. Lower **Everything** on *Motion*, or make a movement drawn by hand slower. Do not raise the limits of the profile to make a film pass: they are there for the machine.

> [!WARNING]
> A pass is a comparison of numbers with the profile. It is not a certificate of passenger safety, and it is only as good as the numbers in the profile.

## Effects: shortened by a limit

| It says | Meaning | What you can do |
|---|---|---|
| *as asked* | plays as you made it | nothing |
| *maximum on-time −4.0 s* | the last 4 seconds of the cue are cut | shorten it, or make two cues with a pause |
| *cool-down* | the cue begins too soon after the one before | move them apart |
| *duty limit* | the device has run enough in this minute | move them apart |
| *show total reached* | the device has run enough in this show | fewer or shorter cues |
| *No device here for …* | this venue has none: the cues are left out | nothing; another venue may have one |

The show runs either way. But a cue that is cut is a cue the audience does not get.

Without a venue's patch the usual limits are used ([chapter 5](05-effects.md#what-each-effect-does)). With the patch loaded, the check knows the real devices and their own limits.

## Export

One `.motion` file has everything: motion, vibration, bass, effects. Any theatre can play it, and leaves out what it has no device for.

- Save it beside the film. The theatre asks for both.
- The **Programme number** from the *Video* page is its code in the theatre.
- Export again after every change. The project (`.5dx`) is for you, the `.motion` file is for the show.

## What next

1. **Dry run**, if you want to see numbers: it plays the file through the whole pipeline and says how often a limit had to step in.
2. *Show ▸ Theatre*: press **Start the theatre**, then **Add a video…**. The film and the file are filled in ([chapter 9](09-theatre.md)).
3. Or give the two files to the theatre's computer.
