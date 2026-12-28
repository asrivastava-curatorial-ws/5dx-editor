# Effect devices

Fans, fog, water, light and scent on real DMX, and shakers on a sound output. The page for it is *Venue* ([chapter 13](13-venue.md)); this chapter is about the first time.

> [!WARNING]
> - Valves, pumps, fog and snow machines, heaters and strobes belong on the emergency stop: it takes their power away. DMX is not a safety function.
> - Every device must switch __off__ when the signal is lost. A valve that stays open when a cable is pulled is a flood. Set it on the device; look for *blackout*, not *hold last look*.
> - Flashing light can cause seizures. The usual limit here is 3 flashes a second. Warn at the entrance, and do not raise it without an assessment for your venue.
> - Heat is warm air or a lamp behind a guard, never a flame.

## The first device

1. Set the DMX address and the mode on the device itself.
2. Connect it: computer → network → DMX node → device, or a USB interface. The last device on the line gets a terminator.
3. Make the patch ([chapter 13](13-venue.md#a-patch-in-eight-steps)) and save it.
4. **More ▸ Watch the DMX that arrives here…** on a second computer in the same network shows whether anything is sent, before you connect a device.
5. *Edit ▸ Effects ▸ Try them on the devices*: press **Live**, then **Fire** beside the device. Only this one must react.
6. Pull the DMX cable while it is on. It must go off.
7. The next device.
8. When all of them do what they should: *Venue ▸ More ▸* **Run these devices with every show of the theatre**. Play a film in the theatre, first without people.

## Then measure

| | How |
|---|---|
| **Send earlier by** | Fire the device and time how long it takes until somebody in the seat feels it. Fans about half a second, fog one second and more |
| **Longest time on**, **Pause after it** | From the manual of the device and from the room: when is it too wet, too foggy, too much |
| **Min** of a fan | The lowest value at which it starts by itself |
| **Highest level** | Where full power is too much |

Write them into the device on the *Venue* page.

## Shakers and subwoofers

They play the low part of the film's sound and the *Seat vibration* lane. They hang on an amplifier behind a sound output of the show computer, or behind an ESP32 board.

1. Connect sound output, amplifier and shaker. Turn the amplifier to zero.
2. *Venue ▸ Shakers ▸* **Set up…**: switch it on and choose the output ([chapter 13](13-venue.md#shakers)).
3. Press **Try it** and raise the amplifier slowly, again and again, until the end of the tone is as strong as you want it. Nothing in a show is stronger.
4. **OK**, **Save**. Play a film with much bass.
5. Too late against the picture: **Play earlier by**.

Without a patch **Live** plays both on this computer's normal output. Laptop loudspeakers cannot reproduce these tones; use headphones.

## Through ESP32 boards

The board that moves a platform can have a DMX line as well, and a second small board can have a DMX line and a sound output. Every platform then carries its own devices, on one network cable.

| Firmware | The board has |
|---|---|
| `wt32-eth01-dmx` | a platform and a DMX line |
| `wt32-eth01-fx` | a DMX line and sound, no platform |
| `esp32dev-wifi-fx` | the same over Wi-Fi |
| `wt32-eth01-buttons` | a platform and two seat buttons |

On *Venue* choose **Through the ESP32 boards**, then **Find boards on the network**. A double-click gives a board to a platform. A board that is missing during a show is left out; everything else plays. `docs/ESP32_EFFECTS_LINK.md` has the wiring and the first power-on.
