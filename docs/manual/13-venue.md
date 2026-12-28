# Show: Venue

The venue is your room: which fan, fog machine, lamp and shaker hangs where, and how long each may run. All of it is in one file, the patch. A programme says "wind, 60 %"; the patch knows which fan that is.

*Show ▸ Venue* (`Ctrl+Shift+D`)

![The venue with the example patch, two seconds into a film](images/venue.jpg)

| | |
|---|---|
| ① | *Simulation*: nothing is sent. *LIVE*, in red: the real devices are running |
| ② | **More**: run these devices with every show of the theatre; the list of DMX addresses, switch one device on, blackout, the DMX that arrives here, the ESP32 boards, sound outputs, two example patches, the patch as text |
| ③ | **Is it ready?…** checks everything at once |
| ④ | **Save**, `Ctrl+S`: writes the patch, and the Editor uses it from now on. To the left of it: new, open, save as |
| ⑤ | How the DMX goes out |
| ⑥ | The settings of that way |
| ⑦ | How often every channel is sent. 40 is usual |
| ⑧ | **Set up…** the shakers: [below](#shakers) |
| ⑨ | The devices. The signs above: edit, duplicate, remove |
| ⑩ | **Add**: a device from the library, a generic one, or shakers |
| ⑪ | What is wrong, or that all is well |
| ⑫ | What the devices do at the playhead. A click switches one on for a second, in the simulation |
| ⑬ ⑭ | One DMX universe with its 512 channels |

The pictures of the devices are stand-ins. A real fan needs a second to spin up, and real fog takes minutes to clear.

## A patch in eight steps

1. Open a film with effects in *Edit*, so that there is something to see.
2. On *Venue* press the sign for a new patch, or take an example from **More**.
3. Choose **DMX goes out**:

| Way | For |
|---|---|
| **No DMX output** | trying things out; the simulation works |
| **sACN (E1.31) over the network** | a DMX node on the network. The usual way |
| **Art-Net over the network** | the same with the older protocol |
| **USB DMX interface** | one line, through an interface compatible with Enttec DMX USB Pro |
| **Through the ESP32 boards** | every platform's board has a DMX line and a sound output of its own |

4. **Add ▸ A device from the fixture library…** and choose the device, or **A generic device (dimmer, switch, strobe)…**
5. Set the same DMX address on the device itself.
6. Read the line under the table. *The patch is complete* means that no address is used twice.
7. **Save**. Then try each device on its own ([chapter 21](21-effect-devices.md)).
8. *More ▸* **Run these devices with every show of the theatre** ([chapter 16](16-together.md#the-full-show)).

## The fixture library

![A hazer from the library, used for fog](images/venue-library.jpg)

653 devices of 138 makers are in the program. ① Search by maker or name, ② or by kind, ③ and choose. On the right:

| | |
|---|---|
| **Mode** | the mode that is set on the device itself, in its menu or with its small switches |
| **Used for** | the effect that drives it |
| **Output of a pack** | for a dimmer or relay pack: which of its outputs |
| the text | what every channel will get. Read it: a hazer whose fan stays at 0 blows no fog into the room |

A device that is missing can be described on the library's web page and added with *Tools ▸ Effects and DMX ▸ Fixture library: add a device file…*

## Everything about one device

A double-click on a device opens this:

<div class="beside wide">

![](images/venue-device.jpg)

| | |
|---|---|
| **Name (id)** | its name everywhere |
| **Used for** | the lane that drives it |
| **How many** | one for the theatre, or one on every platform |
| **DMX** | universe and address. **Step per platform**: how much higher the next platform's is |
| **Send earlier by** | the time it needs until it is felt |
| **Strobe** | whether the device flashes itself, or the program switches it |
| **Only cues with** | `slot=2`: only cues for cartridge 2 |
| **Channels** | what every DMX channel gets |
| **Limits** | empty is the usual limit, shown in grey |

</div>

## Shakers

Shakers and subwoofers have no DMX address: they hang on a sound output. **Set up…** beside *Shakers* opens this; then **OK** and **Save**. When DMX goes **Through the ESP32 boards**, a second form stands beside it, for the boards' own sound outputs.

<div class="beside wide">

![](images/shakers.jpg)

| | |
|---|---|
| ① | On: this computer plays the bass of every film and its lane *Seat vibration* |
| ② | The sound output with the amplifier |
| ③ | The bass: on which side of the output, and how loud. For an interface with more outputs type their numbers, such as `3, 4` |
| ④ | The seat vibration, the same way |
| ⑤ | Its tone. A shaker has one at which it is strongest; its data sheet has it |
| ⑥ | If they come late against the picture: by how much |
| ⑦ | **Try it**: three seconds of that tone. It begins softly and grows to the strongest a show can make |

</div>

## Is it ready?

<div class="small">

![Two simulated boards answer, a third one does not](images/venue-ready.jpg)

</div>

One report before every opening: the patch, the boards, the sound output, the open programme; with its address and an account also the theatre's devices. *READY* means that nothing failed. Nothing is switched on by this check.
