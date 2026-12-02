# Third-party components of 5Dx Player

| Component | Used for | Licence | In which builds |
|---|---|---|---|
| Godot Engine 4.7.2 and its export templates | the engine | MIT; its own third-party parts (among them the Khronos OpenXR loader, Apache-2.0, and libtheora/libvorbis/libogg, BSD) are listed in Godot's `COPYRIGHT.txt` | all |
| 5Dx plug-in (`addons/fivedx`) of 5Dx Editor | the interactive hub (questions, seat buttons, `FiveDx`) | MIT | all |
| EIRTeam.FFmpeg, release `autobuild-2026-10-07-13-22` (https://github.com/EIRTeam/EIRTeam.FFmpeg) | MP4, MKV and WebM on a PC | MIT | Windows, Linux |
| FFmpeg libraries in EIRTeam.FFmpeg (libavcodec 60, libavformat 60, libavutil 58, libswresample 4, libswscale 7, libavfilter 9; build of 2023-07-24, FFmpeg git N-111611-g5b11ee9429, from https://github.com/EIRTeam/FFmpeg-Builds) | decoding | **LGPL-3.0-or-later** (built with `--enable-version3`, without GPL or non-free parts) | Windows, Linux |
| Godot OpenXR Vendors 5.2.0 (https://github.com/GodotVR/godot_openxr_vendors) | the Meta and Pico OpenXR loaders | MIT (the vendors' loaders under their own terms, see the add-on) | Android |

## Passing the PC builds on

The FFmpeg libraries are under the LGPL, version 3 or later. They are separate shared libraries
next to the program (`*.dll` on Windows, `lib*.so.*` on Linux), so a recipient can replace them with
their own build of the same FFmpeg version. Whoever passes a build on must also make the libraries'
**source code** available: FFmpeg's source at the version named above (https://ffmpeg.org,
https://git.ffmpeg.org/ffmpeg.git, commit `5b11ee9429`) and the build scripts of
https://github.com/EIRTeam/FFmpeg-Builds. The safest way is to keep a copy of that source with the
builds you hand out. Keep this file, `LICENSE` and the licence texts with every copy.

This is a summary for the theatre's own use, not legal advice.
