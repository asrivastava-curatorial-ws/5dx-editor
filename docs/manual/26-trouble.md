# When something does not work

Find what you see, and do what stands beside it. The full list, with the messages of every service, is `docs/TROUBLESHOOTING.md`.

## Installing and starting

| You see | Do |
|---|---|
| `Unable to locate package 5dx-editor…deb` | write `./` before the name of the file: `sudo apt install ./5dx-editor_6.0.0_amd64.deb` |
| a note about the user `_apt` and *unsandboxed* | nothing; the installation has worked |
| `5dx` starts an older version | `type -a 5dx` lists all of them. Remove the old one |
| the window does not open: *could not load the Qt platform plugin* | you installed from the source: `INSTALL.md`, section 3, lists the missing packages. The package for Ubuntu brings them |
| AppImage: a message about FUSE | `sudo apt install fuse3`, or start it with `--appimage-extract-and-run` |
| Windows warns about an unknown publisher | *More info*, *Run anyway*. The program is not signed |

## Film and analysis

| You see | Do |
|---|---|
| *cannot open … (unsupported container or codec)* | convert it: `ffmpeg -i film.mov -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac film.mp4` |
| almost no motion | the film is calm, dark, or from a tripod. Raise **Everything**, or draw by hand |
| motion the wrong way, or much too strong | the format is wrong: *Video ▸ Projection* and *Stereo*, then **Analyse again** |
| turns too strong in a flat film | **Width of view of a flat film** is wrong |
| no rain, although it rains in the film | too dark, too short, or behind the viewer. Add the cue by hand |
| rain, fire or fog where there is none | the model was wrong. Delete the cue |
| *has no sound track* | the film is silent. Take the bass from another file |
| the analysis takes very long | set **Width for the analysis** to 480, switch **Scenes for effects** off |
| the film is black or jerks, but the analysis works | the preview needs a strong computer for 8K. The programme is right all the same |

## Check and export

| You see | Do |
|---|---|
| *failed*, in red | lower **Everything**, or draw the movement slower |
| a movement drawn by hand comes out smaller | the platform cannot follow so fast. Pull its points apart |
| red marks under a cue | a limit of the device. Shorten the cue or move it |
| *No device here for …* | the patch has no such device. The cues are left out |

## Theatre

| You see | Do |
|---|---|
| *the Control Server does not answer*, *Connection refused* | the theatre is off. *Show ▸ Theatre*, **Start the theatre** |
| *address already in use* | another program has port 8080, often a stream or an older theatre. End it, or change **Port** while the theatre is off |
| a film is refused: checksum | the `.motion` file was made from another copy of the film. Analyse the copy you want to play |
| a film is refused: format | only `mp4`, `m4v`, `mov` and `ogv` |
| a flat film is shown as a sphere in the headset | it was added as 360°. Add it again under the same code and choose **Flat** under **Picture** |
| a platform stays *Offline* | *Motion* must be green. **More ▸ Read a log…**, `controller`, says why |
| a platform says `FAULT` | [chapter 20](20-larger-platforms.md#when-a-platform-stops-with-a-fault). After the reason is gone: **Stop** |
| the platform moves, but no fan and no fog | under *Effects* no patch is chosen, or **Effects off** is pressed, or it says *This film has no effects*: export the film again, with them |
| *Effects* is orange or red | the card *Effects* says why. The platforms and the film play without them |
| a player does not appear | another network, the firewall (`sudo ufw allow 8080/tcp`), or a setup file with the wrong address |
| a headset is behind the others | **Sync all**. If it happens often, the Wi-Fi is weak |

## 5Dx Player

| You see | Do |
|---|---|
| the picture is doubled, squeezed, or bent like a globe | press `F`, or the button at the top right of the controls, and choose how the film is stored |
| near things look far, the eyes get tired | the same place, **Swap left and right eye** |
| *This needs the FFmpeg program, which was not found* | the folder `ffmpeg` beside the player is missing. Unpack the whole archive again; on Ubuntu `sudo apt install ffmpeg` helps too |
| *the headset's decoder cannot open …* | the film is too large for this headset, or in a format it does not know: [chapter 22](22-headsets.md#what-it-plays) |
| a film jerks on a computer | *Settings*, **The graphics card decodes**: *Always*. `F3` says whether the picture was made smaller |
| the headset lists no films | they belong into its folder *Movies* or *Download*. Press **Allow** if the page asks, then **Look again** |
| *No headset answered, so the player runs in this window* | start SteamVR or Meta Quest Link first, then the player again |
| *No theatre answered* | is the theatre started? Same network? Without *client isolation*? `sudo ufw allow 47830/udp`. Or type the address |
| the player's pages stay away | in a theatre hold `Esc` or the menu button for a second. With *Visitors can only watch*, for five |
| anything else | the diagnostics, `F3`, and `player/TROUBLESHOOTING.md` |

## Platform and board

| You see | Do |
|---|---|
| no port in the list | another cable; many only charge. Then **Look again** |
| *Permission denied* on the port | from the source or the AppImage: `sudo usermod -aG dialout $USER`, then log out and in. The package for Ubuntu needs nothing |
| *no reply from the actuator controller* | wrong port, wrong kind of board, no firmware, or no power |
| *in use by another program* | the theatre, a live show or the Arduino program has the port. End it |
| everything moves, but wrongly | test each actuator alone, then each axis ([chapter 14](14-platforms.md#test-a-platform)) |

## Effects and sound

| You see | Do |
|---|---|
| a device flickers | two senders: the theatre, and **Live** or another computer. Switch one off |
| a device does nothing | **Fire** it. Then: is **Live** on? Address and mode on the device? Universe at the node? Cable, terminator? |
| *More ▸ Watch the DMX that arrives here…* shows nothing | another network, or the firewall: ports 5568 (sACN), 6454 (Art-Net) |
| the wrong device reacts | two devices have the same address, or the mode has another number of channels |
| a device stays on after the end | it holds its last value. Set it to go off when the signal is lost |
| flashes come slower than you made them | the limit of 3 a second. It is there for a reason |
| no bass | the wrong output, or none: *Venue ▸ Shakers ▸* **Set up…**, **Try it** |

## Live and interactive

| You see | Do |
|---|---|
| *Source stalled* from the beginning | the game does not send: its setting, the address of this computer, the port, the firewall |
| it moves the wrong way | *Watch what it sends*, then **Directions** ([chapter 10](10-live.md#the-first-time-with-a-game)) |
| a phone cannot open the seat page | the same network? A guest Wi-Fi keeps devices apart. Firewall: port 47020 |
| blocks do nothing | the notes below the drawing, then **Run ▸ Check this show**. Seats move only while the session runs |

## Streaming

| You see | Do |
|---|---|
| the page opens, but the film does not play | **Will browsers play it?**, then **Make a video ready** |
| it starts late or stops again and again | the network. **Test the network**, or a smaller copy |
| VR in the headset's browser is greyed out | it needs https: **More ▸ Certificate for https** |
| no sound on a phone | tap **Join** on the page; browsers do not play sound without a tap |

## Tell what is wrong

If nothing here helps, these three things say most:

1. *Help ▸ About*: the version.
2. The text on *Output* of the page, all of it. Select it and copy it.
3. For the theatre: *More ▸ Read a log…*, once `server` and once `controller`.
