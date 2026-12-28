# Keelbit

> **Work in progress. Nothing here is finished.** Both PCBs, the enclosures and the firmware are experimental. The live results below come from a hand-wired RP2040 prototype. Neither carrier has been built or tested yet. Expect missed traffic. Never use Keelbit for navigation or collision avoidance.

Keelbit is an open-source, single-channel AIS receiver for Wi-Fi and USB. **The ESP32-C3 runs the full AIS frame decoder on the board.** It checks each frame and sends standard `!AIVDM` sentences to [AIS-catcher](https://github.com/jvde-github/AIS-catcher) or another NMEA application. A microcontroller, one small radio and a USB-C cable take the place of a dedicated decoding computer.

[Results](docs/results.md) · [Parts](docs/parts.md) · [A2 firmware](docs/firmware.md) · [Board files](#choose-a-board) · [Order options](hardware/panels)

![A2 on the left with its blue XL1278-SMT. B1 on the right with its shielded E22-170M22S.](docs/compare-boards.png)

*Same-scale CAD renders from the two KiCad projects. Both designs have USB-C power, a separate Wi-Fi antenna and a right-angle SMA jack opposite USB.*

## Choose a board

| | A2 · XL1278-SMT | B1 · E22-170M22S |
|---|---|---|
| Radio | SX1278 continuous FSK | SX1262, 150–170 MHz, SPI packet experiment |
| Evidence | Wired RP2040 receives A and B separately. ESP32-C3 code compiles. | PCB and case checked in CAD. SX1262 reception still untested. |
| Build | [Guide](hardware) · [BOM](hardware/BOM.csv) · [Full-size template](docs/fit-check.pdf) | [Guide](hardware/B1) · [BOM](hardware/B1/BOM.csv) · [Full-size template](docs/b1-fit-check.pdf) |
| Design | [KiCad](hardware/Keelbit.kicad_pro) · [Schematic](docs/schematic.pdf) | [KiCad](hardware/B1/Keelbit-B1.kicad_pro) · [Schematic](docs/b1-schematic.pdf) |
| Bare PCB | [Download A2 Gerbers and drills](https://github.com/TheProfessorBE/Keelbit/raw/refs/heads/main/hardware/fab/Keelbit-A2-JLCPCB.zip) | [Download B1 Gerbers and drills](https://github.com/TheProfessorBE/Keelbit/raw/refs/heads/main/hardware/B1/fab/Keelbit-B1-JLCPCB.zip) |
| Print | [Base](enclosure/base.stl) · [SMA lid](enclosure/lid-sma.stl) · [Wire lid](enclosure/lid-wire.stl) | [Base](enclosure/base.stl) · [SMA lid](enclosure/B1/lid-sma.stl) · [Wire lid](enclosure/B1/lid-wire.stl) |

Use the ZIP matching your radio. Each contains one **58 × 36 mm** design, two layers, 1.6 mm FR-4, 1 oz copper. Order the bare boards separately for finished edges. [Optional paired layouts](hardware/panels) fit both on a single 58 × 74 mm piece. [A2](enclosure) and [B1](enclosure/B1) have printable parts, STEP models and exploded views.

![Bare boards with identical controller pads and two different radio footprints](docs/compare-bare.png)

*Bare boards at the same scale. The two rows of B1 radio pads and the three-pad antenna group distinguish it from A2.*

<details>
<summary>See the angled board renders and the two cases</summary>

| A2 · XL1278-SMT | B1 · E22-170M22S |
|---|---|
| ![A2 board](docs/board.png) | ![B1 board](docs/b1-board.png) |
| ![A2 in the teal enclosure](docs/case-pair.png) | ![B1 in the blue enclosure](docs/b1-case-pair.png) |
| ![A2 exploded view](docs/case-exploded.png) | ![B1 exploded view](docs/b1-case-exploded.png) |

[Reproduce these renders](docs/board-views.md)

</details>

## What can a 45 cm wire hear?

**88 messages on A and 45 on B** in separate ten-minute recordings on the Scheldt. We checked every payload by replaying the recorded bits. The two maps use the same scale.

![Ten minutes per channel on the Scheldt. Keelbit received 88 messages on A and 45 on B. The RTL-SDR and AIS-catcher station counted 370 on A and 322 on B.](docs/reception.png)

Our reference station used an **RTL-SDR USB dongle** to capture the radio signal and **AIS-catcher** on a computer to decode it. That station counted **370 on A** during the A run and **322 on B** during the B run. The bars compare the same channel in each window. The shaded reference areas include both channels. Antennas, locations and traffic differed, so these counts cannot predict sensitivity or range.

A later [external antenna test](docs/results.md#wire-and-external-antenna) heard six vessels reporting positions, up from four with the wire. The two runs had almost the same total count. Twenty of the 82 reports on the external antenna came from one shore station.

[Read the test method](docs/results.md) · [Download measurements](docs/measurements.csv) · [Counts per minute](docs/minutes.csv)

River geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

## What changed after recording?

We saved the demodulator output before decoding. Replaying those **same samples** with a decoder that can follow narrower pulses kept all 133 original messages and recovered **15 more position reports**. Fourteen had a nearby position from the same vessel in the RTL-SDR reference data.

![Additional CRC-valid messages in each minute. A rose from 88 to 94 and B from 45 to 54.](docs/decoder.png)

On the external antenna, the highest gain and 10.4 kHz filter yielded 16 messages in 90 seconds. Reducing the gain or widening the filter yielded 10 each in separate 90-second windows. Traffic changed between runs, so these short tests support keeping the defaults for now.

**Can the radio deliver AIS over SPI?** The wired SX1278 delivered 60 blocks in six short trials. The RP2040 decoded 16 valid messages from those blocks without sampling DIO2. A separate decoder verified all 16. The experiment gives us a reason to try B1's SX1262. Its receiver has yet to hear its first AIS frame.

![Gain and filter measurements alongside six SPI packet trials on the SX1278](docs/radio-trials.png)

[Full test notes](docs/experiments.md) · [Decoder counts](docs/decoder-minutes.csv) · [19 radio trials](docs/radio-trials.csv) · [Six SPI trials](docs/spi-trials.csv)

## A parts target under €15

The low-cost version uses the XIAO's USB-C connector for power and a piece of wire for VHF. The radio and controller were listed together for **€10.36** on AliExpress. With a €1 PCB share and €0.30 allowance for passives and wire, the estimate is **€11.66 per receiver**. Shipping, cable, optional right-angle SMA jack and case are extra. The [shopping guide](docs/parts.md) includes the exact variants, European suppliers and Amazon links for Belgium, Germany, France, Spain and the US.

Use the **standard headerless XIAO ESP32C3** and check the XL1278-SMT pad layout before ordering. The prototype radio carries **both 433M and 169M labels**. It was sold as 433 MHz. Its RF matching remains unverified. [Check the radio variant](docs/parts.md#which-radio-variant) before buying. Budget [about 0.5 W at USB](hardware#estimated-usb-power) for continuous Wi-Fi operation pending measurement.

## How it works

**Keelbit needs no RTL-SDR or host computer for AIS frame decoding.** The computer or phone receiving the sentences can display positions, log traffic or forward messages. The optional offline tools are for development.

On A2 the trick is the SX1278's continuous FSK mode. The radio demodulates the signal and exposes a stream of high and low levels on DIO2. The XIAO samples it eight times per bit and checks the frame before outputting a message.

| Stage | What happens |
|---|---|
| Tune | Select A at 161.975 MHz or B at 162.025 MHz. One radio covers one channel at a time. |
| Sample | RP2040 PIO or ESP32C3 I2S captures 76,800 levels per second into DMA buffers. |
| Decode | The same C++ code on both targets tries eight sample phases, five majority filters and 13 alternatives for distorted pulses. It checks NRZI, HDLC bit stuffing and the AIS frame checksum, then removes duplicate decodes. |
| Deliver | USB carries NMEA on both targets. The ESP32C3 adds UDP over 2.4 GHz Wi-Fi. The VHF radio stays in receive mode. |

### Why automatic tuning matters

![Paired one-minute recordings, showing the stuck DIO2 output at nominal tuning and useful transitions after a 3 kHz correction](docs/tuning.png)

The highlighted burst in the first recording looked promising until we checked the raw bits. DIO2 was high almost the entire time. A **+3 kHz** correction brought the signal back into the filter, and the next minute yielded six good packets. The tuner now waits for several bursts to agree before changing frequency. A valid decode holds the setting steady. [See the measurements and limits](docs/results.md#what-the-tuner-changed).

## Connect to AIS-catcher

**Using the RP2040 bench receiver now?** After [flashing the firmware](docs/firmware.md#build-and-configure), close the serial monitor and point AIS-catcher directly at the USB port. Replace COM7 with your device.

```sh
AIS-catcher -e 115200 COM7
```

Direct USB and the [local UDP bridge](docs/firmware.md#connect-directly-over-usb) both passed [live tests](docs/results.md#ais-catcher-input-tests) with AIS-catcher v0.71. To examine your own samples, use the [offline burst viewer](docs/firmware.md#inspect-a-recorded-burst).

**For the ESP32C3 Wi-Fi build**, substitute your serial port and the IPv4 address of the computer running AIS-catcher. Wi-Fi starts off. The provisioning tool asks for the password over USB.

```sh
python -m pip install pyserial
python tools/keelbit.py --port COM7 status
python tools/keelbit.py --port COM7 auto A
python tools/keelbit.py --port COM7 wifi "Your WiFi" 192.0.2.10 --udp-port 10110
```

On the receiving computer, start a separate [AIS-catcher UDP input](https://jvde-github.github.io/AIS-catcher-docs/configuration/input/udp/) on the matching interface and port.

```sh
AIS-catcher -x 192.0.2.10 10110
```

## Test and contribute

Run the tests from the project root with Python 3.10+ and a C++17 compiler. No radio, private captures or Wi-Fi credentials are needed.

```sh
python -m unittest discover -s tests -v
```

[AGENTS.md](AGENTS.md) lists the build commands, bench workflow and hardware checks for coding agents and contributors.

The most useful next result is a physical ESP32C3 board test with Wi-Fi active. Please include the module marking, antenna, channel, correction, duration, valid count and DMA loss counters. Omit credentials, station addresses and vessel identifiers.

[MIT](LICENSE) covers software and original documentation. [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt) covers the original hardware and enclosure. Third-party designs, data and trademarks retain their respective rights.
