# Dirt Devils for ROG Ally

Run the Export Revision A of Sega's arcade racer on x86-64 Linux. This project translates the main PowerPC program from the owner's ROM into native machine code before launch. It uses [Supermodel](https://github.com/trzy/Supermodel) for Model 3 hardware, Real3D rendering, audio and peripherals. Complex PowerPC operations call the board implementation's instruction helpers.

## Build and play

Provide your own complete `dirtdvls.zip` for Export Revision A. The generator checks the four main program chips by size and CRC. The runtime also reads the graphics, sound and remaining board data from the same archive.

On x86-64 Linux, use Git, Python 3, GNU binutils, Make, GCC/G++, SDL2, SDL2_net, OpenGL, GLU and zlib development files. The Ally pause shortcut uses python-evdev and xdotool with the Bazzite gamepad and XWayland. The build script uses these locally available tools.

```sh
./build.sh /path/to/dirtdvls.zip
./run/jogar.sh
```

Add `run/jogar.sh` to Steam as a non-Steam game. The script pins the hardware source to revision `be4c53de4d889e8d4e4c9b9f6a5075cd0600dedb`. The generated assembly, object files, executable, ROM, course images and cabinet saves belong in your local build. The project ships generator source and patches under the GNU GPL. Supermodel and its components retain their upstream notices. Dirt Devils and Sega are the property of their respective owners.

## Picture and controls

The Ally profile renders the 3D scene at 3840Ãƒâ€”2160 and downsamples it to the 1920Ãƒâ€”1080 output. It uses the stock meshes and texture bank, with two-tap directional filtering on opaque surfaces at oblique angles. The 16:9 car selection expands the 3D view and places its labels at the sides. Course selection keeps the original map in proportion and places the timer and instructions beside it. The renderer also expands the logo wallpaper and rearranges the main service menu. The graphics patch includes a native-resolution edge filter for use with supersampling set to 1.

| Input | Action |
| --- | --- |
| Left stick | Steer. The game-specific curve uses a 9.2% dead zone and the stock cabinet range of 0x30Ã¢â‚¬â€œ0xD0. |
| RT / LT | Accelerate / brake |
| View / Menu or A | Insert coin / start |
| Y | Camera |
| RB / LB | Shift up / down |
| R3 or Alt+P | Pause and resume |

Press 6 to enter the service menu. Use 5 to move and 6 to select. Under **Game Assignments**, the lowest difficulty is the first of sixteen segments. Exit the service menus to commit changes. Cabinet data and save states are kept under `run/NVRAM` and `run/Saves`.

## Automatic cabinet saves on Linux

Every second during play, Dirt Devils checks its cabinet memory for changes. Once the arcade writes a ranking, course time, setting or other persistent flag, the next checkpoint saves it to `run/NVRAM/dirtdvls.nv`. Exiting normally also checks for changes. The next launch reads this file automatically. Keep the entire NVRAM directory when moving the game. The arcade determines which results qualify for a leaderboard. A race in progress and a car selection are separate from cabinet progress.

Each checkpoint validates the new file and replaces the old one atomically. The preceding valid version stays in `dirtdvls.nv.previous`. If the primary is incomplete, a new launch restores the preceding valid version automatically. A simultaneous second instance cannot write to the same cabinet. If power is lost, changes made since the most recent checkpoint may be lost.

## Generate the optional HD course cards

These cards use the actual course photography from the player's copy and preserve the animated 3D track outline. On a fresh installation the game uses the original briefing until the matching local image exists.

1. Start each course. On the briefing with the photograph and course facts, use Alt+P to pause, F6 to choose a save slot, and F5 to save. The generator expects Canyon in slot 5, Stadium in slot 7 and Desert in slot 9. You can copy existing briefing states into a separate folder under those filenames to preserve occupied slots.
2. Use Python 3 with Pillow and NumPy. Supply your own font directory containing Impact and Bahnschrift (`impact.ttf` and `bahnschrift.ttf`).
3. Run the command below, then restart the game.

```sh
python3 build_briefings.py run/Saves run/Assets/DirtDevils /path/to/fonts
```

## Steering on the Ally

All five cars share a thumbstick curve based on the 1995 arcade Sega Rally's 9.2% dead zone and its rapid settling toward the requested angle. Dirt Devils reads the local car's forward and sideways speed and checks each wheel for ground contact before adjusting the steering. The response near center becomes softer at speed and during a slide. Releasing the stick or steering back toward center responds more quickly. Holding full input reaches the cabinet limits of 0x30 and 0xD0 in either direction.

The arcade continues to calculate grip from its own cars and track surfaces. Digital steering builds progressively while the direction is held. The adjustment is compiled into this game.

## Cornering physics

The native translation of Export Rev. A changes the grounded chassis yaw calculation at PowerPC offset 0x18478. The original game combines the moments from the four tire contacts. The port damps the retained rotation by up to 7% per physics update, then limits excess rotation using a Sega Rally Championship Rev. C flat-corner estimate. With speed S in units of 216 km/h, the reference is 2 Ãƒâ€” 1.1 Ãƒâ€” 0.00280285714 Ãƒâ€” (1 + 0.3 Ãƒâ€” S) / S radians per update. The value 1.1 is a reference grip coefficient. Dirt Devils still computes its individual wheel forces, materials, suspension and collisions.

The correction increases between 30 and 60 km/h and takes account of how many wheels are grounded and how far the rear is moving sideways. It operates on the local player's chassis in forward motion with at least two wheels on the ground. The separate airborne integration follows the original game code.

At large steering inputs, the local car can turn more tightly while its tires have grip. The ground solver reads the signed wheel demand at vehicle offset 0x54. When the requested turn and chassis rotation agree, it progressively relaxes rotational damping and allows a higher yaw rate. The extra allowance fades as lateral slip builds. Releasing or reversing the wheel removes that allowance.

## Test coverage

On a ROG Ally with the Ryzen Z1 Extreme running Bazzite, the 1080p profile was exercised in Boulder Canyon Raceway, Tonatiu Stadium and Twin City 400. The in-game counter was approximately 60 FPS during the sampled race sections. These measurements cover short runs and depend on the hardware and power profile.

A short on-device driving test selected each of the five cars. All five reached both calibrated steering limits and returned to center. A separate run in Boulder Canyon recorded the live gamepad, wheel contact and lateral velocity at up to 127 km/h.

The chassis comparison replayed identical steering and throttle inputs from matched race states for all five player vehicles. In Boulder Canyon, starting at 93.8 km/h, 50 updates at full right changed heading by 67.4Â° in the previous build and 33.1Â° in this build. Sideslip at the end of that input fell from 17.7Â° to 5.3Â°. These measurements describe this particular section and car.

In a matched Boulder Canyon run, the tight-turn revision reduced the effective path radius by 26% at full right and 20% at full left relative to the initial stability revision. The radius is the distance traveled divided by the change in direction of travel over the command interval. A small right input produced the same trajectory.

Cabinet recovery was tested on the Ally using a separate copy of the save. A marked ranking entry and a service setting survived forced termination and restart. The restored ranking was verified in the running game's cabinet memory. A deliberately truncated primary recovered from the previous checkpoint.
