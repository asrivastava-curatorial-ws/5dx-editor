# 5Dx Player — Film formats

What the player plays, where, how, and how to encode a film for it.

## Layouts

A film is stored in one of nine layouts: projection `flat` | `180` | `360`, times `mono` (2D) | `sbs` (3D,
side by side) | `ou` (3D, over-under, also called top-bottom).

* **180/360 (equirectangular)**: the middle of the picture is straight ahead, the upper edge straight up. A
  180 picture covers the front half; behind it is black.
* **SBS**: the left eye is in the left half. **OU**: the left eye is in the upper half. Films made the other
  way round: *Swap left and right eye* (own films), `swap_eyes: true` (a theatre's).
* **Flat 3D**: a side-by-side picture of at least 3:1 holds two full pictures, a narrower one two squeezed
  ones, which are stretched back; over-under likewise (at most 1:1 is full). `flat_aspect` overrides it.
* **On a screen** a 3D film shows its left eye, and a 180/360 film the view straight ahead: drag it to look
  around. In mode `dome` a 180/360 film becomes a fisheye picture (CONFIGURATION.md).

**Own films**: the player finds the layout by itself, in this order: what the file says (the boxes `st3d` and
`sv3d`, the older spherical XML, Matroska's `StereoMode` and `Projection`, VR180 cameras' meshes), the words in its
name (`360`, `180`, `VR180`, `SBS`, `LR`, `OU`, `TB`, `HSBS`, `3D`, `mono` …), its shape (2:1 is 360, 1:1 from 2160
lines on is 360 over-under, more than 3.2:1 is side by side). The viewer's choice is remembered for that film.
**A theatre's programmes**: the layout is set at the server when a programme is added (the Editor guesses it).

## What plays where

| | Computer (Windows, Linux) | Headset (Quest, Pico) |
|---|---|---|
| All nine layouts | ✔ | ✔ |
| Files | MP4, MOV, M4V, MKV, WebM, TS, M2TS, AVI, MPG, WMV, FLV, MXF, OGV | MP4, MOV, M4V, MKV, WebM, TS, OGV |
| H.264 | ✔ | ✔ safe up to 4096 × 2048 at 60 pictures a second |
| H.265 (HEVC) | ✔ | ✔ for larger pictures, on a Quest 3 up to 8192 × 4096 at 60 |
| VP9 | ✔ | ✔ |
| AV1 | ✔ | Quest 3 only |
| ProRes, MPEG-4, Theora … | ✔ | `.ogv` (Theora) only |
| HDR (HDR10, HLG) | plays, without tone mapping: pale colours | as the headset's decoder shows it |
| Sound | AAC, MP3, Opus, Vorbis, AC-3, PCM … as stereo | what Android plays, as stereo |

The headset figures come from Meta's documents and from other players; they were not measured with this
one. The headset's decoder decides, and the player says so when it refuses a film.

**A theatre with headsets and computers** plays the same file on all of them: MP4 with H.264, or H.265 for
large pictures. 3D films need no special format any more: `.ogv` was necessary up to 5Dx Player 5.1.

## How a film is played (`video_backend`)

The player takes the first way that works, and tries the next one if a film does not open:

* **`ffmpeg`** - a computer. The FFmpeg program in the folder `ffmpeg/` beside the player (otherwise the
  computer's own, or `ffmpeg_program`) decodes; the player draws the pictures and plays the sound. The film's
  own size is kept; if the computer cannot keep up, the picture is made smaller step by step, down to 1280
  wide, and the diagnostics (`F3`) say so. `hardware_decoding`: with `auto` the graphics card decodes large
  H.265, VP9 and AV1 films (more than 4K at 40 pictures a second). A repeating film goes on without a gap.
* **`texture`** - a headset. Android's MediaPlayer - the headset's hardware decoder - draws into a texture,
  and the player shows each eye its part. Every layout.
* **`compositor`** - a headset. The same decoder draws into a layer of the headset's own system (OpenXR). A
  little sharper, but both eyes see the same: 2D films only. It is tried when `texture` fails.
* **`builtin`** - everywhere. Godot's own decoder for Ogg Theora (`.ogv`), on the processor.

`"video_backend": "compositor"` and so on in `config.json` allows only that one.

## Encoding

FFmpeg does everything. Keep a constant frame rate, and use the exported film's exact file in the theatre: its
motion file belongs to it.

**H.264, for every player** (up to 4096 × 2048)

```sh
ffmpeg -i master.mov -c:v libx264 -profile:v high -preset slow -crf 18 -pix_fmt yuv420p \
       -g 60 -movflags +faststart -c:a aac -b:a 192k film.mp4
```

**H.265, for large pictures** (5760 × 2880, 3840 × 3840 …)

```sh
ffmpeg -i master.mov -c:v libx265 -preset slow -crf 20 -pix_fmt yuv420p -tag:v hvc1 \
       -g 60 -movflags +faststart -c:a aac -b:a 192k film.mp4
```

Good sizes for a headset: 3840 × 1920 (360 2D), 3840 × 3840 (360 over-under), 5760 × 2880 (180 side by side), at
30 or 60 pictures a second and 25-60 Mbit/s. `-g 60` or less makes jumps quick. Put the layout into the name -
`Reef_360_TB.mp4` - and every player shows it right.

**Ogg Theora**, if nothing else can be used (the colour matrix must be Rec. 601, which Godot's decoder assumes):

```sh
ffmpeg -i master.mov -vf "scale=out_color_matrix=bt601" -c:v libtheora -q:v 7 -g:v 64 \
       -c:a libvorbis -q:a 6 film.ogv
```

## The Control Server's check

The Control Server of 5Dx Editor 6.0.0 takes `.mp4` and `.ogv`, 2D and 3D (`mono_containers` and
`stereo_containers` in its `[content]` settings). If players older than 6.0 are still in use, set
`stereo_containers = ["ogv"]` there: they cannot play a 3D `.mp4` in a headset.

## Not supported

* Streams and web addresses: a film is always a file on the device.
* Cube maps, EAC, fisheye *source* films as 180/360, 6DoF films. (A domemaster file plays as a flat film.)
* Head-tracked (ambisonic) sound: it plays as plain stereo. Subtitles.
* Copy-protected films.
