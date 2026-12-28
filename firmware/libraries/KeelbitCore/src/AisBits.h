#pragma once
// SX127x DIO2 -> AIS packets. Portable so the actual code runs in the bench tests.
// Raw DIO2 is sampled at 8x the symbol rate.
// A fresh phase search for every packet handles arbitrary inter-burst timings.
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>

namespace ais {
constexpr unsigned SPS=8, MAX_BYTES=144, MAX_RAW=((MAX_BYTES+2)*8*6/5)+16;
using Emit = void (*)(const uint8_t*,unsigned);
using Line = void (*)(const char*);

inline uint16_t crc(const uint8_t* d,unsigned len) {
  uint16_t v=0xffff;
  for(unsigned i=0;i<len;i++){
    v ^= d[i];
    for(int j=0;j<8;j++) v=(v>>1)^((v&1)?0x8408:0);
  }
  return v;
}

inline void nmea(const uint8_t* buf,unsigned n,char channel,unsigned seq,Line put) {
  if(!n || n>MAX_BYTES) return;
  unsigned chars=(n*8+5)/6, parts=(chars+59)/60;
  char index[2]={0,0};
  if(parts>1) index[0]=char('0'+seq%10);
  for(unsigned p=0;p<parts;p++){
    char line[88];
    unsigned w=(unsigned)snprintf(line,sizeof(line),"!AIVDM,%u,%u,%s,%c,",parts,p+1,index,channel);
    unsigned end=(p+1)*60;
    if(end>chars) end=chars;
    for(unsigned i=p*60;i<end;i++){
      unsigned a=0;
      for(unsigned j=i*6;j<i*6+6;j++) {
        a=(a<<1) | ((j<n*8)?((buf[j/8]>>(7-j%8))&1):0);
      }
      line[w++]=char(a+48+(a>=40?8:0));
    }
    line[w++]=',';
    line[w++]=char('0'+((p+1==parts)?chars*6-n*8:0));
    uint8_t sum=0;
    for(unsigned j=1;j<w;j++) sum^=uint8_t(line[j]);
    snprintf(line+w,sizeof(line)-w,"*%02X",(unsigned)sum);
    put(line);
  }
}

struct Lane {
  uint32_t shift;
  unsigned n;
  uint8_t bits[(MAX_RAW+7)/8];
  bool active,prev;
};

struct Decoder {
  Lane lanes[SPS];
  uint32_t samples,edges,highs,flagCandidates,checks,good,duplicates;
  uint8_t last[MAX_BYTES];
  uint32_t lastAt;
  unsigned lastN;
  uint16_t history;
  bool prevSample;
  Emit emit;

  void reset(Emit handler) {
    memset(this,0,sizeof(*this));
    emit=handler;
  }
  void finish(const Lane& l,unsigned rawN) {
    uint8_t body[MAX_BYTES+2]={};
    unsigned ones=0,n=0;
    for(unsigned j=0;j<rawN;j++) {
      const unsigned b=(l.bits[j/8]>>(j%8))&1;
      if(ones==5) {
        if(b) return;
        ones=0;
        continue;
      }
      if(n>=8*sizeof(body)) return;
      body[n/8]|=uint8_t(b<<(n%8));
      ones=b?ones+1:0;
      n++;
    }
    if(ones==5 || n%8!=0 || n<7*8) return;
    checks++;
    unsigned bytes=n/8;
    if(crc(body,bytes)!=0xf0b8) return;
    bytes-=2;
    const unsigned type=body[0]>>2;
    if(type<1 || type>27) return;
    // The same RF frame can close on several sampling phases. Preserve
    // retransmissions, even when the station sends identical data later.
    if(lastN==bytes && uint32_t(samples-lastAt)<SPS*4 && !memcmp(last,body,bytes)) {
      duplicates++;
      return;
    }
    memcpy(last,body,bytes);
    lastN=bytes;lastAt=samples;
    good++;
    if(emit)emit(body,bytes);
  }
  void sample(bool raw, unsigned width=3) {
    Lane& l=lanes[samples%SPS];
    if(samples && prevSample!=raw)edges++;
    prevSample=raw;highs+=raw;samples++;
    history=uint16_t((history<<1)|unsigned(raw));
    // Causal majority filters leave the original samples untouched.
    unsigned m=history&((1u<<width)-1);
    unsigned count=0;
    while(m){m&=m-1;++count;}
    const bool value=count>width/2;
    const unsigned bit=l.prev==value;
    l.prev=value;
    l.shift=(l.shift<<1)|bit;
    if(l.active) {
      if(l.n>=MAX_RAW)l.active=false;
      else {
        if(l.n%8==0)l.bits[l.n/8]=0;
        l.bits[l.n/8]|=uint8_t(bit<<(l.n%8));
        l.n++;
      }
    }
    if((l.shift&255)==0x7e) {
      if(l.active && l.n>=8+7*8)finish(l,l.n-8);
      // Last 16 decoded training bits must alternate, allowing four
      // errors. Never require the SX1278's unencoded 0x55 preamble.
      uint32_t x=((l.shift>>8)^0x5555)&65535;
      unsigned diff=0;
      while(x){x&=x-1;diff++;}
      l.active=(samples>=SPS*24 && (diff<=4 || diff>=12));
      if(l.active)flagCandidates++;
      l.n=0;
    }
  }
  void word(uint32_t x) {
    for(unsigned j=0;j<32;j++,x>>=1)sample((x&1)!=0);
  }
};

// Each filter uses independent timing and framing. Only emit a payload once
// across filters when their closing flags fall in the same four-symbol window.
struct Receiver {

  Decoder dec[5];
  uint8_t last[MAX_BYTES];
  uint32_t samples=0,good=0,lastAt=0;
  unsigned lastN=0;
  Emit emit=nullptr;
  void reset(Emit handler) {
    for(auto& d:dec)d.reset(nullptr);
    lastN=samples=good=lastAt=0;
    emit=handler;
  }
  void discontinuity(){
    for(auto& d:dec)d.reset(nullptr);
    lastN=0;
  }
  void sample(bool x){
    static constexpr unsigned widths[5]={3,1,5,7,9};
    ++samples;
    for(unsigned i=0;i<5;i++){
      auto& d=dec[i];
      uint32_t n=d.good;
      d.sample(x,widths[i]);
      if(n==d.good)continue;
      if(lastN==d.lastN && samples-lastAt<4*SPS && !memcmp(last,d.last,lastN))continue;
      lastAt=samples;
      lastN=d.lastN;
      memcpy(last,d.last,lastN);
      ++good;
      if(emit)emit(last,lastN);
    }
  }
  // Oldest sample is the least significant bit of the first packed byte.
  void byte(uint8_t packed){
    for(unsigned i=0;i<8;i++,packed>>=1)sample(packed&1);
  }
  void word(uint32_t w){
    for(unsigned i=0;i<4;i++,w>>=8)byte(uint8_t(w));
  }
};
// ESP32-C3 I2S samples time in MSB-first order within each 16-bit slot.
// Preserve the DMA slot sequence. This is separate from AIS bit ordering.
inline uint16_t fromI2S(uint16_t w){
  w=uint16_t((w<<8)|(w>>8));
  w=uint16_t(((w&0x0f0f)<<4)|((w&0xf0f0)>>4));
  w=uint16_t(((w&0x3333)<<2)|((w&0xcccc)>>2));
  return uint16_t(((w&0x5555)<<1)|((w&0xaaaa)>>1));
}
} // namespace ais
