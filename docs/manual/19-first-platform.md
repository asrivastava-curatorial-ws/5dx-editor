# A first platform on the table

Six small servos, an Arduino or an ESP32, and your own film moving them. It is a model: it carries a camera or a figure, never a person.

> [!WARNING]
> __Before you switch on__
>
> - The servos get a supply of their own. Never feed them from a pin of the board.
> - Join the minus of that supply (GND) with the GND of the board.
> - The switch in the plus wire is your stop. Keep a hand near it.
> - No rods the first time: every horn must turn freely.
> - Put the horns on only when the servos stand in the middle, step 3.
>
> The firmware has been tested as a program on a PC, not on a real board. Your first upload is the first real one. If a step does something else than it says here, stop and look.

## What you need

| | |
|---|---|
| 1 | Arduino UNO (or Nano, Mega 2560, Leonardo, Micro), __or__ an ESP32 dev board |
| 1 | USB cable that carries data; many only charge |
| 6 | servos, MG90S or SG90 |
| 1 | supply 5 V, 3 A or stronger. For large servos such as the MG996R 10 A |
| 1 | switch in the plus wire of the supply |
| 1 | capacitor 1000 µF, 10 V, its stripe to GND |
| | terminal strips and wires |

Fewer than six servos will do to begin with. Connect the ones you have.

The firmware and the tool that loads it, once for each computer:

```bash
sudo apt install -y python3-venv
python3 -m venv ~/venvs/pio && ~/venvs/pio/bin/pip install platformio
cp -r /opt/5dx-editor/share/firmware ~/5dx-firmware
```

<!-- page -->

## With an Arduino and a cable

<!-- svg: images/wiring-arduino.svg -->

| Pin | Servo | Place, from above | Pin | Servo | Place, from above |
|---|---|---|---|---|---|
| D2 | 1 | front left | D5 | 4 | back right |
| D3 | 2 | left | D6 | 5 | right |
| D4 | 3 | back left | D7 | 6 | front right |

__With a servo shield__ (PCA9685, "16 x 12-bit PWM") the servos plug into its channels 0 to 5, the orange or yellow wire on the PWM row. Their supply goes to the green terminal, V+ and GND. Switch and capacitor stay as in the plan.

### The steps

1. __Load the firmware.__ Arduino on USB, supply of the servos off.

```bash
cd ~/5dx-firmware/esp32-actuator-bridge
~/venvs/pio/bin/pio run -e uno-servo -t upload
```

It ends with `SUCCESS`. With the shield write `uno-pca9685-servo` instead of `uno-servo`. Other boards: `nano-servo`, `nano-old-servo` (most copies), `mega-servo`, `leonardo-servo`, `micro-servo`.

2. __Open__ *Show ▸ Platforms* and choose *Six micro servos, Arduino*; with the shield *Six micro servos, servo shield*.
3. __Switch the supply on.__ All servos go to the middle. Push the horns on, as level as they will go.
4. __Choose the board__ under *Test it*: **A board on a USB cable**, its port, **Arduino**. The port is usually `/dev/ttyACM0`; a copy often has `/dev/ttyUSB0`.
5. __Press 1.__ After two seconds, because an Arduino starts anew each time, horn 1 goes up ten degrees and back. *Output* says so. Then **All, one after the other**.
6. __Press__ **Use in the Editor**. A copy with your board is now in `5Dx/platforms`, and programmes are made for it.
7. __The film.__ On *Edit* open and analyse it. If it is analysed already, press `Ctrl+R` on *Motion*. **Next: effects**, **Next: check**, **Export .motion…**
8. __The show.__ On *Platforms* press **Add to the theatre…**, then **OK**. On *Theatre* press **Start the theatre**, **Add a video…**, **Play**.

Calm films move small servos only a few degrees. To see more, raise **Everything** on the *Motion* page.

| You see | Do |
|---|---|
| another servo moves | its wire is on the wrong pin |
| the horn goes down instead of up | **Edit…**: change this servo's word in `reversed` from `true` to `false`, or the other way |
| a horn is not level at rest | **Edit…**: its number in `trim_deg`; plus raises it |

