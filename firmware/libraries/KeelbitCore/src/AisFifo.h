// SPDX-License-Identifier: MIT
#pragma once
#include "AisBits.h"

namespace ais {
// Experimental fixed-length packet capture. The radio strips 16 known
// training levels. Its following 28 bytes can fit a typical single slot.
constexpr uint16_t FIFO_SYNC=0xcccc;
constexpr unsigned FIFO_BYTES=28;

inline bool unpackFifo(const uint8_t* bytes, unsigned count, Decoder& verifier,
                       unsigned& endBit) {
  if(count!=FIFO_BYTES)return false;
  Lane frame{};
  unsigned recent=0,start=0;
  bool prev=FIFO_SYNC&1;
  for(unsigned j=0;j<count*8;++j){
    const bool level=(bytes[j/8]>>(7-j%8))&1;
    const unsigned bit=level==prev;
    prev=level;
    recent=((recent<<1)|bit)&255;
    if(start){
      const unsigned pos=j-start;
      frame.bits[pos/8]|=uint8_t(bit<<(pos%8));
    }
    if(j<7 || recent!=0x7e)continue;
    if(!start){
      // Usually 0..8 training levels remain. Allow an early sync on noise.
      if(j>=24)return false;
      start=j+1;
    }else{
      if(j<start+7+7*8)return false;
      const uint32_t before=verifier.good;
      verifier.samples+=count*8*SPS;
      verifier.finish(frame,j-start-7);
      endBit=j;
      return verifier.good!=before;
    }
  }
  return false;
}
} // namespace ais
