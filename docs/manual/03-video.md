# Edit, step 1: Video
<!-- part: Make a programme -->

Open a film, say what kind of picture it is, and let the Editor work out the rest.

## The Start page

![The Start page](images/start.jpg)

| | |
|---|---|
| ① | **Open a video…** A film to make a programme from. Projects, motion files and recorded sessions open here too |
| ② | To *Theatre*: films by code, headsets and platforms |
| ③ | To *Live*: a game moves the platform |
| ④ | To *Interactive*: seats that take part |
| ⑤ | To *Stream*: a film for phones and browsers |
| ⑥ | To *Platforms*: 47 ready-made ones and yours |
| ⑦ | To *Venue*: fans, fog, light and shakers |
| ⑧ | The files used last. A click opens one |
| ⑨ | **How to make a programme**: the short guide in the program |
| ⑩ | **See it move without a game or a video**: the demonstration |

## The Video page

<div class="small">

![The Video page of a film that has just been opened](images/video.jpg)

</div>

① **Open another…** takes another film. ② **Analyse the video** starts the work; afterwards it is called **Analyse again**, and **Next: motion** stands beside it. ③ is the film, ④ your platform at rest, ⑤ the panel:

<div class="beside">

![](images/panel-video.jpg)

| | |
|---|---|
| ① | The file: size of the picture, pictures a second, length |
| ② | **Projection.** What the picture shows: **Flat** is an ordinary film, **180°** the half in front of you, **360°** all around |
| ③ | **Stereo.** How many pictures: **Mono** has one, **Side by side** and **Top/bottom** have one for each eye |
| ④ | **Motion from the camera's movement.** Off: the platform moves only where you draw |
| ⑤ | **Scenes for effects.** Looks for rain, fog, fire, bubbles, snow, forest, sea, flowers and splashing water. Off: a little faster, and only wind, vibration, air blasts and strobe are drafted |
| ⑥ | **Programme number.** The code of this programme in the theatre: *Play 1* plays number 1. Every programme needs its own |
| ⑦ | **Motion samples per second.** 100 is usual |
| ⑧ | **Width for the analysis.** The picture is looked at in this width. 640 is usual; more is slower and rarely better |
| ⑨ | **All settings of the analysis…** Every number there is, as text |

</div>

### Is the format right?

It is guessed from the shape of the picture, and the guess can be wrong. Look before you analyse.

| Picture, width to height | Guess |
|---|---|
| 2 : 1 | 360°, mono |
| 4 : 1 | 360°, side by side |
| 1 : 1 | 180°, mono; with 2160 lines or more: 360°, top/bottom |
| anything else | flat, mono |

<div class="beside">

![](images/panel-video-flat.jpg)

For a flat film a slider appears: **Width of view of a flat film**. It says how many degrees the camera saw from left to right.

- 65° is a phone
- 75° is an ordinary camera
- 90° to 120° is an action camera

A wrong width makes turns too strong or too weak.

</div>

## Analyse the video

One press does all of this, on your computer:

| Step | What happens |
|---|---|
| Picture | The film is played once from beginning to end. The Editor follows points in the picture, finds the cuts, and works out how the camera moved and turned |
| Scenes | Once a second a picture is shown to a model that recognises rain, fog, fire and the others. A second model listens to the sound |
| Sound | The low part of the sound becomes the bass track |
| Motion | The camera's movement becomes movement for a seat, and is brought inside the limits of your platform |
| Effects | Every effect lane that is still empty gets a draft |
| Check | Every limit of the platform is checked |

- Time: a film of 32 seconds took 40 seconds on two cores; two minutes of 360° took about four minutes. More cores are faster.
- **Stop**, in the bottom line, ends it. Everything is then as it was before.
- Analysing again keeps what you have made: a lane with something on it is left alone. One `Ctrl+Z` takes a draft back.
- The film must be the final file. Its checksum goes into the `.motion` file, and the theatre refuses a motion file that was made from another copy, even one that looks the same.

> [!TIP]
> For the theatre the film must be an `mp4`, `m4v`, `mov` or `ogv`. An `mkv`, `webm` or `avi` can be analysed, but not added there. Convert it __before__ the analysis: `ffmpeg -i film.mkv -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac film.mp4`

### Which films work well

| Film | What to expect |
|---|---|
| Rides, roller coasters, driving | strong, clear motion |
| Drone, flight | long leaning turns; keep the lean on and the shaking low |
| Walking, handheld | calm on purpose; add a few movements by hand |
| Many cuts | the motion fades over each cut |
| Tripod, titles, stills | nothing automatic; draw the motion by hand |
| Very dark, or no detail (sky, water, snow) | little or uncertain motion |

## Opening something else

### A finished motion file

Its motion is fixed and shown on six lanes. Effects can be added, changed and exported again. **Attach a video for the preview…** puts the film beside it.

### A recorded session

The Editor asks for the film of the session, makes a programme for the platform chosen on *Motion*, and opens it. [Chapter 10](10-live.md#from-a-recording-to-a-programme) has the details.
