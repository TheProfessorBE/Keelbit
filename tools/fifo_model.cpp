// SPDX-License-Identifier: MIT
// Feasibility model only. Hard decisions from SX1278 recordings stand in for
// SX1262 GFSK symbols. No RF, clock recovery, AGC, or radio driver is simulated.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include "../firmware/libraries/KeelbitCore/src/AisFifo.h"

namespace {
constexpr unsigned blockBytes = ais::FIFO_BYTES;
constexpr uint16_t syncWord = ais::FIFO_SYNC;
constexpr unsigned mask = 31; // Five-sample majority, same as firmware width 5.

// The sync word is removed before the data reaches SPI. Its low bit is
// the previous demodulated level for the first NRZI transition.
struct Stream {
    uint16_t shift = 0;
    uint8_t bytes[blockBytes]{};
    unsigned filling = 0;
    uint32_t triggers = 0, accepted = 0;
    uint64_t bodyEnd = 0;
    ais::Decoder verifier{};

    bool unpack(uint64_t at) {
        unsigned end = 0;
        if (!ais::unpackFifo(bytes,blockBytes,verifier,end)) return false;
        bodyEnd = at - (blockBytes * 8 - 1 - end) * ais::SPS;
        return true;
    }

    bool symbol(bool level, uint64_t at) {
        if (!filling) {
            shift = uint16_t((shift << 1) | unsigned(level));
            if (shift == syncWord) {
                shift = 0;
                filling = 1;
                ++triggers;
            }
            return false;
        }
        const unsigned bit = filling - 1;
        uint8_t& b = bytes[bit / 8];
        if (bit % 8 == 0) b = 0;
        b = uint8_t((b << 1) | unsigned(level));
        if (++filling <= blockBytes * 8) return false;
        filling = 0;
        if (!unpack(at)) return false;
        ++accepted;
        return true;
    }
};

// Select a single sampling instant from the training sequence, before looking
// at the payload. Estimate the centre of the adjacent phases that match.
// This is an illustrative timing strategy, not an SX1262 timing model.
struct TimedStream {
    uint16_t detector[ais::SPS]{};
    unsigned candidates = 0, selected = 0;
    uint64_t first = 0;
    Stream radio;

    bool sample(bool level, uint64_t at) {
        const unsigned p = unsigned((at-1) % ais::SPS);
        if (!radio.filling) {
            uint16_t& bits = detector[p];
            bits = uint16_t((bits << 1) | unsigned(level));
            if (bits == syncWord) {
                if (!candidates) first = at;
                candidates |= 1u << unsigned(at - first);
            }
            if (!candidates || at - first < ais::SPS - 1) return false;
            unsigned width = 0, longest = 0, middle = 0;
            for (unsigned j = 0; j < ais::SPS; ++j) {
                width = (candidates & (1u << j)) ? width+1 : 0;
                if (width > longest) {
                    longest = width;
                    middle = j - width/2;
                }
            }
            selected = unsigned((first-1+middle) % ais::SPS);
            candidates = 0;
            std::memset(detector,0,sizeof detector);
            radio.filling = 1;
            ++radio.triggers;
            return false;
        }
        return p == selected && radio.symbol(level,at);
    }
};
}
int main(int argc,char** argv) {
    if (argc < 2 || argc > 3 || (argc == 3 && std::strcmp(argv[2], "--events"))) {
        std::fputs("Usage: fifo-model FILE.xlraw [--events]\n", stderr);
        return 2;
    }
    FILE* fp = std::fopen(argv[1],"rb");
    if (!fp) return 2;
    Stream phases[ais::SPS]{};
    TimedStream adaptive;
    uint64_t ticks = 0;
    unsigned history = 0;
    uint8_t record[8];
    size_t read = 0;
    while ((read = std::fread(record,1,sizeof record,fp)) == sizeof record) {
        for (unsigned i = 0; i < 32; ++i) {
            history = ((history << 1) | ((record[i/8] >> (i%8)) & 1)) & mask;
            unsigned n = 0;
            for (unsigned x = history; x; x &= x-1) ++n;
            unsigned p = unsigned(ticks % ais::SPS);
            ++ticks;
            const bool fixedOK = phases[p].symbol(n >= 3,ticks);
            const bool timedOK = adaptive.sample(n >= 3,ticks);
            if (argc != 3 || (!fixedOK && !timedOK)) continue;
            for (unsigned k = 0; k < 2; ++k) {
                if (!(k ? timedOK : fixedOK)) continue;
                auto& lane = k ? adaptive.radio : phases[p];
                std::printf("%u %llu ",k ? ais::SPS : p,static_cast<unsigned long long>(lane.bodyEnd));
                for (unsigned j = 0; j < lane.verifier.lastN; ++j)
                    std::printf("%02x",unsigned(lane.verifier.last[j]));
                std::putchar('\n');
            }
        }
    }
    bool ok = ticks > 0 && !read && !std::ferror(fp);
    std::fclose(fp);
    if (!ok) return 2;
    for (unsigned p = 0; p < ais::SPS; ++p)
        std::fprintf(stderr, "phase %u triggers %u valid %u\n", p, phases[p].triggers, phases[p].accepted);
    std::fprintf(stderr, "adaptive %u triggers %u valid %u\n", ais::SPS,
                 adaptive.radio.triggers,adaptive.radio.accepted);
    return 0;
}
