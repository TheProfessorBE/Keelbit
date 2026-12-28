# Keelbit

**Keelbit runs the complete AIS frame decoder on the ESP32-C3 and sends the results over Wi-Fi.** A low-cost XL1278-SMT radio demodulates one VHF channel. The XIAO ESP32C3 recovers the bits, checks the frame checksum and emits standard `!AIVDM` sentences over UDP or USB. You can receive these with [AIS-catcher](https://github.com/jvde-github/AIS-catcher) or another NMEA application.

[Build guide](hardware) · [Shop for parts](docs/parts.md) · [Firmware](docs/firmware.md) · [Results](docs/results.md) · [Gerbers](hardware/fab/Keelbit-A2-JLCPCB.zip) · [Print the case](enclosure)

![Keelbit A2 CAD render showing the closed case next to the populated board in its base](docs/case-pair.png)

*The A2 Wi-Fi build has a right-angle SMA jack opposite USB-C. This render uses the KiCad board and printable case. The separate Wi-Fi antenna and cable are omitted.*

> **What works today**
>
> A wired XIAO RP2040, an XL1278-SMT and a 45 cm indoor wire decoded live AIS on both channels, one at a time. The XIAO ESP32C3 firmware compiles. The Wi-Fi link, A2 PCB and enclosure still need a physical build and test. Keelbit misses traffic. Use it for experiments only, never for navigation or collision avoidance.

## What can a 45 cm wire hear?

**88 messages on A and 45 on B** in separate ten-minute recordings on the Scheldt. We checked every payload by replaying the recorded bits. The two maps use the same scale.

![Ten minutes per channel on the Scheldt. Keelbit received 88 messages on A and 45 on B. The RTL-SDR and AIS-catcher station counted 370 on A and 322 on B.](docs/reception.png)

Our reference station used an **RTL-SDR USB dongle** to capture the radio signal and **AIS-catcher** on a computer to decode it. That station counted **370 on A** during the A run and **322 on B** during the B run. The bars compare the same channel in each window. The shaded reference areas include both channels. Antennas, locations and traffic differed, so these counts cannot predict sensitivity or range.

A later [external antenna test](docs/results.md#wire-and-external-antenna) heard six vessels reporting positions, up from four with the wire. The two runs had almost the same total count. Twenty of the 82 reports on the external antenna came from one shore station.

[Read the test method](docs/results.md) · [Download measurements](docs/measurements.csv) · [Counts per minute](docs/minutes.csv)

River geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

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

Use the **standard headerless XIAO ESP32C3** and check the XL1278-SMT pad layout before ordering. The prototype radio carries **both 433M and 169M labels**. It was sold as 433 MHz. Its RF matching remains unverified. [Check the radio variant](docs/parts.md#which-radio-variant) before buying. Budget [about 0.5 W at USB](hardware#estimated-usb-power) for continuous Wi-Fi operation pending measurement.

## How it works

**Keelbit needs no RTL-SDR or host computer for AIS frame decoding.** The computer or phone receiving the sentences can display positions, log traffic or forward messages. The optional offline tools are for development.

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
