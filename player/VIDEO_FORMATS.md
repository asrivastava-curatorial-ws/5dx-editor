# 5Dx Player — Video formats

What the player plays, where, how, and how to encode it. A combination that is not marked as
supported below is **not** supported. The Control Server checks its own rules when a programme is
added (check `player_support`); see "The Control Server's check" at the end.

## Layouts

A programme's layout is set at the server: projection `flat` | `180` | `360`, stereo `mono` | `sbs`
| `ou` (the Editor guesses them from the file when it is added). Conventions:

* **Equirectangular (180/360):** the centre of the image is straight ahead, longitude grows to the
  right, the top edge is straight up. A 180 image covers −90°…+90° horizontally; behind is black.
* **SBS (side-by-side):** left eye in the left half. **OU (over-under):** left eye in the top
  half. Files made the other way round: `swap_eyes: true`.
* **Flat 3D:** full SBS frames are at least 3:1 (each eye w/2 × h), narrower ones half SBS
  (stretched back); full OU frames are at most 1:1, otherwise half OU. Override with `flat_aspect`.
* On a **screen** (mode `flat`) a stereo programme shows its left eye; a 180/360 programme shows the
  view straight ahead, and dragging the picture looks around. In mode **dome** a 180/360 programme
  becomes a fisheye picture (CONFIGURATION.md, "Mode dome").

## What plays where

| Layout | Headset: `.mp4` | Headset: `.ogv` | PC: `.mp4` (H.264), `.mkv`/`.webm` (VP8/VP9) | PC: `.ogv` |
|---|---|---|---|---|
| 2D (flat mono) | ✔ hardware decoder | ✔ | ✔ | ✔ |
| 3D SBS / OU (flat) | ✘ | ✔ | ✔ | ✔ |
| 180 mono | ✔ hardware decoder | ✔ | ✔ | ✔ |
| 180 SBS / OU | ✘ | ✔ | ✔ | ✔ |
| 360 mono | ✔ hardware decoder | ✔ | ✔ | ✔ |
| 360 SBS / OU | ✘ | ✔ | ✔ | ✔ |

"PC" means the Windows and Linux builds, which contain the FFmpeg add-on (BUILDING.md). A PC
build without it plays `.ogv` only.

**A theatre with headsets and PCs:** every player plays the same file, so choose what all of them
play: mono → `.mp4` (H.264); stereo → `.ogv`.

### Headset: the hardware decoder (compositor backend)

* Android with an OpenXR runtime that has `XR_KHR_android_surface_swapchain` (Meta Quest, Pico).
  The OpenXR vendors add-on is in the APKs; on Quest it also sets the picture's orientation.
* Codecs: whatever the headset's `MediaPlayer` decodes: H.264 High everywhere, H.265 (HEVC) on
  Quest 3 and Pico 4. Audio AAC.
* Mono only: the decoder draws into a surface of an OpenXR composition layer, which the headset
  shows to both eyes. Stereo programmes therefore use `.ogv` on a headset.

### Godot's player (builtin backend): Theora everywhere, MP4 on a PC

* **Ogg Theora (`.ogv`)** is decoded by Godot itself, on the processor, on every platform. On a
  standalone headset high resolutions cost frame rate; start with these sizes at 30 fps and check
  drift and frame rate on the headset (diagnostics panel): 2560×1280 for 360 mono, 2048×2048 for
  360 OU (1024 per eye), 3840×1080 for 3D SBS. Audio: Vorbis.
* **MP4, MKV, WebM on a PC** go through the FFmpeg add-on (EIRTeam.FFmpeg), also on the processor
  (several threads). Its FFmpeg is built with these decoders only:
  * video **H.264**, **VP8**, **VP9**, MPEG-4 Part 2 - **not H.265 (HEVC) and not AV1**
  * audio AAC, MP3, Vorbis, Opus
  * containers MP4/MOV/M4V, Matroska (`.mkv`), WebM

  A 4K (3840×1920) H.264 360 video at 30 fps needs a current 4-core processor or better; check
  the diagnostics' drift and resyncs on the PC that will play it.
* Every layout: the shader `video_projection.gdshader` shows each eye its half (`VIEW_INDEX`).

## Encoding

FFmpeg (FOSS). Keep a constant frame rate; trim the start and the end exactly (every player and the
motion profile use the programme's duration).

**MP4 (H.264): headsets (mono) and PCs (every layout)**

```sh
ffmpeg -i master.mov -c:v libx264 -profile:v high -preset slow -crf 18 -pix_fmt yuv420p \
       -g 60 -movflags +faststart -c:a aac -b:a 192k programme.mp4
```

H.265 gives better quality per bit on Quest 3 / Pico 4, but **PCs cannot play it**: use it only in a
theatre of headsets.

```sh
ffmpeg -i master.mov -c:v libx265 -preset slow -crf 20 -pix_fmt yuv420p -tag:v hvc1 \
       -g 60 -movflags +faststart -c:a aac -b:a 192k programme.mp4
```

**Ogg Theora: any layout on every player** (FFmpeg with libtheora and libvorbis:
`ffmpeg -encoders | grep -E 'theora|vorbis'`)

```sh
ffmpeg -i master_ou.mov -c:v libtheora -q:v 7 -g:v 64 -c:a libvorbis -q:a 6 programme_ou.ogv
ffmpeg -i master_ou.mov -vf scale=2048:2048 -c:v libtheora -q:v 7 -g:v 64 -c:a libvorbis -q:a 6 programme_ou.ogv
```

A short keyframe interval (`-g`) makes resynchronisation and joining late faster; do not go above
128 for theatre programmes.

## The Control Server's check

The Control Server of 5Dx Editor 5.1.0 allows `.mp4` and `.ogv` for mono programmes and only
`.ogv` for stereo ones (`mono_containers`, `stereo_containers` in its `[content]` settings), because
it plans for headsets. Stereo `.mp4` - which PCs could play - is therefore refused there, and
`.mkv`/`.webm` too. For stereo, encode `.ogv`.

## Not supported

* H.265 and AV1 on PCs; stereo MP4 on headsets.
* Streaming (HLS/DASH/URLs): programmes are always stored on the player before they play.
* EAC/cubemap and 6DoF video; fisheye *source* files as 180/360 (a domemaster file is shown as a
  flat programme, as it is).
* Ambisonic or head-tracked audio: the sound is stereo or mono, as decoded.
