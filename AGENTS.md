# Working on Keelbit

These instructions apply throughout the repository. Run commands from the repository root. Read [README.md](README.md) and the guide for the area you are changing. Check `git status --short` before editing, preserve unrelated work and keep generated deliverables in sync with their source.

## Choose a starting point

| Task | Start here | Check your work |
|---|---|---|
| AIS decoding or automatic tuning | [AisBits.h](firmware/libraries/KeelbitCore/src/AisBits.h), [DiverseReceiver.h](firmware/libraries/KeelbitCore/src/DiverseReceiver.h), [AisFifo.h](firmware/libraries/KeelbitCore/src/AisFifo.h), [Tuner.h](firmware/libraries/KeelbitCore/src/Tuner.h), [SxReceive.h](firmware/libraries/KeelbitCore/src/SxReceive.h) | Run native tests, replay available traces and compile both targets |
| ESP32-C3 I2S, network or USB | [Keelbit.ino](firmware/Keelbit/Keelbit.ino), [Settings.h](firmware/libraries/KeelbitCore/src/Settings.h) | Compile the XIAO ESP32C3 and test parser, loss counters and delivery |
| RP2040 PIO, DMA or telemetry | [KeelbitRP2040.ino](firmware/KeelbitRP2040/KeelbitRP2040.ino), [USB tool](tools/keelbit.py) | Compile the XIAO RP2040 and test record, replay and continuity |
| Host tools or documentation | [Firmware guide](docs/firmware.md), [results](docs/results.md), [tests](tests) | Run the Python suite, follow links and check rendered figures |
| PCB, RF path or components | [Hardware guide](hardware/README.md), [KiCad project](hardware/Keelbit.kicad_pro), [BOM](hardware/BOM.csv) | Run ERC, DRC, schematic parity and fabrication checks |
| Case, clearances or CAD images | [Enclosure guide](enclosure/README.md), [case.py](enclosure/case.py), [render_case.py](tools/render_case.py) | Rebuild both variants and check interference, meshes and renders |

## Protect the receiver

- Keep the VHF path receive-only. Restrict radio modes to sleep, standby and receive. Exercise the demodulator with synthetic samples or private recordings. Never transmit test packets on marine channels.
- The radio listens to one channel at a time. A is 161.975 MHz and B is 162.025 MHz. Keep the 9,600 bit/s decoder and 76,800 samples/s capture in agreement. Verify chronology through both RP2040 and ESP32-C3 packing paths.
- Only emit CRC-valid frames. Keep USB diagnostics distinct from `!AIVDM` lines. Reset partial frames on discontinuities. Count a multipart AIS message once. Preserve separate counters for acquisition, decode, queue and network losses.
- A build or simulated I2S replay cannot establish physical RF, Wi-Fi or mechanical performance. Clearly identify the board, firmware, antenna and kind of evidence. Keelbit is experimental and unsuitable for navigation.

## Test software

Use Python 3.10+ and a C++17 compiler. On Windows run from a Visual Studio Developer Prompt. The tests use synthetic samples, temporary files and loopback. A physical radio and Wi-Fi credentials are unnecessary.

```sh
python -m unittest discover -s tests -v
```

Add a regression test for each bug. For changes to shared firmware compile both sketches with Arduino CLI, Espressif 3.0.7 and Earle Philhower RP2040 3.8.0. These commands only build.

```sh
arduino-cli compile --library firmware/libraries/KeelbitCore --fqbn esp32:esp32:XIAO_ESP32C3 firmware/Keelbit
arduino-cli compile --library firmware/libraries/KeelbitCore --fqbn rp2040:rp2040:seeed_xiao_rp2040 firmware/KeelbitRP2040
```

For offline replay with GCC or Clang, use a local trace and its actual channel. Output contains recoverable vessel information. Keep it local.

```sh
mkdir -p build
c++ -std=c++17 -O2 tests/native.cpp -o build/replay
./build/replay sample.xlraw B trace
```

## Work at the bench

