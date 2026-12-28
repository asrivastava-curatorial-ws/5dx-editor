# The hardware
<!-- part: Hardware -->

What to buy, and how to connect it. Begin small: every step here works on its own, and everything can be tried without hardware first.

## The whole venue in one picture

<!-- svg: images/hardware.svg -->

You do not need all of it. A theatre with one platform and one screen is the show computer, one board, one screen computer and a switch with four sockets.

## What you need for what

| You want | You need |
|---|---|
| to make programmes | a computer. Nothing else |
| to try everything | the same computer. Platforms, boards, headsets, games and players can be simulated |
| a model on the table | an Arduino or ESP32, six small servos, a 5 V supply ([chapter 19](19-first-platform.md)) |
| a seat or platform for people | a platform with its drives, one board for it, an emergency stop, somebody who knows machines ([chapter 20](20-larger-platforms.md)) |
| wind, fog, light, water, scent | a DMX node or USB DMX interface, DMX devices, cable ([chapter 21](21-effect-devices.md)) |
| a seat that shakes | a sound output, an amplifier, a bass shaker for each seat |
| films in headsets or on a screen | Quest or Pico headsets and an access point; or a computer at the screen or projector ([chapter 22](22-headsets.md)) |
| a racing or flight game that moves the seat | the game's computer or console, a network cable to the show computer |
| questions, scores, buttons | the phones of the audience, a tablet for each seat, or buttons at the seat |

## The computers

| Computer | For | What it should have |
|---|---|---|
| Show computer | the Editor, the theatre, motion and effects | 4 cores, 8 GB memory, 20 GB free and room for the films, a network socket. No graphics card. One such computer can drive all platforms: each takes about 5 % of one core |
| Screen computer | 5Dx Player for a television, projector or dome | Windows or Linux, 4 cores, any graphics card with OpenGL 3.3. Large films want a graphics card that decodes H.265 |
| PC for a PC headset | the same, with the headset's own software | what the headset's maker asks for |
| Game computer | the game of a live show | what the game asks for |

On a small stage one computer does all of it. Put the game on a computer of its own when it needs the whole machine: a platform that waits for a busy computer stops.

Switch energy saving off on the show computer: no sleep, no screen saver, no automatic updates during opening hours.

## The network

A switch, cables, and no internet. Give everything that does not move a fixed address. These are the ones the program and the firmware suggest:

| Device | Address | How it gets it |
|---|---|---|
| Show computer | `192.168.10.2` | in the network settings of the system |
| Boards of the platforms | `192.168.10.101`, `.102` … | in the firmware, `FIVEDX_IP` |
| ESP32 boards for effects only | `192.168.10.150` … | the same |
| DMX node | `192.168.10.50` | in the node's own menu |
| Headsets, phones, tablets | any | from the access point |

