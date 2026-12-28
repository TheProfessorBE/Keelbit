# Reception on the Scheldt

[Project overview](../README.md) · [Aggregate data](measurements.csv) · [Firmware and recording](firmware.md)

## Ten minutes with an indoor wire

The XIAO RP2040 bench receiver used one XL1278-SMT radio and a 45 cm indoor wire. The radio listened to **channel A at 161.975 MHz**. The first automatic run had settled on a correction of +2,990 Hz. We held that correction fixed for the recording. The controller stored 46,080,000 DIO2 levels over USB with no reported gaps. A separate local AIS-catcher station continued to receive both channels.

![Map showing Keelbit reports near two clusters on the Scheldt and the wider set of AIS-catcher positions](reception.png)

| Measurement | Result |
|---|---:|
| Keelbit CRC-valid AIS messages on A | **88** |
| AIS-catcher counter change on A | **370** |
| AIS-catcher counter change on B, excluded from ratio | 387 |
| Keelbit count divided by reference A count | **23.8%** |
| Keelbit reports with a position | 83 |
| Keelbit position senders also in the reference sample | 4 of 4 |
| Reports with a nearby same-sender snapshot | 77 of 83 |

The reference A counter was read immediately before and after the 600-second capture, spanning about 600.03 seconds. This is a **ratio of counts**. We did not share an antenna or verify each packet against the other receiver's raw stream. Receiver placement, antennas, front ends and filtering differed. The run cannot establish sensitivity, a reception probability or a range limit.

The ten one-minute counts were **10, 9, 8, 8, 11, 8, 9, 8, 10 and 7**. The 88 messages consisted of 78 type 1 and five type 3 position reports, two type 5 static/voyage messages and three type 8 binary broadcasts. Each type 5 message produced two NMEA fragments. This accounts for all 90 lines. Offline replay through the repository decoder matched the live payloads in order.

### How to read the map

Orange diamonds are positions decoded by Keelbit on A. Blue circles are positions in the reference station's vessel list, **across A and B**. Polls every two seconds yielded 686 fresh, timestamp-deduplicated snapshots for 21 distinct vessel identifiers during the test. The map shows where the reporting vessels were. Repeated positions in a 25 m grid cell appear together. The inset enlarges the small area containing the orange markers.

For each Keelbit position, the comparison looked for a snapshot of the same MMSI within four seconds and 50 metres, using unrounded coordinates. Polled state can replace or miss a report, and a vessel can stay in the same position between messages. A nearby snapshot supports the position without proving that the same radio frame was received. Vessel identifiers, raw messages, exact times and station coordinates are excluded from the public data.

River geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).

## What the tuner changed

![Nominal and corrected channel A measurements showing RSSI, frequency error and raw DIO2 levels](tuning.png)

With the dial at nominal, the first highlighted burst was strong but DIO2 stayed high for 97.5% of the burst. The radio reported an average frequency error near +3 kHz. With +3 kHz applied, the second highlighted burst had a residual around +180 Hz and a much more balanced output. It passed the AIS frame check. These were **different transmissions** in adjacent one-minute windows with the same filter. RSSI is uncalibrated. A peak by itself proves only that the radio saw energy.

| Separate recording | Length | Correction | Live messages | Offline replay | AIS-catcher on same channel |
|---|---:|---:|---:|---:|---:|
| A, nominal | 60 s | 0 Hz | 0 | 0 | 34 |
| A, corrected | 60 s | +3,000 Hz | 6 | 6 | 35 |
| B, corrected | 120 s | +2,950 Hz | 15 | 15 | 58 |
| A, map above | 600 s | +2,990 Hz | 88 | 88 | 370 |

The shorter measurements used development firmware. All four recordings used the 10.4 kHz single-sided setting, and offline replay of their 64,512,000 samples with the public decoder recovered the same 109 payloads in order. A later automatic run settled at +3,038 Hz. Leave automatic tuning on for a new module. The right offset can vary with crystal and temperature.

## Repeat the test

1. Set one channel and let automatic tuning acquire. Record the reported channel, frequency and bandwidth. For a fixed-offset trial use the corresponding manual `tune` command.
2. Keep the existing receiver independent. Do not feed Keelbit into it during the comparison. Note the reference's separate A and B counters at the start and end.
3. [Record the raw levels](firmware.md#tuning-and-recording). Compare decoded messages with the difference in the matching counter. Count a multipart report once. Keep captures private unless you intend to share the information they contain.
4. Repeat on the other channel. State the time window and antenna arrangement alongside any comparison. The ESP32C3 Wi-Fi build needs its own on-air run.
