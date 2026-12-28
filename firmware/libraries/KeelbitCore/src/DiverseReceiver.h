// SPDX-License-Identifier: MIT
#pragma once
#include "AisBits.h"

namespace ais {
// Keep the firmware's five original paths. For pulses narrowed by the FSK
// slicer, try 13 additional decisions for each 9-sample history. Each bit in
// a 16-bit word represents a filter, so flag detection has constant cost.
struct DiverseReceiver : Receiver {
  static constexpr unsigned FILTERS=13, RING=SPS*256;
  static_assert(SPS==8 && (RING&(RING-1))==0,"8 phases, power of two ring");
  uint16_t lookup[512], nrzi[RING], previous[SPS];
  uint32_t opened[SPS][FILTERS];
  uint16_t active[SPS];
  uint32_t extra=0;
  unsigned history=0, warmup=0;
  Decoder verifier;
  uint8_t pending[21];
  unsigned pendingN=0;
  bool conflict=false;
  uint32_t pendingAt=0;

  static uint16_t decisions(unsigned h){
    unsigned a=0,b=0,t=0;
    for(unsigned j=0;j<9;++j){
      unsigned x=(h>>j)&1;
      if(j<5)a+=x;
      if(j<7)b+=x;
      t+=x*(j<5?j+1:9-j);
    }
    const bool votes[FILTERS]={a>=1,a>=2,a>=4,a>=5,b>=3,b>=5,
      t>=9,t>=10,t>=11,t>=13,t>=15,t>=16,t>=17};
    unsigned word=0;
    for(unsigned i=0;i<FILTERS;++i)word|=unsigned(votes[i])<<i;
    return uint16_t(word);
  }

  void clearExtra(){
    memset(active,0,sizeof active);
    memset(previous,0,sizeof previous);
    memset(nrzi,0,sizeof nrzi);
    history=warmup=pendingN=0;
    verifier.reset(nullptr);
  }
  void reset(Emit handler){
    Receiver::reset(handler);
    for(unsigned i=0;i<512;++i)lookup[i]=decisions(i);
    extra=0;
    clearExtra();
  }
  void discontinuity(){
    Receiver::discontinuity();
    clearExtra();
  }
  void flush(){
    // Hold candidates for 4 symbols so the original decoder has priority.
    if(pendingN && !conflict){
      lastAt=pendingAt;
      lastN=pendingN;
      memcpy(last,pending,pendingN);
      ++good;++extra;
      if(emit)emit(last,lastN);
    }
    pendingN=0;
  }
  static bool supported(const uint8_t* d,unsigned n){
    if(n!=21 && n!=20)return false;
    const unsigned type=d[0]>>2;
    const uint32_t id=(uint32_t(d[1])<<22)|(uint32_t(d[2])<<14)|
                      (uint32_t(d[3])<<6)|(d[4]>>2);
    if(!id || id>999999999u)return false;
    if(type==24)return ((d[4]&3)==0 && n==20)||((d[4]&3)==1 && n==21);
    return n==21 && (type==1 || type==2 || type==3 || type==4 || type==18);
  }
  void checkFrame(uint32_t begin,unsigned bit){
    // A valid 20/21-byte report with its FCS, stuffing and closing flag
    // spans 184..228 symbols. Reconstruct only at a possible closing flag.
    uint32_t elapsed=samples-begin;
    if(elapsed<184*SPS || elapsed>228*SPS)return;
    const unsigned count=elapsed/SPS-8;
    Lane frame{};
    for(unsigned j=0;j<count;++j){
      if(nrzi[(begin+SPS*(j+1))&(RING-1)]&bit)
        frame.bits[j/8]|=uint8_t(1u<<(j%8));
    }
    verifier.samples=samples;
    const uint32_t n=verifier.good;
    verifier.finish(frame,count);
    if(n==verifier.good || !supported(verifier.last,verifier.lastN))return;
    if(pendingN){
      if(pendingN!=verifier.lastN || memcmp(pending,verifier.last,pendingN))conflict=true;
      return;
    }
    pendingN=verifier.lastN;
    pendingAt=samples;
    memcpy(pending,verifier.last,pendingN);
    conflict=false;
  }
  void flags(uint16_t matches){
    const unsigned p=samples%SPS;
    for(unsigned i=0;matches;++i,matches>>=1){
      if(!(matches&1))continue;
      const unsigned bit=1u<<i;
      if((active[p]&bit) && (!lastN || samples-lastAt>=4*SPS))
        checkFrame(opened[p][i],bit);
      // Same training test as Decoder. A flag can both close and open.
      unsigned errors=0;
      for(unsigned j=0;j<16;++j){
        const unsigned b=(nrzi[(samples-(8+j)*SPS)&(RING-1)]&bit)!=0;
        errors+=b^((0x5555u>>j)&1);
      }
      active[p]&=uint16_t(~bit);
      if(errors<=4 || errors>=12){
        active[p]|=uint16_t(bit);
        opened[p][i]=samples;
      }
    }
  }
  void sample(bool value){
    if(pendingN && samples+1-pendingAt>=4*SPS)flush();
    uint32_t before=good;
    Receiver::sample(value);
    if(before!=good)pendingN=0;
    const unsigned p=samples%SPS;
    history=((history<<1)|unsigned(value))&511;
    uint16_t v=lookup[history];
    uint16_t decoded=uint16_t(~(v^previous[p]))&((1u<<FILTERS)-1);
    previous[p]=v;
    nrzi[samples&(RING-1)]=decoded;
    if(warmup<24*SPS && ++warmup<24*SPS)return;
    // NRZI-decoded HDLC 01111110, tested in parallel across all decisions.
    unsigned m=(~decoded)&nrzi[(samples-SPS)&(RING-1)];
    for(unsigned j=2;m && j<7;++j)m&=nrzi[(samples-j*SPS)&(RING-1)];
    if(m){
      m&=~nrzi[(samples-7*SPS)&(RING-1)];
      if(m)flags(uint16_t(m));
    }
  }
  void byte(uint8_t raw){
    for(unsigned i=0;i<8;i++,raw>>=1)sample(raw&1);
  }
  void word(uint32_t w){
    for(unsigned i=0;i<4;i++,w>>=8)byte(uint8_t(w));
  }
};
} // namespace ais
