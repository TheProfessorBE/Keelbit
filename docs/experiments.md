# What the receiver tests tell us

[Original map and antenna results](results.md) · [Firmware controls](firmware.md#compare-the-sx1278-receive-modes) · [Project](../README.md)

All live experiments used one hand-wired XIAO RP2040 and one XL1278-SMT. The radio listened on one frequency at a time. Neither PCB, the ESP32-C3 Wi-Fi path nor the SX1262 has been tested over the air.

## Same bits, more valid messages

![Channel A gains six messages, B gains nine. Ten one-minute bins per channel.](decoder.png)

The original decoder checks five majority-filter widths at eight sampling phases. A short pulse can disappear when a filter favours the opposite logic level. The [updated decoder](../firmware/libraries/KeelbitCore/src/DiverseReceiver.h) also tries 13 different thresholds and weights on the same nine most recent samples. It handles all 13 in parallel. Each candidate still needs a training sequence, flags, valid bit stuffing and an intact AIS frame check. The extra paths accept only plausible types 1–4, 18 and 24 at the expected lengths. The original decoder has priority and contradictory extra candidates are discarded.

| Saved input | Time | Original live | New replay | Change |
|---|---:|---:|---:|---:|
| Wire A, map window | 600 s | 88 | 94 | +6 |
| Wire B, map window | 600 s | 45 | 54 | +9 |
| Wire A, antenna comparison | 537 s | 80 | 85 | +5 |
| External A, antenna comparison | 537 s | 82 | 87 | +5 |

The 537-second wire window is a subset of the first row. The original [map](results.md#how-to-read-the-map) and the [antenna comparison](results.md#wire-and-external-antenna) retain their live counts. [Download the per-minute replay results](decoder-minutes.csv).

The two map recordings went from **133 to 148 messages**, an 11.3% increase on this data. All 133 original payloads remained in order. The 15 additions were 12 type 1 and three type 3 position reports. All senders appeared in the RTL-SDR reference snapshots. Six of six on A and eight of nine on B had a same-sender position within four seconds and 50 metres. The remaining report passed its frame check but lacks that independent position check. We used these recordings to develop the filters. The percentage is specific to these files.

On the external antenna the five additional reports comprised three type 4 messages from the same shore station, one type 18 position and one type 24 static report. The latter two came from a vessel absent from the original decode. The shore station total went from 20 to 23.

### Playback and live checks

- The [five original recordings](measurements.csv) yielded 154 baseline and 171 enhanced messages, including two extra messages in the short B run.
- In a broader software check, we replayed **31 files with 298,520,064 samples** through the optimized decoder in both RP2040 byte order and emulated ESP32-C3 I2S slot order. All 541 payloads matched the [scalar implementation](../tools/replay.cpp) in order, including 34 extra results. Some files overlap or contain repeated samples. These are regression counts, unsuitable for estimating traffic volume.
- In two new live 20-second tests, the RP2040 decoded three messages on A, including one through an extra filter, and three on B. The scalar replay matched all six. No DMA gaps were reported. Decoder time during the last one-second interval was 59.5% and 57.7% of one core respectively, including packet output. We did not measure Wi-Fi load.

## Gain and bandwidth

![Channel A gain comparison and SPI packet results by trial](radio-trials.png)

[All 19 continuous-mode trials](radio-trials.csv) used the external AIS antenna. These short trials were sequential. The antenna had been taken off the dedicated RTL-SDR, so we had no simultaneous reference. The earlier reference's approximate one-message-per-second rate covered **both** channels. It cannot serve as the expected count in these tests.

| Fixed correction and channel | Setting | Duration per setting | Live valid reports |
|---|---|---:|---:|
| +2,900 Hz, A then B | G1, 10.4 kHz | 60 s each | 10 on A, 12 on B |
| +2,900 Hz, A | G1, 10.4 kHz | 2 × 45 s | 9 + 7 |
| +2,900 Hz, A | G2, 10.4 kHz | 2 × 45 s | 5 + 5 |
| +2,900 Hz, A | G1, 12.5 kHz | 2 × 45 s | 5 + 5 |
| +2,850 Hz, A | G1 at 5.2, 6.25, 7.8, 10.4 kHz | 20 s each | 3, 2, 3, 3 |
| +2,850 Hz, B | G1 at 5.2, 7.8, 10.4 kHz | 20 s each | 3, 3, 3 |
| +2,850 Hz, A then B | G1, 10.4 kHz, hardware bit sync | 20 s each | 3 on A, 2 on B |

The table groups the settings for readability. See the CSV for chronology and the two final enhanced-decoder runs. All 610 seconds of continuous captures reported zero gaps. Bandwidth is single-sided. G1 is the highest gain. Narrowing the filter reduced the reported noise floor but produced no consistent improvement in valid messages. G2 and the wider filter each produced fewer messages in this sample. Keep **automatic tuning, G1, 10.4 kHz and hardware bit sync off** for normal continuous reception. The offset is specific to this unit.

## Receiving AIS through the packet buffer

An SX1262 has a different interface from the SX1278's continuous DIO2 output. To test the idea behind [B1](../hardware/B1), we switched the **existing SX1278** into fixed-length FSK packet mode. Its clock recovery and sync detector supplied a block over SPI. The RP2040 continued to decode the actual AIS frame and report it over USB.

The AIS training sequence appears as repeated pairs of levels after NRZI encoding. We searched for `CC CC` with the conventional 0x55 preamble detector disabled. After the radio stripped the match, we read 28 bytes most-significant bit first. The [unpacker](../firmware/libraries/KeelbitCore/src/AisFifo.h) used the final sync level to recover the first transition, then checked both flags, stuffing, length and the AIS checksum. The transceiver's whitening, addressing and own CRC were off. No raw-data wire was sampled.

| Channel | Nominal test time | SPI blocks | Valid | Type 1 | Type 3 | Type 4 | Overruns |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 3 × 20 s | 34 | 7 | 6 | 0 | 1 | 0 |
| B | 3 × 20 s | 26 | 9 | 6 | 1 | 2 | 0 |
| Total | 120 s | 60 | 16 | 12 | 1 | 3 | 0 |

An independent Python decoder checked the saved SPI blocks against USB. All 16 payloads matched. Of the 44 discarded blocks, 22 lacked a timely opening flag, three lacked a closing flag, 11 failed length checks, four failed bit stuffing and four failed the checksum. These blocks include false triggers. **16 of 60 is a fraction of SPI triggers, not a radio reception rate.** [Six trials with exact elapsed times and rejection counts](spi-trials.csv).

A separate [timing model](../tools/fifo_model.cpp) applied a five-sample majority to the original map recordings. Choosing one sampling phase per training match recovered 68 of the original 88 on A and 33 of 45 on B. The union across eight independent fixed phases reached 85 and 42. A real chip does not provide that union. The model omits RF filtering, gain control and the SX1262 clock recovery. Two long type 5 reports cannot fit in a 28-byte read. Keep continuous reception when long messages matter.

The [SX1261/2 data sheet, sections 6.2 and 13.4](https://w2.electrodragon.com/Chip-dat/SemTech-dat/SX1262-dat/DS_SX1261_2%20V2-2.pdf#page=45) describes direct sync-word search with preamble detection disabled. The open question is how often the **E22-170M22S** acquires that pattern at 9,600 bit/s in the field. Its LoRa sensitivity specification does not answer that question.

## Reproduce the figures

Run `python -m pip install matplotlib` and `python tools/plot_trials.py` from the repository root. The plots use only the public aggregate CSVs. The packet blocks in each row are grouped by outcome. The raw recordings, vessel identifiers and precise station details stay private.
