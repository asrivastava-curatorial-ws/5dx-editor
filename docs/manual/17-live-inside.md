# How a live show works

In a live show nothing is prepared. A game says sixty times a second what its vehicle does, and a moment later the seat, the fans and the shakers do what fits. The page for it is *Show ▸ Live* ([chapter 10](10-live.md)); here is what happens inside.

<!-- svg: images/live-chain.svg -->

## From the game to the seat

1. __The game sends.__ Racing games and flight simulators can send their values over the network; it is called telemetry, *Data Out* or *UDP*. You switch it on in the game and enter the address of the show computer.
2. __Read and check.__ The program knows the format of each game. What is not a number or cannot be true is thrown away.
3. __What should the seat feel?__ No platform can really accelerate like a car. It gives the beginning of each movement, and it leans, so that your own weight does the rest.
4. __Each platform by itself.__ The wish is fitted into the reach, speed and acceleration of each platform. A small seat and a large hexapod can run in the same show.
5. __To the actuators__, a hundred times a second, through the board.

| The vehicle | The seat | You feel |
|---|---|---|
| accelerates | moves forward a little, then slowly tilts nose up | pressed into the seat |
| brakes | moves back a little, then tilts nose down | pushed forward |
| drives a long left bend | leans to the right | pushed outwards |
| goes over a crest | sinks quickly, then comes back | light for a moment |
| hits something | a short jolt, a thump in the shaker, an air blast | the hit |

After each movement the seat creeps back to the middle, so slowly that nobody notices.

## From the game to the room

| Effect | Comes from | Changed with |
|---|---|---|
| wind | the speed: begins at 10 km/h, full at 200 km/h | `wind_start_m_s`, `wind_full_m_s` |
| seat vibration | the engine, the road, sliding tyres | `vibration_engine`, `vibration_road` |
| air blast | a hit | `impact_threshold` |
| water | puddles, if the game reports them | `water_on_splash` |
| rain, snow | the weather in the game, if it reports it | `stated` |
| strobe | only if you allow it | `strobe = true` |
| shakers | a tone that follows the engine, the noise of the road, a thump at each hit | `[shaker]` |

The venue's patch and its limits apply as in every show: if it rains in the game for ten minutes, the room gets what the rain device is allowed to do.

One thing is different from a film: nobody knows what the game will do next. A fan that needs half a second is half a second late.

## Where the time goes

| | About |
|---|---|
| until the game sends the next value | 0.01 to 0.02 s |
| until the next step of the show | 0.01 s |
| smoothing, so that the seat does not rattle | 0.03 s |
| the platform itself | different for each one; measure yours |

A cable between the game's computer and the show computer is worth more than any setting. Wi-Fi adds a few hundredths, and sometimes much more.

## If something goes wrong

| What | What the show does |
|---|---|
| the game is closed, or the cable is pulled | after a quarter of a second everything fades to rest; when values come again, it fades back in |
| a menu, a pause, a replay | the same |
| you press **Hold** | the same, until you press **Go on** |
| a board reports a fault | that platform goes to rest and stays out until you press **Go on after a fault**. The others go on |
| no DMX, no sound | the motion goes on |
| the window is closed | the show goes to rest and ends |

## Make it feel right

Change one thing at a time, drive the same lap again.

| It feels | Change in `live.toml` | From → to |
|---|---|---|
| too weak, too strong | `gain` under `[cueing]`, or the buttons `+` `−` | 0.7 → 0.3 to 1.2 |
| all bends feel alike, hard and soft | `accel_scale` lower | 0.2 → 0.12 |
| nervous, rattling | `input_lp_hz` lower | 8 → 5 |
| as if one were falling over | `max_tilt_deg` lower | 7 → 4 |
| the turning makes sick | `axis_gains = { yaw = 0.5 }` | 1 → 0.5 |
| too much engine in the seat | `vibration_engine` under `[rules]` | 0.35 → 0.15 |
| wind too early | `wind_start_m_s` under `[rules]` | 3 → 10 |

*Show ▸ Live ▸* **Settings file…** opens the file with every setting explained.

## Many people, one game

- __One player, many riders.__ Every platform in the settings file gets the same motion. One drives, the others ride along.
- __Every rider in a vehicle of their own.__ That is an interactive show: each seat has its own values ([chapter 11](11-interactive.md), [chapter 24](24-godot.md)).
- __A film afterwards.__ Record the session, and make a programme for the theatre from it ([chapter 10](10-live.md#from-a-recording-to-a-programme)).
