# Keelbit B1 · E22-170M22S

**Work in progress.** This is an unbuilt receive-only prototype for the XIAO ESP32C3 and the 150–170 MHz Ebyte SPI radio. Its 22-pad footprint and command protocol differ from the [A2 carrier](../README.md). Confirm the exact model and fit before spending money. The A2 firmware cannot drive this radio.

[Order ZIP](fab/Keelbit-B1-JLCPCB.zip) · [Print the template](../../docs/b1-fit-check.pdf) · [Schematic](../../docs/b1-schematic.pdf) · [Bill of materials](BOM.csv) · [Case](../../enclosure/B1) · [KiCad project](Keelbit-B1.kicad_pro)

![B1 board rendered in KiCad with a shielded E22-170M22S, USB-C at left and a right-angle SMA at right](../../docs/b1-board.png)

## Order and identify the parts

Upload the unopened B1 ZIP for **one design, single PCB, 58 × 36 mm, two layers, 1.6 mm FR-4, 1 oz outer copper**. Order a bare board with tented vias and standard green solder mask. Choose lead-free HASL or ENIG. Leave assembly and stencil off. The ZIP includes seven Gerbers and two metric drill files. The [paired alternatives](../panels) are for a separate order.

Use the **E22-170M22S** with castellated contacts and SPI. The suffix matters. The M30S has a different footprint, the T-series exposes a serial protocol, and the 400 and 900 MHz variants target other bands. Ebyte [specifies 150.125–170.125 MHz](https://www.cdebyte.com/products/E22-170M22S/1), which includes both AIS channels. LoRa sensitivity figures do not predict AIS performance.

Print the template on A4 at 100%, check the 50 mm ruler and lay both modules on the top view. Use Ebyte's [pin definitions](https://www.cdebyte.com/products/E22-170M22S/2) and [mechanical drawing](https://www.cdebyte.com/Uploadfiles/Picture/2025-8-18/20258181030503059.jpg). On B1 the drawing's component view is rotated 180°. Pin 1 is upper left. The radio's IPEX socket goes at the **upper right**, next to the SMA. Each side has three contacts, a 5.57 mm centre-to-centre gap and eight more contacts. Pitch within each group is 1.27 mm. The radio body measures 14 × 20 mm. The lands are 2.50 × 0.86 mm.

## Connections

| E22 pin | Signal | XIAO or board connection |
|---|---|---|
| 1–5, 10–12, 20, 22 | Ground | Ground planes |
| 6 | RXEN | Fixed high at 3.3 V |
| 7 | TXEN | Fixed low at ground |
| 8 | DIO2 | Leave open |
| 9 | VCC | XIAO 3V3, 100 nF and 10 µF bypass |
| 13 | DIO1 | D5, GPIO7, packet interrupt |
| 14 | BUSY | D4, GPIO6 |
| 15 | NRST | D3, GPIO5 |
| 16 | MISO | D9, GPIO9 |
| 17 | MOSI | D10, GPIO10 |
| 18 | SCK | D8, GPIO8 |
| 19 | NSS | D2, GPIO4, 10 kΩ pull-up |
| 21 | ANT | J1 centre, between two grounds |

The fixed switch connections select the receive path. Firmware must also stay in receive, standby or sleep. Never use a transmit example or tie DIO2 to TXEN. The only radio that should transmit is the XIAO's Wi-Fi interface.

## Build and inspect

1. Fit R1, C1 and C2 first. Check for shorts. The XIAO's USB-C connector is the only supply. Leave 5V, the underside battery pads, D0 and D1 unconnected. Mount without headers.
2. Align the radio component side up. Tack opposite corners, verify the gap and pin numbers, then solder the remaining castellations. With power off, verify every signal and check the switch straps. Confirm the 3.3 V rail is clear of ground.
3. Fit the [right-angle SMA jack](../README.md#right-angle-connector) with its barrel pointing right. Solder all four shield posts. For a whip instead, use a 45–46 cm vertical wire in J1's centre hole. Leave U2's IPEX socket empty. Attach the 2.4 GHz antenna to **U1**, then route the coax through the cable slot.
4. Check for 3.3 V at U2 pin 9. On first power, verify BUSY, reset and the SPI interface with SX1262-specific software. Check the module clock configuration and the antenna switch before comparing A and B. Use only a dedicated, DC-free receive antenna.

### RF path

U2 pin 21 and J1 share a centreline. The 10.60 mm top-side feed has a 1.42 mm neck at 0.82 mm width and a 9.18 mm section at 1.30 mm width. The 0.25 mm coplanar gap and solid rear ground use the [A2 impedance estimate](../README.md#vhf-layout). The digital lines run around the radio, away from the feed. Both neighbouring RF grounds have short connections to the ground plane. This is a nominal 50 Ω design with no measured impedance or receiver sensitivity.

### What has been tested

KiCad ERC, DRC, schematic parity, Gerber nets, plated and non-plated holes, mesh integrity and CAD clearance checks passed. The radio model is an approximate envelope. We still need physical fit, a live E22 test and an ESP32-C3 Wi-Fi trial. A different radio, the SX1278 on a wired RP2040, recovered real AIS using a 16-bit training match and a 28-byte packet read over SPI. That experiment motivates B1. Long reports such as type 5 exceed this capture length.

## Rebuild

Keep the repository directory structure so the shared [STEP models](../models) resolve. Open [the schematic](Keelbit-B1.kicad_sch) and [layout](Keelbit-B1.kicad_pcb) in KiCad 9.0.7. Refill both planes after edits. Run these commands from the repository root.

```sh
python tools/fabricate.py --b1 --build
python tools/fit_sheet.py --b1
kicad-cli sch export pdf -o docs/b1-schematic.pdf hardware/B1/Keelbit-B1.kicad_sch
kicad-cli pcb render -o docs/b1-board.png --width 1800 --height 1130 --quality high --background opaque --rotate "326,0,339" --zoom 1.01 hardware/B1/Keelbit-B1.kicad_pcb
```

[Original hardware license](../../LICENSES/CERN-OHL-P-2.0.txt)
