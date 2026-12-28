# Keelbit

**A pocket-sized AIS receiver built from a LoRa module and a XIAO.** Pick one marine AIS channel, decode the bursts on the microcontroller and send standard `!AIVDM` sentences to [AIS-catcher](https://github.com/jvde-github/AIS-catcher) over Wi-Fi or USB.

[Build guide](hardware) · [Shop for parts](docs/parts.md) · [Firmware](docs/firmware.md) · [Results](docs/results.md) · [Gerbers](hardware/fab/Keelbit-A2-JLCPCB.zip) · [Print the case](enclosure)

![Keelbit A2 CAD render showing the closed case next to the populated board in its base](docs/case-pair.png)

*The A2 Wi-Fi build has a right-angle SMA jack opposite USB-C. This render uses the KiCad board and printable case. The separate Wi-Fi antenna and cable are omitted.*

> **What works today**
>
> A wired XIAO RP2040, an XL1278-SMT and a 45 cm indoor wire decoded live AIS on both channels, one at a time. The XIAO ESP32C3 firmware compiles. The Wi-Fi link, A2 PCB and enclosure still need a physical build and test. Keelbit misses traffic. Use it for experiments only, never for navigation or collision avoidance.

## What can a 45 cm wire hear?

**88 valid AIS messages in ten minutes.** The bench receiver picked up four vessels on the Scheldt. All four also appeared on a separate local AIS-catcher station. The reference counted 370 messages on the same channel in that window.

![Ten-minute reception comparison with a close-up of the Keelbit positions on the Scheldt](docs/reception.png)

The bar chart compares **channel A only**. The reference map includes both channels. The antennas and installations differed. Read [how the map and counts were made](docs/results.md), or download the [measurements as CSV](docs/measurements.csv). River geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

## A parts target under €15

The low-cost version uses the XIAO's USB-C connector for power and a piece of wire for VHF. The radio and controller were listed together for **€10.36** on AliExpress. With a €1 PCB share and €0.30 allowance for passives and wire, the estimate is **€11.66 per receiver**. Shipping, cable, optional right-angle SMA jack and case are extra. The [shopping guide](docs/parts.md) includes the exact variants, European suppliers and Amazon links for Belgium, Germany, France, Spain and the US.

![KiCad render of the 58 by 36 millimetre green PCB with the XIAO, XL1278-SMT and optional SMA jack](docs/board.png)

| Get started | Files |
|---|---|
| Check your modules | [Print at 100%](docs/fit-check.pdf) · [Pinout](hardware#check-the-modules-first) · [Bill of materials](hardware/BOM.csv) |
| Order a bare two-layer board | [Download A2 Gerbers and drills](https://github.com/TheProfessorBE/Keelbit/raw/refs/heads/main/hardware/fab/Keelbit-A2-JLCPCB.zip) · [JLCPCB settings](hardware#order-a-prototype) |
| Edit the design | [KiCad project](hardware/Keelbit.kicad_pro) · [Schematic PDF](docs/schematic.pdf) · [Board layout](hardware/Keelbit.kicad_pcb) |
| Print a case | [Base](enclosure/base.stl) · [Wire lid](enclosure/lid-wire.stl) · [Right-angle SMA lid](enclosure/lid-sma.stl) · [STEP files and exploded view](enclosure) |
| Flash the controller | [ESP32C3 Wi-Fi](firmware/Keelbit) · [RP2040 USB](firmware/KeelbitRP2040) · [Build and setup](docs/firmware.md) |

Use the **standard headerless XIAO ESP32C3** and check the XL1278-SMT pad layout before ordering. The radio in the prototype was sold for 433 MHz. Other modules with the same chip can have very different matching networks and footprints. The short VHF feed and ground vias on the carrier cannot fix a poorly matched radio.

## How it works

The trick is the SX1278's continuous FSK mode. The radio demodulates the signal and exposes a stream of high and low levels on DIO2. The XIAO samples it eight times per bit and checks the frame before outputting a message.

| Stage | What happens |
|---|---|
| Tune | Select A at 161.975 MHz or B at 162.025 MHz. One radio covers one channel at a time. |
| Sample | RP2040 PIO or ESP32C3 I2S captures 76,800 levels per second into DMA buffers. |
| Decode | The same C++ code on both targets tries eight sample phases and five filter widths. It checks NRZI, HDLC bit stuffing and the AIS frame checksum, then removes duplicate decodes. |
| Deliver | USB carries NMEA on both targets. The ESP32C3 adds UDP over 2.4 GHz Wi-Fi. The VHF radio stays in receive mode. |

### Why automatic tuning matters

![Paired one-minute recordings, showing the stuck DIO2 output at nominal tuning and useful transitions after a 3 kHz correction](docs/tuning.png)

The highlighted burst in the first recording looked promising until we checked the raw bits. DIO2 was high almost the entire time. A **+3 kHz** correction brought the signal back into the filter, and the next minute yielded six good packets. The tuner now waits for several bursts to agree before changing frequency. A valid decode holds the setting steady. [See the measurements and limits](docs/results.md#what-the-tuner-changed).

## Connect to AIS-catcher

After [flashing the firmware](docs/firmware.md#build-and-configure), substitute your serial port and the IPv4 address of the computer running AIS-catcher. Wi-Fi starts off. The provisioning tool asks for the password over USB.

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

The most useful next result is a physical ESP32C3 board test with Wi-Fi active. Please include the module marking, antenna, channel, correction, duration, valid count and DMA loss counters. Omit credentials, station addresses and vessel identifiers.

[MIT](LICENSE) covers software and original documentation. [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt) covers the original hardware and enclosure. Third-party designs, data and trademarks retain their respective rights.
