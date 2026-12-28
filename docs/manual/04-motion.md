# Edit, step 2: Motion

Choose the platform, set how strongly it moves, and draw what is missing by hand. Everything you change is worked out again by itself.

![The Motion page](images/motion.jpg)

| | |
|---|---|
| ① | **Update the motion** (`Ctrl+R`) works it out again. Up to ten minutes of film that happens by itself, half a second after a change |
| ② | **Next: effects** |
| ③ | The platform. Its actuators are green, and turn orange and red towards the ends of their travel |
| ④ | How much of the limits is in use at the playhead |
| ⑤ | **Curves** (`C`) shows the motion as curves, in millimetres and degrees |
| ⑥ | The motion lanes: *Intensity* and one for each axis |
| ⑦ | The panel, below |

## The six axes

| Lane | Movement | Points above the middle mean |
|---|---|---|
| *Surge* | forward and back | forward |
| *Sway* | to the side | to the left |
| *Heave* | up and down | up |
| *Roll* | tilts to the side | right side down |
| *Pitch* | nose up and down | nose down |
| *Yaw* | turns | nose to the left |

The faint line in a lane is what the platform does on that axis. The full height of the lane is the full travel. The number beside the name is the position at the playhead.

A platform with fewer axes, a seat on three actuators for example, leaves the others out. The Editor says so when you click the lane.

## The panel: platform and strength

<div class="beside">

![](images/panel-motion-1.jpg)

| | |
|---|---|
| ① | The platform the motion is made for: actuators, axes, travel up and down, tilt |
| ② | **Choose a file…** takes a platform profile (`.toml`). **Examples** opens the *Platforms* page with 47 ready-made ones |
| ③ | **Everything.** How strongly the motion from the film moves the platform. 1 is as worked out, 0 is still, 3 is the most |
| ④ | The same for each axis |
| ⑤ | **All turning.** Roll, pitch and yaw together |

A programme is made for one platform. Its limits always apply: a stronger setting makes the small movements larger, and the large ones stop at the limit.

After you have chosen another platform the motion is worked out for it by itself. Then check again.

</div>

## The panel: character and drawing by hand

<div class="beside">

![](images/panel-motion-2.jpg)

| | |
|---|---|
| ⑥ | **Lean into long accelerations.** A slow tilt lets the rider feel a long push that the short travel cannot give |
| ⑦ | **Largest lean.** The most it tilts for that |
| ⑧ | **Strongest push.** The acceleration that a full movement stands for |
| ⑨ | **Return to the middle.** Higher: the platform comes back sooner. Lower: long movements last longer |
| ⑩ | **Shaking.** The fine shaking of the camera |
| ⑪ | **Knocks.** Sudden jolts |
| ⑫ | **Fade in and out.** At the beginning and the end of the film |
| ⑬ | Fourteen ready-made movements. A press puts one at the playhead |
| ⑭ | **Remove everything drawn by hand** |

</div>

Under **More**, at the end of the panel:

| | |
|---|---|
| **Analyse the video again, leave the effects as they are** | For another format or width, when the effects are finished |
| **All settings of the analysis…** | Every number, as text |
| **Check a motion file against a platform…** | Does a finished file suit another platform? |
| **Dry run on a simulated platform…** | Plays a finished file through the limits, without hardware |

## Good settings to begin with

| Film | Try |
|---|---|
| Ride, roller coaster, racing | leave everything as it is; lower **Everything** if *Check* shows many limits |
| Flight, drone | lean on, **All turning** 0.6 to 0.8, **Shaking** 0.3 |
| Boat, balloon | **Return to the middle** lower, **Shaking** 0 |
| Walking | **Everything** 1.5; a few movements by hand |
| Children, first-time riders | **Everything** 0.5 to 0.7, **Knocks** 0.5 |

These are starting points, not measured values. Sit on it, or let a colleague sit on it, before the public does.

## Draw by hand

What you draw is added to the motion from the film. 100 % is the full travel of the axis.

1. Move the playhead to the moment, for example the edge of the drop.
2. Press **Drop** under **Draw by hand**. Three points appear on the *Heave* lane.
3. Drag the points: apart is slower, further from the middle is stronger. Double-click the lane to add a point, `Del` removes one.
4. `Space` plays it. After half a second the faint line shows what the platform really does with it.

| Movement | Axis | What it does |
|---|---|---|
| **Jolt** | heave | a short push up, 0.9 s |
| **Drop** | heave | falls, then comes back, 1.5 s |
| **Lift and hold** | heave | up, stays 1.5 s, down again |
| **Shake** | heave | a gentle tremble, 1.5 s |
| **Bank left**, **Bank right** | roll | leans, stays 1.2 s, comes back |
| **Nose up**, **Nose down** | pitch | climbs or dives, stays 1.2 s, comes back |
| **Launch**, **Brake** | surge | a push into the seat, or out of it, 2 s |
| **Swerve left**, **Swerve right** | sway | a quick step aside, 1.5 s |
| **Turn left**, **Turn right** | yaw | turns, stays 1 s, comes back |

If a movement comes out smaller than you drew it, the platform cannot follow so fast: pull its points apart. For fast vibration use the *Seat vibration* lane, not the platform.

### Calm a passage, or strengthen it

The *Intensity* lane scales the motion from the film over time: 100 % is as worked out, 0 % is rest, 200 % is double. For a quiet passage, double-click four points: one before, two inside at 0 to 30 %, one after. What you drew by hand is not scaled.

> [!TIP]
> Motion drawn by hand alone, for a film from a tripod: on *Video* switch **Motion from the camera's movement** off, analyse, then draw.

## The curves

![The motion as curves: travel, turning, and how much of the limits is used](images/curves.jpg)

**Curves** (`C`) replaces the timeline. On top the travel in millimetres, in the middle the turning in degrees, below how much of the speed, acceleration and jerk limits is in use, in percent. The coloured bands show what kind of movement was found: grey is calm or handheld, blue a vehicle, green a flight, amber fast and rough, red a cut. Drag the vertical line to move the playhead. `C` brings the timeline back.
