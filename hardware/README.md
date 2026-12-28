# Building the A2 carrier

For the Ebyte SX1262, use the [B1 build guide](B1). A2 and B1 share a case base. Each separate Gerber ZIP is a **single PCB with one design**. [Optional paired layouts](panels) are available for prototyping.

[Print the fit sheet](../docs/fit-check.pdf) · [Schematic](../docs/schematic.pdf) · [BOM](BOM.csv) · [Parts and prices](../docs/parts.md) · [Order ZIP](fab/Keelbit-A2-JLCPCB.zip)

![Keelbit A2 top side in KiCad with the two modules and optional SMA socket](../docs/board.png)

A2 is an **unbuilt prototype** with a right-angle SMA jack opposite USB-C. Use the A2 case files and order package together. The wired XIAO RP2040 prototype has received live AIS. The XIAO ESP32C3 version, PCB and case await physical validation. The render uses original, approximate component models. Use the mechanical drawings and your actual parts when checking fit.

## Check the modules first

1. Print the [A4 template](../docs/fit-check.pdf) at 100%. Measure the 50 mm line. Lay the two modules on the small drawing with components facing up. Confirm every contact reaches its own pad and the USB-C receptacle overhangs the left edge.
2. U1 takes the standard headerless XIAO ESP32C3. Check D0 at lower left and 5V at upper left. The two rows run horizontally. Leave the underside battery pads free of solder. A C3 SuperMini, OLED board or a XIAO Plus has different mechanical requirements.
3. U2 takes the blue **XL1278-SMT**. A2 assumes a 16.5 × 17 mm body in this orientation. The twelve contacts on the left span 13.97 mm between the outer centres. On the right, the **upper** contact is ANT and the one below it is RF ground. Compare the printed labels on the back of your part to the enlarged drawing. Check ground continuity with power removed. An RF matching network can give misleading DC readings at ANT.
4. Check the [433M and 169M markings](../docs/parts.md#which-radio-variant). Our module was sold for 433 MHz and has both labels. The actual component set is unverified. Automatic tuning adjusts the oscillator correction. It cannot change the matching network.

| U2 pin | Marking | Connection | ESP32C3 | RP2040 bench |
|---:|---|---|---|---|
| 1, 12, 15 | GND / RF ground | Ground plane | GND | GND |
| 2, 4, 10 | DIO1, DIO3, DIO0 | Unused | — | — |
| 3 | DIO2 | D4, raw data | GPIO6 | GPIO6 |
| 5 | VCC | 3V3 | 3.3 V | 3.3 V |
| 6 | MISO | D9 | GPIO9 | GPIO4 |
| 7 | MOSI | D10 | GPIO10 | GPIO3 |
| 8 | SLCK | D8, SPI clock | GPIO8 | GPIO2 |
| 9 | NSS | D2, chip select | GPIO4 | GPIO28 |
| 11 | REST | D3, reset | GPIO5 | GPIO29 |
| 16 | ANT | J1 centre | — | — |

The numbers for the RF pair are local to the Keelbit symbol. Unused castellations on the other two edges stay clear. On a loose module viewed from its printed back, lettering upright and long row at the bottom, ANT is the outer square hole in the upper-right corner.

## Order a prototype

Upload [Keelbit-A2-JLCPCB.zip](fab/Keelbit-A2-JLCPCB.zip) as a **bare PCB**. Leave assembly and stencil off. This is a hand-solder design. Check the preview against the fit sheet before paying.

| Option | Selection |
|---|---|
| Board | 58 × 36 mm, 2 layers, 1.6 mm FR-4, 1 oz outer copper |
| Finish | Green solder mask, white legend, lead-free HASL or ENIG |
| Vias | Tented, 0.30 mm drill, 0.65 mm lands |
| Edge | One routed outline, 2 mm corner radii |
| Holes | Four 2.70 mm non-plated mounting holes on a 52 × 30 mm rectangle |
| J1 | Five 1.40 mm plated holes. The four shield stakes form a 5.10 mm square around the centre |
| Package | Two copper, two mask, two legend, one profile and two metric Excellon files |

Review [JLCPCB's KiCad export instructions](https://jlcpcb.com/help/article/how-to-generate-gerber-and-drill-files-in-kicad-6) and [capabilities](https://jlcpcb.com/capabilities/pcb-capabilities/). The default stackup is an economical starting point. A2 has no impedance certificate.

## Assembly and first power

1. Fit R1, C1 and C2 before the modules. R1 holds NSS high during boot, helping keep the radio off the ESP32C3's GPIO9 strapping pin. C1 is the 100 nF capacitor closest to U2. Both capacitors are non-polar.
2. Tack opposite corner pads of U1 and U2. Inspect alignment again, then solder the remaining castellations. Use flux and check for bridges, especially at the 1.27 mm row. Do not bridge D0 to D1.
3. For the simplest antenna, solder a 45–46 cm vertical wire to the centre of J1. Leave the other four holes empty. Alternatively fit a **50 Ω right-angle standard SMA female** jack with its barrel pointing out over the right edge and connect a 162 MHz receive antenna. Confirm pin and mating-nut clearance against the [enclosure](../enclosure). Keep the antenna away from the USB cable.
4. With power disconnected check the supply for shorts and verify continuity from each signal to its matching module pad. Clip any long solder tails. Attach the **separate 2.4 GHz Wi-Fi antenna** to the XIAO's small coax socket and lead it through the slot. Never connect the VHF antenna to the XIAO antenna connector.
5. Supply power through the XIAO's USB-C connector only. Check for 3.3 V at U2. Follow the [firmware guide](../docs/firmware.md), check for radio ID `12` and receive mode `0D`, then try automatic tuning on A with the case open. Confirm steady sample counts and zero gaps before closing the lid.

### Right-angle connector

J1 follows the [BAT Wireless BWSMA-KWE-Z001 drawing, page 6](https://evelta.com/content/datasheets/503-BWSMA-KWE-Z001.pdf#page=6). The centre pin sits 4.20 mm from the right PCB edge. The mating axis is 6.40 mm above the board. The tip extends 7.30 mm beyond the board and 4.95 mm past the outside of the case. Verify a replacement against the template, including its **five pins, height and length**. The square pattern accepts several orientations. Point the socket in the direction of the silkscreen arrow and solder all four shield pins.

For the wired prototype, remove USB power and the wire whip before attaching a short 50 Ω pigtail. Connect the centre conductor to U2 ANT and the braid to the RF ground pad immediately beside it. Keep exposed leads short and provide strain relief. Use a dedicated, DC-free receive antenna. Keep bias-tee power and transmitter feeds away from the receiver.

## Estimated USB power

Allow **0.5 W average** for the Wi-Fi build when planning a continuous installation. The following estimates assume 5 V at USB-C, one radio in continuous FSK receive, a passive antenna and no battery charging. They exclude the wall adapter, any powered antenna accessories and the computer running AIS-catcher. No USB current measurements have been made.

| Controller and radio | Typical current used for estimate | At 5 V USB | Energy per day |
|---|---:|---:|---:|
| XIAO RP2040 + XL1278, USB only | 28.9 + 12 ≈ 41 mA | 0.20 W | 4.9 Wh |
| XIAO ESP32C3 + XL1278, Wi-Fi active | 75 + 12 ≈ 87 mA | 0.44 W | 10.4 Wh |

Seeed lists [28.9 mA for the RP2040 board](https://files.seeedstudio.com/wiki/XIAO/Seeed-Studio-XIAO-Series-SOM-Datasheet.pdf#page=15) and [75 mA with Wi-Fi active on the C3](https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/). The [SX1278 FSK table](https://uelectronics.com/wp-content/uploads/2026/01/SX1278-Datasheet.pdf#page=14) gives 12 mA typical in receive on the low bands. With the XIAO's linear regulator the current added at USB is approximately the radio current. Actual draw varies with workload, board revision, Wi-Fi power saving and retries.

Use a 5 V USB supply with headroom, for example 1 A. [Espressif lists Wi-Fi transmit peaks up to 335 mA](https://documentation.espressif.com/esp32-c3_datasheet_en.pdf#page=57) for the chip. Only Wi-Fi transmits. The VHF receiver listens continuously even between AIS messages.

To measure a build, use a USB power meter that passes data. Record energy for at least 30 minutes after tuning settles, then divide Wh by hours. Compare USB-only and connected Wi-Fi runs with the same controller, antenna and channel. Record reconnects and sample gaps. A slow meter can miss current peaks.

## VHF layout

The 10.05 mm front-side route runs directly from U2 to J1. It starts with a 1.47 mm long, 0.82 mm wide neck at the module, then uses an 8.58 mm long, 1.30 mm wide grounded coplanar trace. The ground fill clearance is 0.25 mm. Ground vias line the transition and connector. The feed has continuous bottom ground beneath the trace with no digital route crossing it. The SPI and data lines leave the opposite side of the radio.

For a nominal 1.50 mm dielectric, relative permittivity 4.4 and 35 µm copper, the straight section models near 50 Ω at 162 MHz. This first-order calculation omits the mask, pad transitions, component matching and stackup tolerances. No VNA or board measurement has been made.

<details>
<summary>Reproduce the cross-section estimate with scikit-rf 1.8</summary>

```python
import skrf as rf
line = rf.media.CPW(frequency=rf.Frequency(162, 162, 1, unit='MHz'),
                    w=.00130, s=.00025, h=.00150, t=.000035, ep_r=4.4,
                    has_metal_backside=True, diel='frequencyinvariant')
print(line.z0[0].real)
```
</details>

## Edit and verify

Open [Keelbit.kicad_pro](Keelbit.kicad_pro) with KiCad 9.0.7. The local symbol and footprint tables resolve relative to the project. Refill the zones after editing. From the repository root, run the following commands with `kicad-cli` on PATH. The order script stops on ERC, DRC or parity errors and checks the exported artwork before replacing the ZIP. Its checks are specific to A2. Review them when revising the board.

```sh
python tools/fabricate.py
python tools/fabricate.py --build
python -m pip install pypdf reportlab
python tools/fit_sheet.py
kicad-cli sch export pdf -o docs/schematic.pdf hardware/Keelbit.kicad_sch
kicad-cli pcb render -o docs/board.png --width 1800 --height 1130 --quality high --background opaque --rotate "326,0,339" --zoom 1.01 hardware/Keelbit.kicad_pcb
```

[make_models.py](make_models.py) rebuilds the approximate STEP models using CadQuery 2.6.1. The files are already included for KiCad. See the [Seeed board resources](https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/), [XIAO footprints](https://files.seeedstudio.com/wiki/XIAO-KiCad-Library/New_XIAO_Series_Footprints.zip), [archived XL1278 drawing](https://github.com/matburnham/lora-breakout/blob/main/Docs/screencapture-hr-wt-html-products-XL1278-SMT-59-html-2021-02-26-15_49_33.png) and [breakout project](https://github.com/matburnham/lora-breakout) for reference.

Original hardware files are licensed under [CERN-OHL-P-2.0](../LICENSES/CERN-OHL-P-2.0.txt).
