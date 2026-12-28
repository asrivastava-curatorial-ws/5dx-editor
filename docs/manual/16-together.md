# Film, motion and effects at the same moment
<!-- part: How it works -->

The picture drops, the seat drops, the fan blows: they come from different devices, and still they belong together. This chapter says how that works, and how one button starts it all.

## One clock for everybody

<!-- svg: images/together.svg -->

The show service is the part of the theatre that drives platforms and effects; **Start the theatre** starts it together with the server.

Nobody sends "now". The Control Server says "number 1 starts at 20:15:03", a few seconds ahead. Every device has the same clock and its own copy of what it needs. At that moment each one begins by itself.

| When | What happens |
|---|---|
| you press **Play** | every player opens the film, the show service opens the motion file. The platform waits in the middle |
| all of them are ready | the server names the moment: three seconds from now |
| the film begins | picture and sound in every headset and on every screen, effects, shakers. The platform joins gently, within a second |
| while it runs | a player that is a little behind plays up to 3 % faster until it is right; more than a quarter of a second off, it jumps. Platform and effects read the programme for this very moment: 100 and 40 times a second |
| **Pause** | everything stops at the same picture, half a second later. Effects go off, the platform waits |
| **Resume** | one second later all go on together |
| **Stop** | the screens turn black, the effects go off, the platform goes to the middle |
| the network fails | the film goes on. The platform follows for ten more seconds, then it goes to the middle |

## Sent earlier, felt together

A fan needs time to spin up, fog needs time to come. That is why the command goes out before the moment on the film.

<!-- svg: images/lead.svg -->

On the timeline you put the cue where it should be __felt__. How much earlier a device needs its command stands in the venue's patch, in the field **Send earlier by** of that device. Another venue with a slower fan has another number there; the programme stays the same.

## Three ways to play a film with effects

| You want | Picture and sound | Platform | Fans, fog, light, shakers | Where |
|---|---|---|---|---|
| to try the effects at the desk | picture in the Editor, without its sound | on the screen only | yes | *Edit ▸ Effects*, **Live** |
| __the full show__ | headsets, screens | yes | yes | *Show ▸ Theatre*, below |
| to try a film that has no programme yet | a window on this computer, without its sound | yes | a few | below: *A film played live* |

A stream can join the full show: phones and tablets then have the same film at the same moment ([chapter 12](12-stream.md#together-with-the-theatre)).

## The full show

The theatre runs everything: the film in every headset and on every screen, the platforms, fans, fog, light and shakers.

### Prepare it, once

1. *Show ▸ Venue*: put your devices into a patch, and save it, for example as `5Dx/venue.toml` ([chapter 13](13-venue.md)).
2. *Show ▸ Theatre*: **Add…** your platform ([chapter 9](09-theatre.md#add-a-platform)).
3. Under *Effects* press **Choose…** and take the patch.
4. **Start the theatre**, then **Add a video…** with its `.motion` file.

### Run it

1. **Start the theatre**. The signs *Server*, *Motion* and *Effects* ① turn green.
2. Choose the film, press **Play** ②. Picture, platform, fans, fog and shakers begin together.
3. Under *Effects* ③ stands what is on at this moment. **Effects off** ④ darkens all of it at once; film and platform go on.
4. **Stop** at the end, and **Switch off** at the end of the day.

![The full show: film, platform and effects from one button](images/full-show.jpg)

The same in a terminal:

```bash
5dx theatre effects ~/5Dx/venue.toml     # once
5dx theatre up                           # server, platforms, effects
5dx theatre play 1
5dx theatre effects --off                # and --on
5dx theatre down
```

> [!WARNING]
> **Effects off** is a button in a program, not an emergency stop. Pumps, valves, fog, heat and strobes need the one that takes their power away ([chapter 21](21-effect-devices.md)).

When you change the patch on *Venue* and save it, the theatre takes the new one at once, or after the show that is running.

## Shakers

They play the bass of the film and the *Seat vibration* lane as a sound of its own, beside the film's sound. It comes from a sound output of the show computer, or from an ESP32 board at each platform. *Venue ▸ Shakers ▸* **Set up…** switches it on and chooses the output, once ([chapter 13](13-venue.md#shakers)). From then on they run with every show.

The film's own sound comes from the headsets and screens, never from the show computer.

## Bring it into step

Film and clock are right from the beginning. What differs is how fast your devices are. Measure once, in this order, always against the picture:

| | What to look at | Where the number goes |
|---|---|---|
| 1 | Platform: film the screen and the platform together with a phone in slow motion. Take a hard drop | *Theatre ▸ More ▸* **Bring the platforms into step…**, 0 to 200 ms |
| 2 | Fans, fog, water: when does somebody in the seat feel it? | *Venue*, the device, **Send earlier by** |
| 3 | Shakers: against a clear hit in the film | *Venue ▸ Shakers ▸* **Set up…**, **Play earlier by** |
| 4 | A screen that is late by itself, as many televisions are | switch it to its *game* mode first |

*Stream ▸ More ▸* **Test video** makes a film with a counter and a flash. Played on two screens, it shows at a glance whether they agree.

## A film played live

The live show can also take a film. It works out the motion while the film plays, and shows the picture a third of a second late, so that both fit. No programme is made, and nothing has to be exported.

1. *Show ▸ Live*, **Run**. Under **Source** choose *Screen, capture card or video stream*.
2. Open **More settings**: under **File** choose the film, under **Venue patch** your patch, and set **Show in a window** to *yes*.
3. Leave **Simulated platform** on for the first time. **Start**.

![A film played live: the picture, the motion worked out from it, and the effects](images/film-live.jpg)

Press `F` for the full screen and `H` to hide the panels; `Q` ends it.

| | A programme | A film played live |
|---|---|---|
| Motion | worked out with the whole film known, smoother | worked out as it comes, rougher |
| Effects | everything on the timeline | air blasts and vibration; rain, fog and others only with `scenes = true` in the settings file |
| Sound of the film | yes | no, play it from somewhere else |
| By hand | you can change everything | nothing |
| Headsets | yes | no, one window |

For an audience make a programme. This way is for a quick look at a film, and for pictures that exist only now: a camera, a console, a stream.
