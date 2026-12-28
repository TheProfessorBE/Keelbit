// SPDX-License-Identifier: MIT
// Offline replay of continuous 76,800 sample/s DIO2 recordings.
// All filters feed the firmware's decoder. No FCS repair or guessed bits.
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <string>
#include "../firmware/libraries/KeelbitCore/src/AisBits.h"

namespace {
constexpr unsigned filters = 13;
constexpr unsigned mask = 0x1ff;  // 9 most recent levels
using Decisions = std::array<bool, filters>;

// The SX1278 can produce unequal high and low pulse widths. Try both
// polarities of this distortion. Each row is computed just once per run.
Decisions decide(unsigned history) {
    unsigned shortSum = 0, longSum = 0, triangle = 0;
    for (unsigned j = 0; j < 9; ++j) {
        const unsigned bit = (history >> j) & 1;
        if (j < 5) shortSum += bit;
        if (j < 7) longSum += bit;
        triangle += bit * (j < 5 ? j + 1 : 9 - j);
    }
    return {shortSum >= 1, shortSum >= 2, shortSum >= 4, shortSum >= 5,
            longSum >= 3, longSum >= 5,
            triangle >= 9, triangle >= 10, triangle >= 11, triangle >= 13,
            triangle >= 15, triangle >= 16, triangle >= 17};
}

bool timed = false;
char channel;
uint64_t sampleNumber = 0, baseline = 0, extra = 0;
unsigned sequence = 0;

struct Frame {
    uint64_t end = 0;
    unsigned size = 0;
    uint8_t bytes[ais::MAX_BYTES]{};
    bool conflict = false;
} pending;

void line(const char* sentence) {
    if (timed) std::printf("%llu\t%s\t", static_cast<unsigned long long>(pending.end),
                           pending.size ? "extra" : "baseline");
    std::puts(sentence);
}

void flushExtra() {
    if (pending.size && !pending.conflict) {
        ++extra;
        ais::nmea(pending.bytes, pending.size, channel, sequence++, line);
    }
    pending.size = 0;
}

void original(const uint8_t* bytes, unsigned size) {
    // All filters close within a few samples of one another. Prefer every
    // firmware result, even if an experimental filter disagrees.
    pending.size = 0;
    pending.end = sampleNumber;
    ++baseline;
    ais::nmea(bytes, size, channel, sequence++, line);
}

void candidate(const uint8_t* bytes, unsigned size) {
    // Extra trials increase the risk of a chance FCS match. Restrict additions
    // to fixed-size position, base station and Class B static reports.
    const unsigned type = bytes[0] >> 2;
    if (type == 24) {
        const unsigned part = bytes[4] & 3;
        if (!((part == 0 && size == 20) || (part == 1 && size == 21))) return;
    } else if (size != 21 || !(type == 1 || type == 2 || type == 3 ||
                              type == 4 || type == 18)) return;
    const uint32_t mmsi = (uint32_t(bytes[1]) << 22) | (uint32_t(bytes[2]) << 14)
                        | (uint32_t(bytes[3]) << 6) | (bytes[4] >> 2);
    if (!mmsi || mmsi > 999999999) return;
    if (pending.size) {
        if (size != pending.size || std::memcmp(bytes, pending.bytes, size))
            pending.conflict = true;
        return;
    }
    if (sampleNumber - pending.end < 4 * ais::SPS) return;
    pending.end = sampleNumber;
    pending.size = size;
    pending.conflict = false;
    std::memcpy(pending.bytes, bytes, size);
}

class Replay {
    ais::Receiver firmware;
    std::array<ais::Decoder, filters> lanes;
    std::array<Decisions, mask + 1> lookup;
    unsigned history = 0;
    bool enhanced;

public:
    explicit Replay(bool enable) : enhanced(enable) {
        firmware.reset(original);
        if (!enhanced) return;
        for (auto& lane : lanes) lane.reset(candidate);
        for (unsigned i = 0; i <= mask; ++i) lookup[i] = decide(i);
    }

    void sample(bool value) {
        ++sampleNumber;
        if (pending.size && sampleNumber - pending.end >= 4 * ais::SPS) flushExtra();
        firmware.sample(value);
        if (!enhanced) return;
        history = ((history << 1) | unsigned(value)) & mask;
        const auto& row = lookup[history];
        for (unsigned i = 0; i < filters; ++i) lanes[i].sample(row[i], 1);
    }
};

int usage() {
    std::fputs("Usage: replay FILE.xlraw|FILE.raw A|B [--enhanced] [--timed]\n"
               "Use a continuous recording without gaps. Output contains vessel data.\n", stderr);
    return 2;
}
} // namespace

int main(int argc, char** argv) {
    if (argc < 3 || (std::strcmp(argv[2], "A") && std::strcmp(argv[2], "B")))
        return usage();
    channel = argv[2][0];
    bool enhanced = false;
    for (int i = 3; i < argc; ++i) {
        if (!std::strcmp(argv[i], "--enhanced")) enhanced = true;
        else if (!std::strcmp(argv[i], "--timed")) timed = true;
        else return usage();
    }
    const std::string path(argv[1]);
    const auto dot = path.rfind('.');
    if (dot == std::string::npos) return usage();
    const auto ext = path.substr(dot);
    if (ext != ".xlraw" && ext != ".raw") return usage();
    const unsigned stride = ext == ".xlraw" ? 8 : 1;
    const unsigned payload = stride == 8 ? 4 : 1;
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    const std::streamoff total = input.tellg();
    if (!input || total <= 0 || total % stride || !input.seekg(0)) {
        std::fputs("Cannot open recording, empty file or partial record.\n", stderr);
        return 2;
    }
    Replay replay(enhanced);
    char block[32768];
    std::streamoff remaining = total;
    while (remaining > 0) {
        const auto count = remaining > std::streamoff(sizeof block)
                         ? sizeof block : static_cast<size_t>(remaining);
        if (!input.read(block, static_cast<std::streamsize>(count))) {
            std::fputs("Short read during replay.\n", stderr);
            return 1;
        }
        remaining -= static_cast<std::streamoff>(count);
        for (size_t i = 0; i < count; i += stride) {
            for (unsigned j = 0; j < payload; ++j) {
                unsigned byte = static_cast<unsigned char>(block[i + j]);
                for (unsigned k = 0; k < 8; ++k, byte >>= 1) replay.sample(byte & 1);
            }
        }
    }
    flushExtra();
    std::fprintf(stderr, "%llu samples, %llu baseline, %llu extra, %llu total messages\n",
                 static_cast<unsigned long long>(sampleNumber),
                 static_cast<unsigned long long>(baseline),
                 static_cast<unsigned long long>(extra),
                 static_cast<unsigned long long>(baseline + extra));
    return std::fflush(stdout) || std::ferror(stdout) ? 1 : 0;
}
