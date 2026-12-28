# Firmware, wiring and USB tools

[Project overview](../README.md) · [A2 carrier](../hardware) · [Bench results](results.md)

A compact, receive-only AIS receiver for Wi-Fi and USB. A **Seeed XIAO ESP32C3** reads an **XL1278-SMT** radio and sends standard `!AIVDM` sentences to AIS-catcher. A second firmware target runs on the XIAO RP2040 for bench tests over USB.

**Prototype status** • An RP2040, the XL1278-SMT and a 45 cm indoor wire received live, CRC-valid vessel reports on both AIS frequencies, tested one at a time. The ESP32-C3 firmware has been compiled. Its shared C++ decoder has also been tested with real recordings. The ESP32-C3 assembly and Wi-Fi link still need bench validation. Use Keelbit for experiments only. It misses traffic and is unsuitable for navigation or collision avoidance.

## Radio and wiring

This guide applies to the **XL1278-SMT** and the [A2 board](../hardware). The [E22 B1](../hardware/B1) uses a different radio protocol and pin map.

The SX1278 runs in continuous FSK receive mode. The chip handles RF filtering and demodulation, while the controller samples the raw DIO2 levels at 76,800 samples/s. No LoRa packets or VHF transmit modes are used. A single radio selects either A (161.975 MHz) or B (162.025 MHz). Simultaneous reception needs a second radio.

| XL1278-SMT | XIAO | ESP32C3 GPIO | RP2040 GPIO |
|---|---|---:|---:|
| VCC | 3V3 | – | – |
| GND | GND | – | – |
| NSS | D2 | 4 | 28 |
| REST | D3 | 5 | 29 |
| DIO2 | D4 | 6 | 6 |
| SLCK | D8 | 8 | 2 |
| MISO | D9 | 9 | 4 |
| MOSI | D10 | 10 | 3 |

Power through the XIAO USB-C port. The radio uses **3.3 V only**. Fit a 10 kΩ pull-up from NSS to 3V3. This keeps the radio deselected during ESP32-C3 boot when D9 is a strapping pin. Attach the XIAO's separate 2.4 GHz antenna before enabling Wi-Fi. For indoor reception, start with a 45–46 cm vertical wire on the radio ANT pad. On the printed side, text upright and the 12-pad row at the bottom, ANT is the outer square hole at the upper-right corner. The neighboring hole is ground.

Check the module layout before ordering. The XL1278-SMT board we tested can tune to AIS frequencies, but a board sold for 433 MHz may have poor sensitivity at 162 MHz. Matching parts and crystals vary by batch. A DRF1278F, Ra-02 or generic SX1278 module may have a different footprint or pinout.

## Build and configure

Run all shell commands from the repository root. The sketchbook is [firmware](../firmware). In Arduino IDE set it as the sketchbook folder and select the correct XIAO. Alternatively use Arduino CLI with the Espressif ESP32 core 3.0.7 or Earle Philhower's Arduino-Pico 3.8.0 installed.

```sh
arduino-cli compile --library firmware/libraries/KeelbitCore --fqbn esp32:esp32:XIAO_ESP32C3 firmware/Keelbit
arduino-cli compile --library firmware/libraries/KeelbitCore --fqbn rp2040:rp2040:seeed_xiao_rp2040 firmware/KeelbitRP2040
```

Upload only the sketch for the connected device. On ESP32C3 use USB CDC on boot. USB serial runs at 115200 baud. With Python 3.10+ and pyserial, substitute the actual USB port and LAN address.

```sh
python -m pip install pyserial
python tools/keelbit.py --port COM7 status
python tools/keelbit.py --port COM7 auto A
python tools/keelbit.py --port COM7 listen
```

Use Ctrl+C to exit the listener.

### Connect directly over USB

On a wired RP2040, the shortest path is AIS-catcher's serial input. Close the Arduino Serial Monitor and any other program using the board. Replace COM7 with the actual USB port.

```sh
AIS-catcher -e 115200 COM7
```

