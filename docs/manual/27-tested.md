# What was tested, and what was not

Read this before you rely on something. Everything was tried on Linux, on computers, with simulated boards, headsets and games. No hardware was connected.

## Tried, and works

| | How |
|---|---|
| The Editor | every page, button and function, run by a program that presses them; in the same way the ten minutes of chapter 1 and the full show of chapter 16 |
| The package for Ubuntu | built, installed on Ubuntu 24.04, used by an ordinary user, removed |
| From film to file | 360° rides, flat films and test films; the picture model with a thousand sample pictures |
| The theatre | server, a platform on servo arms whose board is simulated, two simulated headsets, fans and fog as real DMX packets, all from one start: headsets within 40 ms of the clock, effects within 60 ms of their place |
| 5Dx Player on Linux | every page and button; films in H.264, H.265, VP9 and Theora; all nine ways to store a film, compared picture by picture; joining a theatre and playing in step with it, 2D and 3D; the headset's pages in a simulated headset |
| The Arduino and the ESP32 firmware | the same source text, built as a program for the PC and driven over a simulated cable and a real network connection |
| Shakers | the sound output of a computer without a sound card, recorded: the bass of the film exactly, 0.03 s after its place; with **Play earlier by** 30 ms, 0.01 s |
| DMX over the network | real packets, compared picture by picture with the programme |
| Live shows | packets built from the published descriptions of each game; a picture grabbed from the screen |
| Interactive shows | simulated players and a simulated game; the pages for phones in a browser |
| Streaming | fifty simulated viewers; four Chromium browsers in step |

## Not tried

| | What that means for you |
|---|---|
| Any Arduino or ESP32 board | the firmware has not been loaded on a real board. If the upload stops with an error, send the text |
| Any servo, motor, cylinder or platform | directions, travel and speed are for your first test to show, one actuator at a time |
| Any effect device, DMX node, USB DMX interface, sound card, amplifier or shaker | fire every device alone first. What the fixture library says about a device is what its file says |
| Any real headset | the player was written for them after Meta's, Android's and Godot's documents, and tried with a simulated one. Try one headset before you buy ten. If a film does not play, send what the player says |
| 5Dx Player on Windows | the workflow on GitHub starts it there and plays a film; nobody has looked at it |
| Any real game or console | check the directions once for each game |
| A theatre that starts with the computer (chapter 23) | done once by hand, not by a real login. Start the computer again and look at the web page |
| Streaming to real phones and headsets, over a real Wi-Fi | **Test the network** in your room |
| The Windows program and the AppImage | they are built on GitHub; nobody has gone through them by hand |
| Ubuntu 25.04 and later, Linux Mint, Debian | everything they need has the same names there, but it was not installed |

## Known limits

- The effect models make mistakes. Every programme needs somebody who looks at it.
- A film is analysed at about its own speed on two cores. There is no use of a graphics card.
- The Editor's own theatre is for one computer with its platforms. Several show computers need the services.
- Grabbing the screen for a live show works under X11, not under Wayland.
- The sound of a film is stereo in the player; it does not turn with the head.
- Gran Turismo 7 is experimental: its maker does not publish the format.

## No safety function

Nothing in this program is a safety function: not the limits, not **Stop**, not **Hold**, not **Effects off**, not **Blackout**, not the check. Safety is made of an emergency stop that takes the power away, of end stops, of a mechanical design that somebody has calculated, and of people who look.
