# Third-party components of 5Dx Player

| Component | Used for | Licence | In which builds |
|---|---|---|---|
| Godot Engine 4.7.2 and its export templates | the engine | MIT; its own third-party parts (among them the Khronos OpenXR loader, Apache-2.0, and libtheora, libvorbis, libogg, BSD) are listed in Godot's `COPYRIGHT.txt` | all |
| 5Dx plug-in (`addons/fivedx`) of 5Dx Editor | the interactive hub | MIT | all |
| Inter (`fonts/Inter-*.ttf`, https://rsms.me/inter/) | the text of the pages | SIL Open Font License 1.1 (`fonts/OFL-Inter.txt`) | all |
| JetBrains Mono (`fonts/JetBrainsMono-*.ttf`, https://www.jetbrains.com/lp/mono/) | times, codes, addresses | SIL Open Font License 1.1 (`fonts/OFL-JetBrainsMono.txt`) | all |
| Lucide 1.96.0 (https://lucide.dev), 37 icons in `scripts/ui/ui_icons.gd` | the icons | ISC (below) | all |
| FFmpeg 8.1.3, program `ffmpeg` (build `n8.1.3-1018-g945159fc5b` of https://github.com/BtbN/FFmpeg-Builds, release `autobuild-2026-11-30-12-45`) | decoding films on a computer | **LGPL-3.0-or-later** (built without GPL and non-free parts; text in `ffmpeg/LICENSE.txt`) | Windows, Linux |
| Godot OpenXR Vendors 5.2.0 (https://github.com/GodotVR/godot_openxr_vendors) | the Meta and Pico OpenXR loaders | MIT (the vendors' loaders under their own terms, see the add-on) | Android |

Up to version 5.1.0 the computer builds contained the add-on EIRTeam.FFmpeg instead of the FFmpeg program.

## Passing the Windows and Linux builds on

FFmpeg is a program of its own in the folder `ffmpeg/`; the player starts it and reads what it writes.
Anybody can put another FFmpeg in its place. Whoever passes a build on must also make FFmpeg's **source
code** available: FFmpeg's source at the version named above (https://git.ffmpeg.org/ffmpeg.git, commit
`945159fc5b`) and the build scripts of https://github.com/BtbN/FFmpeg-Builds, which also name the source of
every library inside. The safest way is to keep a copy of that source with the builds you hand out. Keep
this file, `LICENSE` and `ffmpeg/LICENSE.txt` with every copy.

Many film formats are covered by patents in some countries. This is a summary for the theatre's own use,
not legal advice.

## The licence of the Lucide icons

```
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