- The headsets get an access point of their own on 5 GHz, on a cable to the switch, without *client isolation* and without a login page.
- Platforms belong on a cable. Wi-Fi is for the model on the table.
- If the computer has a firewall, open the ports in [chapter 28](28-reference.md#ports).

## The board of a platform

The board stands between the computer and the drives. It takes a position for every actuator, a hundred times a second, and brings the platform to rest by itself when nothing arrives.

| Your actuators | Board | Firmware |
|---|---|---|
| hobby servos, on the table | Arduino or ESP32 dev board | `uno-servo` and others, `esp32dev-serial-servo`, `esp32dev-wifi-servo` |
| electric, drives with a PWM input | WT32-ETH01, or Olimex ESP32-POE | `wt32-eth01`, `olimex-esp32-poe` |
| electric, hydraulic or pneumatic, with a 0 to 10 V input | WT32-ETH01 with GP8403 output modules, one for two actuators | `wt32-eth01-analog` |
| cylinders on plain 5/2 or 5/3 valves | WT32-ETH01 with a valve driver, 24 V for the valves | `wt32-eth01-valves` |
| drives or a PLC with Modbus TCP, a motion controller with UDP | none: the computer talks to it | – |

Drives that take only step and direction, or CAN, need a different output in the firmware.

What is connected to a WT32-ETH01:

| Pin | Goes to |
|---|---|
| IO2, IO4, IO12, IO14, IO15, IO32 | position of actuators 1 to 6 (PWM), or the first of them to valve drivers |
| IO14, IO15 | instead: the 0 to 10 V output modules and sensor modules (I2C: data, clock) |
| IO33 | enable of the drives: on only while everything is well |
| IO35 | a contact of the safety relay: tells the board that the emergency stop is open |
| IO39 | a contact *ready* of the power unit or the drives |
| IO17 | DMX line, through an RS-485 driver |
| network socket | the switch |

`docs/ESP32_PROTOCOL.md` (section 5) and `docs/ACTUATORS.md` (section 4) have the details, and what each part must be able to do.

## DMX: fans, fog, light, water

1. __From the computer to DMX:__ a node on the network that understands sACN or Art-Net, or a USB interface that is compatible with the Enttec DMX USB Pro. A node is the better choice: longer cables, more channels, no driver.
2. __The line:__ DMX cable from device to device, not a star, and a 120 Ω terminator in the last one. Microphone cable is not DMX cable.
3. __Devices:__ fans, fog machines and lights with a DMX input. A plain fan goes on a DMX dimmer that is made for motors, a valve on a DMX relay.
4. __Addresses:__ set on each device, and the same in the patch.

Water and fog valves should be closed without power. Then every fault leaves them closed.

## Bass shakers

- Sound output of the show computer, or a USB sound interface → amplifier → one shaker, screwed to the frame of each seat.
- The amplifier needs a level control, so that you can begin at zero.
- With several platforms, an ESP32 board with a sound converter at each one saves the long cables.

## A game that moves the seat

| Part | How |
|---|---|
| Game computer or console | in the same network as the show computer, on a cable |
| in the game | telemetry on, address of the show computer, the port from [chapter 10](10-live.md#games) |
| Show computer | *Show ▸ Live* |
| Platform, fans, shakers | as for films |

The game may also run on the show computer; then the address is `127.0.0.1`. A game without telemetry can be watched through a capture card.

## Buttons at the seat

Up to eight push buttons at a platform's ESP32, each between its own pin and GND. The firmware `wt32-eth01-buttons` has two, on IO5 and IO36; IO36 needs a 10 kΩ resistor to 3.3 V. They become the buttons `a` and `b` of that seat. A phone with the seat page does the same without wires.

## Power and emergency stop

> [!WARNING]
> - The emergency stop cuts the power of the drives, the valves, and the fog, heat and flash devices. It is a switch and a safety relay, wired by somebody who does this for a living. Nothing in this program replaces it.
> - A platform must not fall when the power goes: brakes, valves that hold the load, or a shape that sinks slowly.
> - The computer, the switch and the boards stay on when the emergency stop is pressed. Then you can see what happened.
> - Water and mains voltage in the same room need residual-current devices and closed housings.
> - Mains wiring is work for an electrician.

## Connect it in this order

After each step there is something to see. Do not go on before you have seen it.

| | Connect | It is right when |
|---|---|---|
| 1 | the show computer, with the Editor | the ten minutes of [chapter 1](01-start-here.md#your-first-ten-minutes) work |
| 2 | the switch, fixed addresses | `ping 192.168.10.101` answers from the board |
| 3 | the board, __drives off__ | *Show ▸ Theatre*: the platform is *Connected* and *Ready* |
| 4 | the emergency stop | it takes the power from the drives, with the computer running |
| 5 | drives on, nobody near | *Show ▸ Platforms*: each number moves the right actuator the right way |
| 6 | the DMX node, no devices | *Venue ▸ More ▸* **Watch the DMX that arrives here…** on a second computer shows it |
| 7 | the effect devices, one by one | **Fire** switches on this one and no other; it goes off when the cable is pulled |
| 8 | the shakers, volume at zero | a film with bass, and the volume slowly up |
| 9 | headsets and screens | each is *Connected*, and *Ready* when it has the films |
| 10 | everything | *Venue ▸* **Is it ready?…** says *READY*, then the full show of [chapter 16](16-together.md#the-full-show), without people |

> [!NOTE]
> No device of this chapter has been connected to this version yet ([chapter 27](27-tested.md)). Pins, voltages and firmware come from the design and from tests with simulated boards. Try everything on the bench before you build it in.