This worked with [AIS-catcher v0.71 on Windows](https://github.com/jvde-github/AIS-catcher/releases/tag/v0.71). On Linux a typical path is `/dev/ttyACM0`. Use a data cable. Only one program can own the serial port at once. Stop the receiver with Ctrl+C before recording or changing channels over USB.

For software expecting UDP, start a separate local listener, then run the bridge in a second terminal. The bridge checks the NMEA fields and checksum. It forwards each valid fragment with CRLF to **127.0.0.1 only** and ignores status lines. It works with Wi-Fi off.

```sh
# Terminal 1
AIS-catcher -x 127.0.0.1 10110

# Terminal 2
python tools/keelbit.py --port COM7 bridge --udp-port 10110
```

### Use the ESP32C3 over Wi-Fi

On the ESP32C3 the following commands provision a 2.4 GHz Wi-Fi station and save tuning preferences. Enter the password at the prompt. Wi-Fi is off on a fresh board. Credentials are sent over USB and stored in ordinary unencrypted flash on the device. Never commit a flash dump. Use `forget` to remove the saved network configuration.

```sh
python tools/keelbit.py --port COM7 wifi "Your WiFi" 192.0.2.10 --udp-port 10110
python tools/keelbit.py --port COM7 save
python tools/keelbit.py --port COM7 status
```

Replace the example address with the **computer running AIS-catcher**. Each UDP datagram contains one NMEA sentence and CRLF. On that computer, start a separate local listener for testing.

```sh
AIS-catcher -x 192.0.2.10 10110
```

See the [AIS-catcher UDP input instructions](https://jvde-github.github.io/AIS-catcher-docs/configuration/input/udp/). Use your LAN interface and a free port, with access restricted to the receiver. UDP input has no authentication. The web dashboard port is unrelated. Leave existing receivers separate when comparing results.

## Tuning and recording

Each fresh board starts on channel A at nominal tuning with automatic correction enabled. The tuner measures frequency error on strong bursts lasting 17–31 ms. Three observations within 550 Hz of their median are required. It waits for quiet, ignores residuals below 425 Hz and inhibits changes for 45 seconds after a valid decode. A change discards in-flight samples. Automatic changes never write flash. In sparse traffic it may take a while to acquire.

```sh
python tools/keelbit.py --port COM7 auto B
python tools/keelbit.py --port COM7 tune A 3000 --bw 10
python tools/keelbit.py --port COM7 record sample.raw --seconds 60
```

Manual tuning disables automatic adjustment until `auto` is used again. The offset is in Hz and limited to ±8000. +3000 worked for the prototype. Other boards may need a different correction. The bandwidth codes 5, 6, 8, 10, 12, 16 and 21 select approximately 5.208, 6.250, 7.813, 10.417, 12.5, 15.625 and 20.833 kHz single-sided. Start at 10. Narrower settings leave less room for oscillator error.

The RP2040 allows 1–3,600 seconds per recording and the ESP32-C3 allows 1–300 seconds. A recording contains every demodulated digital level, packed chronologically starting at bit 0 of each byte. One second occupies 9,600 bytes. Recording holds the tuning fixed and pauses regular USB output on ESP32-C3. UDP output continues. The radio does not expose RF I/Q samples. Both tools reject discontinuous captures.

### Compare the SX1278 receive modes

The RP2040 bench firmware can test reduced gain, hardware clock recovery or a fixed-length SPI packet read. First let automatic mode settle and record the offset for your module. Replace +2850 below with that correction. These settings are temporary. Keep the antenna and channel fixed in a comparison.

```sh
python tools/keelbit.py --port COM7 tune A 2850 --bw 10 --gain 2
python tools/keelbit.py --port COM7 tune A 2850 --bw 10 --bit-sync
python tools/keelbit.py --port COM7 tune A 2850 --bw 10 --fifo
python tools/keelbit.py --port COM7 status
python tools/keelbit.py --port COM7 listen
# Stop listening with Ctrl+C, then restore automatic continuous reception.
python tools/keelbit.py --port COM7 auto A
```

G1 is maximum gain. G2 through G6 progressively reduce it. The default continuous mode leaves hardware bit synchronization off. The experimental `--fifo` mode selects clock recovery and G1. It reads a fixed 28-byte block after a training match, skipping DIO2 sampling. Raw recording is unavailable in this mode. Long messages can run out of space before the closing flag. Read the [bench results](experiments.md) before choosing a setting.

On RP2040, `extra` counts newly recovered short messages. `dec_permille` gives the decoder time including packet delivery over the last 2,400 DMA words, in thousandths of one core. In packet mode, `fifo=1`, `packets` counts blocks and `gaps` counts FIFO overruns. A serial terminal can send `F1` for private diagnostic lines of the form `F,block,elapsed_ms,valid,hex` and `F0` to stop. These contain recoverable vessel information. Keep them private.

### Inspect a recorded burst

The RP2040 can include radio telemetry alongside all the raw DIO2 levels. Let automatic tuning settle before starting. During the recording the frequency is held constant. These commands produce a binary trace, its JSON sidecar and an offline viewer. Python's standard library suffices to build the viewer.

```sh
python tools/keelbit.py --port COM7 record sample.xlraw --seconds 60 --trace
python tools/scope.py sample.xlraw -o sample.capture.html
```

Open `sample.capture.html` in a browser. Click the signal timeline or choose a burst. Zoom to 5 ms or 1 ms and drag the slider to inspect the raw levels. To switch between recordings in one view, pass multiple `.xlraw` paths before `-o`. Optional labels identify the setups without including local file paths.

```sh
python tools/scope.py wire.xlraw coax.xlraw --label Wire --label SMA -o compare.capture.html
```

The UI uses a seven-reading average, 7 dB above the recording's median, to locate possible bursts lasting 12–65 ms. It shows a peak window if none qualify. The live decoder runs independently on all samples. Triangles indicate USB reports at 10 ms resolution. A check mark means that a report was logged close to the end of the selected burst. The association is approximate.

Keep the `.xlraw.json` sidecar beside its trace. It contains channel settings and relative report times. The viewer omits decoded payloads and still contains raw samples from which vessel data can be recovered. Keep captures and generated HTML private.

At 2,400 records per second the trace uses 19,200 bytes/s. Each little-endian eight-byte record has this layout.

| Byte offset | Type | Value |
|---:|---|---|
| 0 | uint32 | DIO2 levels, earliest at bit 0 |
| 4 | uint8 | RSSI register count, multiply by −0.5 for uncalibrated dBm |
| 5 | int16 | Frequency error register, multiply by 32,000,000 / 524,288 for Hz |
| 7 | uint8 | DMA words waiting behind this one when the telemetry was read |

A nonzero backlog indicates late telemetry. DIO2 timing comes from the hardware sampler. A DMA overrun or missing USB block invalidates the capture.

## Decoder and tests

The shared C++ decoder uses eight clock phases at 9,600 bit/s with five majority filter widths and 13 additional decisions for pulses that favour high or low levels. It checks training, NRZI transitions, HDLC flags, bit stuffing, the X.25 frame check and message type. Multiple successful phases for a single frame produce only one report. The ESP32-C3 captures with I2S DMA. The RP2040 uses PIO DMA. Test inputs use synthetic payloads and local files. No live station data, network configuration or location is required.

```sh
python -m unittest discover -s tests -v
c++ -std=c++17 -O2 tests/native.cpp -o replay
./replay sample.raw A
```

The test command works with GCC, Clang or a Visual Studio Developer Prompt. The test executable also accepts a third argument `trace` to replay the bench's 8-byte raw/telemetry records or `i2s` for pre-conversion little-endian 16-bit I2S DMA slots.

### Compare saved data

```sh
c++ -std=c++17 -O2 tools/replay.cpp -o compare
./compare sample.xlraw A
./compare sample.xlraw A --enhanced --timed
c++ -std=c++17 -O2 tools/fifo_model.cpp -o fifo-model
./fifo-model sample.xlraw
```

The first command after compiling reproduces the original five filters. The enhanced option evaluates each of the additional decisions separately as a cross-check on the optimized firmware. With `--timed`, each line starts with the one-based sample of the closing flag and the source of the result. The FIFO model estimates how many short messages could fit in one SPI block. Its optional `--events` output contains phase number, closing sample and payload in hexadecimal. Phases 0–7 are fixed and 8 picks a single phase from training. All three tools can reveal private traffic.

## References and licenses

- [Seeed XIAO ESP32C3 pinout and design resources](https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/)
- [XL1278-SMT archived manufacturer drawing](https://github.com/matburnham/lora-breakout/blob/main/Docs/screencapture-hr-wt-html-products-XL1278-SMT-59-html-2021-02-26-15_49_33.png)
- [Semtech SX127x data sheet](https://datacapturecontrol.com/docs/datasheets/sx1276-sx1277-sx1278-sx1279-datasheet.pdf)
- [ESP-IDF I2S for ESP32-C3](https://docs.espressif.com/projects/esp-idf/en/v5.1/esp32c3/api-reference/peripherals/i2s.html)

Software and documentation are under the [MIT license](../LICENSE). Original board and mechanical design files are under [CERN-OHL-P-2.0](../LICENSES/CERN-OHL-P-2.0.txt). Third-party modules and linked references retain their own licenses.