1. Confirm which controller, radio and USB port are connected. Use the [wiring table](docs/firmware.md#radio-and-wiring). Power down for rewiring. The radio takes 3.3 V. Keep the VHF and Wi-Fi antennas separate.
2. Check for an active recorder, serial monitor or AIS-catcher process before opening a port. One process owns the port at a time. Preserve an in-progress run. Only flash or change live station settings within the scope of the user's request.
3. For an authorized test, install `pyserial` and substitute the actual port below. Check radio state, chip ID 0x12, receive mode 0x0D and advancing counters. Let automatic tuning settle before recording. Use a fresh filename.
4. Save the original tuning mode and channel, then restore them after the trial. A fixed-offset trial should record the actual correction, bandwidth, elapsed time, sample gaps and CRC-valid count. Compare only simultaneous reference counts on the same channel. Describe sequential antenna tests as separate observations.

```sh
python tools/keelbit.py --port COM7 status
python tools/keelbit.py --port COM7 auto B
python tools/keelbit.py --port COM7 status
python tools/keelbit.py --port COM7 record sample.xlraw --seconds 60 --trace
```

The telemetry command uses the RP2040. See the [firmware guide](docs/firmware.md) for plain raw samples, ESP32-C3 setup and local reception. Run `python tools/scope.py sample.xlraw -o sample.capture.html` to inspect a recording offline. Use fresh output filenames. Keep Wi-Fi provisioning, external feeds and intentional changes to other receivers separate from decoding tests.

## Rebuild hardware

Select A2 for XL1278-SMT or [B1](hardware/B1/README.md) for E22-170M22S. Keep the two independent KiCad projects, radio pin maps and order ZIPs distinct. B1 fixes RXEN high and TXEN low. Never use an SX1278 sketch as an E22 driver. The [B1 enclosure](enclosure/B1/README.md) shares the A2 base. For B1, add `--b1` to the fabrication, fit-sheet and enclosure commands. Rebuild the [paired options](hardware/panels/README.md) after changing either board, then run `python tools/check_pair.py`.

Edit the native schematic, PCB and local footprint libraries in KiCad 9.0.7. Refill both copper zones after layout changes. See [comparison renders](docs/board-views.md) for the same-scale gallery. Check the RF pair orientation, continuous ground beneath the feed, USB overhang, through-hole connector orientation and case clearances. Keep the BOM, footprint template and CAD models aligned. A2 uses a right-angle SMA jack opposite USB-C.

```sh
python tools/fabricate.py
python tools/fabricate.py --build
python tools/fit_sheet.py
kicad-cli sch export pdf -o docs/schematic.pdf hardware/Keelbit.kicad_sch
```

The first command verifies the shipped ZIP. The build runs ERC, DRC and schematic parity before regenerating the bare-board package. The fit sheet needs ReportLab and pypdf. Review any changed dimensions, holes and net assignments against the drawing before changing revision-specific checks in [fabricate.py](tools/fabricate.py). Inspect the actual exported layers and PDF. Never order boards automatically.

For a mechanical change, use CadQuery 2.6.1 and trimesh. Regenerate component models with `python hardware/make_models.py` when their geometry changes. Run `python enclosure/case.py` for the shared base, SMA lid and wire lid. Follow the [render instructions](enclosure/README.md#render-the-assembly) for the KiCad GLB and Blender images. Check both USB and SMA plug access and screw lengths. Repeat the test suite after regeneration.

## Finish the change

- Keep raw captures, generated capture viewers, NMEA payloads, vessel identifiers, exact station locations, credentials and local paths out of commits. Use aggregate measurements and synthetic fixtures. Attribute map data.
- Review `git diff`, `git diff --cached --stat` and `git diff --cached --check`. Commit relevant source, tests and regenerated assets together. Respect the MIT software and CERN-OHL-P-2.0 hardware licenses.
- Report what changed, the tests actually run and any unverified physical work. When publishing, verify the remote commit and download links. Never claim a field result from a build or a render.
