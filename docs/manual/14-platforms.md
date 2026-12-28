# Show: Platforms

47 ready-made platforms and your own, in a 3D view, and a bench on which you can move one: simulated, or the real one.

*Show ▸ Platforms* (`Ctrl+Shift+P`)

![Six micro servos on an Arduino, after servos 1 and 2 were tried](images/platforms.jpg)

| | |
|---|---|
| ① | Search: *servo*, *three*, *hydraulic*, *arduino*. The folder beside it opens a file |
| ② | *My platforms* on top, then the examples: servo models, electric, hydraulic, pneumatic, simulated |
| ③ | **Edit…** opens the profile as text. An example is copied to your folder first |
| ④ | **Save a copy…** with the board chosen in ⑬ |
| ⑤ | **Add to the theatre…** |
| ⑥ | **Use in the Editor**: programmes are made for this platform from now on |
| ⑦ | Its name, axes, board and file |
| ⑧ | The platform in the pose of the sliders |
| ⑨ | One slider for each axis |
| ⑩ | All sliders to the middle |
| ⑪ | Whether every actuator can reach this pose |
| ⑫ | **Move there and back**: gently to the pose, three seconds there, back to the middle |
| ⑬ | The board for the test |
| ⑭ | Moves one actuator a little, and back |
| ⑮ | How far. A minus sign is the other way |
| ⑯ | One after the other |
| ⑰ | Whether the profile makes sense, and how far the platform reaches |
| ⑱ | Plays the open programme through the limits of this platform |
| ⑲ | What the platform is and how it is wired; or what the test says |

## Test a platform

1. Choose the example that is nearest to yours.
2. At ⑬ leave **Simulated: no board needed**, and press **1** to **6**. The view shows what the plate does, *Output* says "horn up 10.0 deg", then "back where it was".
3. For the real one choose **A board on a USB cable**, its port and its kind, or **A board on the network** and its address.
4. Press **1**. Then the others.

> [!WARNING]
> With a real board the actuators move. The first time take the rods off. Nobody on the platform, a hand near the switch. Switch the theatre off first: a board has one master.

## Make it yours

Every number in the examples is an example. Your platform needs your measurements.

1. Press **Edit…**. The copy is in `5Dx/platforms`.
2. For servo arms and hexapods let the program work out the shape: *Tools ▸ Motion platform ▸ Work out the geometry from your measurements…* You measure five distances; it writes the blocks `[geometry]` and `[actuators]`, to be pasted over those in the file.
3. Set the limits: `[limits.position]`, `[limits.velocity]`, `[limits.acceleration]`. Begin low.
4. **Save and check** must end with *configuration OK*. It also prints how far each axis reaches; the limits must be inside that.
5. **Use in the Editor**, so that programmes are made for it.

| Part of the file | What it says |
|---|---|
| `[platform]` | the name, the kind of actuators, the board and its address |
| `[geometry]` | where the joints are, in metres: X forward, Y left, Z up |
| `[actuators]` | length or horn and rod, how fast they are, which ones are mirrored |
| `[limits…]` | how far, how fast, how sudden, for each axis |
| `[calibration]` | small corrections, when the real one stands a little crooked |

`docs/PLATFORM_CONFIGURATION.md` explains every line.
