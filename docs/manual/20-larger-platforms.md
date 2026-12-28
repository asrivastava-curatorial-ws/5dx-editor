# Larger platforms

Electric, hydraulic and pneumatic platforms with two to six actuators, driven through a board, a PLC or a motion controller. This chapter is the way through; three documents have the details.

> [!WARNING]
> A platform that carries people is a machine. It needs an engineer who takes responsibility for its mechanics, its electrics and its safety. This program limits numbers. It does not know whether a bolt is tight.

## Who does what

The Editor and the show service send a target for every actuator, a hundred times a second. Holding the actuator at that place is the work of the drive, the valve amplifier or the PLC. When nothing arrives, the device must bring the platform to rest by itself.

| Actuators | Usual way | In the profile |
|---|---|---|
| electric, with drives that take PWM or 0 to 10 V | an ESP32 board with a network cable (WT32-ETH01) | `driver = "esp32"`, `udp://…:47000` |
| electric, with a motion controller | Modbus TCP, or a UDP format of its own | `driver = "modbus_tcp"` or `"udp"` |
| hydraulic | an ESP32 board with 0 to 10 V, or a PLC over Modbus TCP | `actuator = "hydraulic"` |
| pneumatic with proportional valves | an ESP32 board with 0 to 10 V | `actuator = "pneumatic"` |
| pneumatic with plain valves | an ESP32 board with valve outputs, or a PLC | `control = "onoff"` |

Every one of these has examples on the *Platforms* page.

## In this order

1. __The emergency stop__ takes the power from the actuators in hardware, with the computer and the board running. Try it first, and every day.
2. __End stops__ are there, at both ends of every actuator, and the drives have limits of their own.
3. __The profile.__ Take the nearest example, enter the real measurements, and set the limits low: a third of what the machine can do.
4. __On paper.__ **Check the profile** says *configuration OK*. A programme passes *Check*, and a dry run shows no limits.
5. __The link, without motion.__ Drives off. Start the theatre: the platform is *Connected* and *Ready*. Pull the network cable: within a quarter of a second it reports a fault.
6. __One actuator.__ Drives on, nobody near. On *Platforms* press **1** with 5 mm. The right one? The right way? Then the others.
7. __One axis.__ **Move there and back** with small poses. Measure with a rule and a level whether it does what the sliders say.
8. __A programme__, with nobody on it. Then with weights. Then with staff.
9. __Raise the limits__ in small steps, and repeat 6 to 8 after each.
10. __Write it down__: the profile, the date, who tested, what was measured.

| Document | What is in it |
|---|---|
| `CALIBRATION.md` | commissioning step by step, with what must be measured |
| `ACTUATORS.md` | hydraulic, pneumatic, valves, sensors, Modbus and UDP |
| `PLATFORM_CONFIGURATION.md` | every line of a profile |

They are in `/opt/5dx-editor/share/docs`.

## When a platform stops with a fault

| Fault | Meaning |
|---|---|
| `TIMEOUT` | the board heard nothing for a fifth of a second |
| `ESTOP` | the safety chain is open. Close it, then press **Stop** on *Theatre* |
| `CONFIG` | the board and the profile do not fit: number or kind of actuators |
| `FEEDBACK` | a position sensor gives a value that cannot be |
| `SUPPLY` | pressure, power unit or drive is no longer ready |
| *does not follow its command* | an actuator is stuck, overloaded or without pressure |

The platform parks and stays out. In the theatre **Stop** takes it in again, in a live show **Go on after a fault**. Find the reason first.