## With an ESP32, without a cable

<!-- svg: images/wiring-esp32.svg -->

| Pin | Servo | Place, from above | Pin | Servo | Place, from above |
|---|---|---|---|---|---|
| D18 | 1 | front left | D22 | 4 | back right |
| D19 | 2 | left | D23 | 5 | right |
| D21 | 3 | back left | D25 | 6 | front right |

The pins may be printed as `18`, `IO18` or `P18`, and `5V` as `VIN`. Never connect USB and the supply at the same time: pull the USB cable out first.

### The steps

1. __Give the ESP32 your Wi-Fi.__ Put in the name and the password of your network. It must be a 2.4 GHz network, and the computer must be in it too.

```bash
cd ~/5dx-firmware/esp32-actuator-bridge
GW=$(ip route | awk '/^default/ {print $3; exit}'); IP=${GW%.*}.101
ping -c 2 $IP          # must not answer; if it does, take .102 above
echo '#define FIVEDX_WIFI_SSID "YOUR WI-FI"' > include/config_local.h
echo '#define FIVEDX_WIFI_PASSWORD "YOUR PASSWORD"' >> include/config_local.h
echo "#define FIVEDX_IP ${IP//./, }" >> include/config_local.h
echo "#define FIVEDX_GATEWAY ${GW//./, }" >> include/config_local.h
```

2. __Load the firmware.__ ESP32 on USB, supply pulled out.

```bash
~/venvs/pio/bin/pio run -e esp32dev-wifi-servo -t upload
```

If it stops at `Connecting…`, hold the BOOT button on the board until it goes on.

3. __Pull the USB cable out, switch the supply on.__ The servos go to the middle. After five seconds `ping -c 3 $IP` answers. Push the horns on, as level as they will go.
4. __In the Editor__ open *Show ▸ Platforms*, choose *Six micro servos, ESP32 Wi-Fi*, and under *Test it* **A board on the network**. Its address is `udp://` and the address from step 1, then `:47000`, for example `udp://192.168.1.101:47000`.
5. Go on as with the Arduino, from step 5.

With a cable instead of Wi-Fi: `-e esp32dev-serial-servo`, the example *Six micro servos, ESP32*, and **A board on a USB cable** with the kind **ESP32**. Step 1 is not needed.

Wi-Fi is for tests. When nothing arrives for a fifth of a second, the servos go to the middle by themselves.

## With the rods on

1. Switch the supply off and fit the six rods and the top plate.
2. Measure, in metres: the centre of the base to a servo shaft, the centre of the plate to a rod's upper joint, the horn from shaft to joint, the rod from joint to joint. Measure in degrees: the angle between the two shafts of a pair, and between the two joints of a pair, seen from the centre.
3. *Tools ▸ Motion platform ▸ Work out the geometry from your measurements…*: switch **Servo arms** on, fill in the numbers, **Run**. Copy what it writes over `[geometry]` and `[actuators]` in your platform (**Edit…**).
4. **Save and check** must say *configuration OK*.
5. Switch the supply on. On *Platforms* move one slider a little and press **Move there and back**. Try every axis: heave goes up, roll tilts the right side down, pitch the front down, yaw turns the front to the left.
6. Then the film.

## If it does not work

| You see | Reason |
|---|---|
| upload: *not responding*, *not in sync* | the wrong port, a cable that only charges, or an old Nano: `nano-old-servo` |
| *no reply from the actuator controller* | the wrong port, the wrong kind of board, or the firmware is not loaded |
| *is in use by another program* | the theatre is running: **Switch off** |
| *CONFIG: … not a servo build* | the firmware of another kind is on the board |
| servos twitch or hum | the supply is too weak, or GND is not joined |
| the board starts again when the servos move | the same; thicker wires help |
| no answer to `ping` | name or password wrong, a 5 GHz network, or a guest network that keeps devices apart |
| all servos go limp for a moment at the start | normal for an Arduino: it starts anew when its port is opened |
