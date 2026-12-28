# Show: Stream

A film for every phone, tablet, television and headset in the room. Nobody installs anything: they open a page in the browser, and all of them see the same moment.

*Show ▸ Stream*

![A film that is being streamed](images/stream.jpg)

| | |
|---|---|
| ① | The film that is open in the Editor |
| ② | The address for the viewers. The two signs beside it copy and open it |
| ③ | The address for the operator. The key in it is yours |
| ④ | **Stream it**, and **Stop streaming** |
| ⑤ | **Stream videos**: any files or folders, with all settings |
| ⑥ | **Will browsers play it?** Says what is wrong with a film, and what the network must carry |
| ⑦ | **Make a video ready**: a copy that starts at once, or that every browser can play |
| ⑧ | **Test the network** with simulated viewers |
| ⑨ | **More**: remote control, a test film, a certificate for https |

## In five steps

1. Open a film in *Edit*. Best is an MP4 with H.264 and AAC, not wider than 3840 pixels.
2. *Show ▸ Stream*, **Stream it**.
3. The viewers open the first address and tap **Join**.
4. You open the second address and press **Play**. Three seconds later all of them start together.
5. **Stop streaming** ends it.

<div class="duo">

![What a viewer sees: a 360° film can be turned by dragging](images/stream-viewer.jpg)

![The operator's page: the show, the films, and who is watching](images/stream-operator.jpg)

</div>

## Will it play?

| Film | In browsers |
|---|---|
| MP4 with H.264 and AAC, up to 3840 wide | everywhere |
| the same, wider than 4096 | few phones and headsets |
| MP4 with H.265 (HEVC) | Safari, and devices that decode it in hardware |
| WebM or MP4 with VP9 or AV1 | new versions of Chrome, Edge, Firefox, Safari |
| MKV, AVI, ProRes | no; but a player such as VLC plays it from its address |

For the last two rows: **Make a video ready**, switch **Re-encode** on, **Run**.

## Will the network carry it?

The number of viewers times the bitrate of the film. A film in HD has 5 to 8 Mbit a second, 4K has 15 to 25.

- A gigabit cable carries about 800 Mbit a second: a hundred viewers in HD.
- One Wi-Fi access point carries 150 to 400 for all together: twenty to forty phones in HD, ten headsets in 4K.

**Test the network** answers it for your room. Run it where the viewers will be.

## Together with the theatre

Under **Stream videos** give the address of the Control Server in **Follow a Control Server**. The stream then plays what the theatre plays, at the same position: a screen in the foyer runs in step with the headsets. The headsets themselves need no stream: they keep a copy of every film ([chapter 22](22-headsets.md)).
