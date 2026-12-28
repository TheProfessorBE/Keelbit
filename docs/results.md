# Reception on the Scheldt

[Project overview](../README.md) · [Aggregate data](measurements.csv) · [Firmware and recording](firmware.md) · [Decoder, gain and SPI experiments](experiments.md)

These are the original live results. The [updated decoder](experiments.md#same-bits-more-valid-messages) later recovered 94 reports on A and 54 on B from the two saved ten-minute traces. The map and ratios below preserve what the board delivered at the time.

## Ten minutes per channel with an indoor wire

The XIAO RP2040 bench receiver used one XL1278-SMT radio and a 45 cm indoor wire. We let automatic tuning settle on each channel, held that correction and recorded 46,080,000 DIO2 levels over USB in each ten-minute window. Both recordings completed without sample gaps. The reference station used an **RTL-SDR USB dongle** and **AIS-catcher running on a computer** to receive both channels throughout each trial. The dongle supplied RF samples to the software decoder.

Keelbit performs the AIS frame decoding on the microcontroller. The XL1278 supplies demodulated levels, and the microcontroller produces complete NMEA sentences. Both the RP2040 and ESP32-C3 builds include that decoder. All on-air results here use the RP2040. In the [input tests](#ais-catcher-input-tests), AIS-catcher instead consumed Keelbit's NMEA output.

![Side-by-side channel A and channel B reception maps showing the same part of the Scheldt and per-minute message counts](reception.png)

| Measurement | Channel A | Channel B |
|---|---:|---:|
| Nominal frequency | 161.975 MHz | 162.025 MHz |
| Correction held during recording | +2,990 Hz | +3,020 Hz |
| CRC-valid messages on Keelbit | **88** | **45** |
| AIS-catcher on the selected channel | **370** | **322** |
| AIS-catcher on the other channel, excluded | 387 | 317 |
| Keelbit count divided by same-channel reference count | **23.8%** | **14.0%** |
| Reports with a position | 83 | 45 |
| Position senders also in the reference sample | 4 of 4 | 3 of 3 |
| Reports with a nearby same-sender snapshot | 77 of 83 | 41 of 45 |
| Keelbit NMEA lines | 90 | 45 |

The reference counts are differences between counters read just before and after each recording. The readings spanned about 600.03 seconds on A and 600.04 seconds on B. We compared separate receiving systems and used a **ratio of counts**. The two antennas, locations, front ends and filters differed. Traffic also changed between windows. These data cannot establish the fraction of transmitted packets captured, maximum range or a performance advantage for either frequency.

On A we saw 78 type 1 and five type 3 position reports, two type 5 static/voyage messages and three type 8 binary broadcasts. Each type 5 message produced two NMEA fragments. On B we saw 43 type 1 and two type 3 position reports. See the [per-minute counts](minutes.csv) for both recordings.

### How to read the map

Each filled square covers 500 × 500 m. Orange marks areas containing positions decoded by Keelbit on the selected channel. Blue marks additional areas seen in the reference vessel list across **both channels**. Where both saw activity, orange covers blue. The maps show past activity with no individual tracks, vessel identifiers, raw messages, exact times or receiver locations.

The reference was polled every two seconds. We kept fresh positions, dropping repeated snapshots of the same vessel with the same timestamp. The A window contained 686 snapshots from 21 distinct vessel identifiers. The B window contained 570 from 19. For each Keelbit position we searched the unrounded data for the same MMSI within four seconds and 50 metres. A nearby snapshot supports the position. It cannot prove the two receivers heard the same transmission because polls can miss updates or return a vessel that stayed in place.

River geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).

## Wire and external antenna

![Cumulative channel A counts over 537 seconds each. The 45 cm wire yielded 80 reports and the external AIS antenna 82, including 20 from one base station.](antennas.png)

We compared the first **537 seconds** of two channel A recordings on the wired RP2040. The wire window is part of the ten-minute A recording above. For the later trial we moved the existing AIS antenna from the reference RTL-SDR to the XL1278 via an SMA cable. The reference was therefore unavailable. The trial ended before a channel B measurement. [Download the comparison](antennas.csv).

| Live result | 45 cm indoor wire | External AIS antenna |
|---|---:|---:|
| Valid messages | 80 | 82 |
| Vessel position reports | 75 | 59 |
| Distinct vessels reporting positions | 4 | 6 |
| Base station reports | 0 | 20 |
| Static and binary messages | 5 | 3 |
| Tuning correction | +2,990 Hz | +2,908 Hz |
| Median residual near decoded bursts | +57 Hz | −85 Hz |
| Sample gaps | 0 | 0 |

All 20 [type 4 reports](https://www.navcen.uscg.gov/ais-base-station-report-message4-coordinated-universal-time-date-mesponse-message11) came from one shore station reporting UTC and its position. Three of the vessel identifiers appeared in both windows. The external antenna heard more distinct vessels and fewer vessel positions. Traffic changed between recordings, so the two-message difference cannot establish the better antenna. The firmware decoder reproduced all 162 messages byte for byte from the two sets of 41,241,600 samples.

**Tuning.** We let the tuner reacquire after connecting the external antenna. The two requested corrections round to adjacent synthesizer steps, about 61 Hz apart. The measured residuals are small compared with the tuner's 425 Hz adjustment threshold. Retuning alone looks unlikely to explain the gap.

<details>
<summary>How the frequency errors were estimated</summary>

Using the [viewer](../tools/scope.py) energy detector, we kept bursts 17–31 ms long. We dropped the first and last five telemetry records per burst and excluded late readings. We required at least 20 remaining readings, each within ±12 kHz. There were 116 such windows with the wire and 246 with the external antenna. A rise in energy alone cannot establish that an AIS frame was present. Of these windows, 78 and 81 respectively ended close to a logged report. The table gives the median of those windows' mean frequency errors. The 10 ms USB timestamps permit only approximate association. RSSI is uncalibrated. The [SX1278 data sheet](https://uelectronics.com/wp-content/uploads/2026/01/SX1278-Datasheet.pdf) describes frequency error measurement on a preamble. Our averages span modulated traffic, so use them as a tuning heuristic only.

</details>

**Gain.** Both runs used manual G1, the highest documented LNA gain, with automatic gain disabled. The [SX1278 register table](https://uelectronics.com/wp-content/uploads/2026/01/SX1278-Datasheet.pdf#page=95) gives progressively less gain for G2 through G6. The high-band boost setting does not apply at 162 MHz. A later [lower-gain test](experiments.md#gain-and-bandwidth) yielded 10 messages at G2 and 16 at G1 in separate 90-second windows.

**What would separate the causes?** Replay the same samples to isolate decoder changes. Compare receivers simultaneously on a common antenna through a suitable 50 Ω splitter, exchange splitter ports and repeat on each channel. Compare an XL1278 and a known VHF front end with the same decoder settings. Measuring sensitivity under controlled conditions is the way to quantify a matching loss. The [two labels on this module](parts.md#which-radio-variant) alone cannot do that.

## What the tuner changed

![Nominal and corrected channel A measurements showing RSSI, frequency error and raw DIO2 levels](tuning.png)

With the dial at nominal, the first highlighted burst was strong but DIO2 stayed high for 97.5% of the burst. The radio reported an average frequency error near +3 kHz. With +3 kHz applied, the second highlighted burst had a residual around +180 Hz and a much more balanced output. It passed the AIS frame check. These were **different transmissions** in adjacent one-minute windows with the same filter. RSSI is uncalibrated. A peak by itself proves only that the radio saw energy.

| Separate recording | Length | Correction | Live messages | Offline replay | AIS-catcher on same channel |
|---|---:|---:|---:|---:|---:|
| A, nominal | 60 s | 0 Hz | 0 | 0 | 34 |
| A, corrected | 60 s | +3,000 Hz | 6 | 6 | 35 |
| B, corrected | 120 s | +2,950 Hz | 15 | 15 | 58 |
| A, map above | 600 s | +2,990 Hz | 88 | 88 | 370 |
| B, map above | 600 s | +3,020 Hz | 45 | 45 | 322 |

The shorter measurements used development firmware. All five recordings used the 10.4 kHz single-sided setting, and offline replay of their 110,592,000 samples with the original five-filter decoder recovered the same 154 payloads in order. A later automatic run settled at +3,038 Hz. Leave automatic tuning on for a new module. The right offset can vary with crystal and temperature.

## AIS-catcher input tests

Two additional live runs used the wired RP2040 and [AIS-catcher v0.71](https://github.com/jvde-github/AIS-catcher/releases/tag/v0.71) on Windows. The direct serial test produced six decoded position reports in 45 seconds. In a separate 61-second run the USB bridge sent nine NMEA lines over loopback UDP and AIS-catcher parsed all nine as positions. Community feed sharing was off. The ESP32C3 radio and Wi-Fi transport remain untested.

We also repacked both ten-minute traces into the expected little-endian 16-bit I2S slot format and replayed them through the ESP32-C3 decoder path on the host. All **133 payloads** matched the original live messages in order. A local AIS-catcher v0.71 instance parsed the resulting 135 NMEA lines into 133 messages. All 128 position reports agreed with independently unpacked coordinates to within 0.5 m. This checks software byte order and message handling. The physical I2S input and Wi-Fi transport still need a C3 board.

The [offline burst viewer](firmware.md#inspect-a-recorded-burst) can reproduce the plots on your own traces. A 45-second test of the public telemetry command saved 3,456,000 samples with no gaps. The live and replay counts both came to seven messages.

## Repeat the test

1. Set one channel and let automatic tuning acquire. Record the reported channel, frequency and bandwidth. For a fixed-offset trial use the corresponding manual `tune` command.
2. Keep the existing receiver independent. Do not feed Keelbit into it during the comparison. Note the reference's separate A and B counters at the start and end.
3. [Record the raw levels](firmware.md#tuning-and-recording). Compare decoded messages with the difference in the matching counter. Count a multipart report once. Keep captures private unless you intend to share the information they contain.
4. Repeat on the other channel. State the time window and antenna arrangement alongside any comparison. The ESP32C3 Wi-Fi build needs its own on-air run.
