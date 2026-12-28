// SPDX-License-Identifier: MIT
// Same receiver as the boards. No Arduino SDK required.
#include <cassert>
#include <initializer_list>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include "../firmware/libraries/KeelbitCore/src/KeelbitCore.h"

struct Mock {
  uint8_t reg[128]={};
  unsigned writes=0,rxCount=0;
  bool idOk=true,stuck=false,lock=true,cal=true;
  void reset(){memset(reg,0,sizeof(reg));reg[0x42]=idOk?0x12:0xff;reg[0x01]=9;reg[0x28]=0xaa;}
  uint8_t read(uint8_t r){return reg[r];}
  void write(uint8_t r,uint8_t v){
    assert(r<128);
    ++writes;
    if(r==1){
      assert(v==0x08||v==0x09||v==0x0d);
      if(v==0x0d){++rxCount;reg[0x3e]=lock?0xd8:0x80;}
    }
    if(stuck && r==0x28)return;
    if(r==0x3b)v=cal?0:0x20;
    reg[r]=v;
  }
  void delayMs(unsigned){}
};
static void testRadio(){
  Mock m;xl::Radio<Mock> rf(m);xl::Settings a;
  assert(!rf.mode(3));assert(!rf.mode(11));assert(!rf.mode(0x82));
  m.idOk=false;assert(!rf.start(a));assert(m.writes==0);
  m.idOk=true;m.stuck=true;assert(!rf.start(a));assert(!strcmp(rf.error,"SPI"));
  m.stuck=false;m.lock=false;assert(!rf.start(a));assert(!strcmp(rf.error,"LOCK") && m.reg[1]==9);
  m.lock=true;m.cal=false;assert(!rf.start(a));assert(!strcmp(rf.error,"IMAGECAL"));
  m.cal=true;
  for(char ch='A';ch<='B';ch++){
    for(unsigned b: {5u,6u,8u,10u,12u,16u,21u}){
      a.channel=ch;a.bandwidth=b;
      assert(rf.start(a));assert(m.reg[1]==0x0d && !m.reg[0x31] && !m.reg[0x0d]);
      assert(m.reg[0x14]==0x08 && m.reg[0x0c]==0x20);
      unsigned mant=16+4*((m.reg[0x12]>>3)&3);
      unsigned bw=32000000u/(mant<<(2+(m.reg[0x12]&7)));
      assert(m.reg[0x12]==m.reg[0x13] && mant<=24 && 9600<2*bw);
      assert(std::abs(int(1000*b)-int(bw))<=500);
      uint32_t f=((unsigned)m.reg[6]<<16)|((unsigned)m.reg[7]<<8)|m.reg[8];
      double d=f*32000000.0/524288.0-(ch=='A'?161975000:162025000);
      assert(d>-31 && d<31);
      assert(!rf.mode(0x0b) && !rf.mode(3));
      rf.stop();assert(m.reg[1]==9);
    }
  }
  assert(rf.start(a,false,true));
  assert(m.reg[0x31]==0x40 && m.reg[0x30]==0 && m.reg[0x32]==28);
  assert(m.reg[0x14]==0x28 && m.reg[0x1f]==0x0a && m.reg[0x27]==0x51);
  assert(m.reg[0x28]==0xcc && m.reg[0x29]==0xcc && m.reg[1]==0x0d);
  assert(rf.start(a) && !m.reg[0x31] && !m.reg[0x27]);
  a.channel='X';assert(!rf.start(a));a.channel='A';
  a.bandwidth=4;assert(!rf.start(a));
  a.bandwidth=8;a.gain=2;
  assert(rf.start(a,true) && m.reg[0x14]==0x28 && m.reg[0x0c]==0x40);
  assert(rf.start(a) && m.reg[0x14]==0x08);
  a.gain=1;
  a.offset=8001;assert(!rf.start(a));a.offset=-8000;assert(rf.start(a));
  a.gain=0;assert(!rf.start(a));
  assert(ais::crc((const uint8_t*)"123456789",9)==0x6f91);
  assert((kb::updateCrc(0xffffffff,(const uint8_t*)"123456789",9)^0xffffffff)==0xcbf43926);
  assert(ais::fromI2S(0x8123)==0xc481);
  for(unsigned i=0;i<65536;i++)assert(ais::fromI2S(ais::fromI2S(uint16_t(i)))==i);
  kb::Network n{};
  assert(kb::parseNetwork("616263 6162636465666768 192.0.2.2 10110",n));
  assert(!strcmp(n.ssid,"abc") && n.port==10110 && n.ip[3]==2);
  assert(!kb::parseNetwork("616263 6162636465666768 999.0.2.2 10110",n));
  assert(!kb::parseNetwork("610062 6162636465666768 192.0.2.2 10110",n));
  assert(!kb::parseNetwork("616263 6162636465666768 192.0.2.2 65536",n));
  assert(!kb::parseNetwork("616263 1234 192.0.2.2 10110",n));
  assert(kb::tune("A -1500 10",a) && a.offset==-1500);
  assert(!kb::tune("B 8100 10",a));assert(!kb::tune("X -200 10",a));
  assert(!kb::tune("B 810 42",a));assert(!kb::tune("B -20 10 extra",a));
}
static void testTuner(){
  for(int fc: {-3200,0,2900,7750}){
    kb::Tuner tuner;
    uint32_t t=0xffffc000u;int candidate=0;
    for(int repeat=0;repeat<3;repeat++){
      for(int j=0;j<25;j++,t+=1000){
        int hz=fc+((j%2)?900:-900);
        assert(!tuner.update(t,174,int16_t(hz/61),0,candidate));
      }
      for(int j=0;j<12;j++,t+=1000)tuner.update(t,216,0,0,candidate);
      if(repeat<2)assert(candidate==0);
    }
    assert(tuner.accepted==3 && abs(candidate-fc)<120);
    assert(tuner.adjustments==(fc==0?0u:1u));
  }
  kb::Tuner t;int next=0;
  for(unsigned i=1;i<2000;i++){
    unsigned ph=i%80;
    // Long carrier, isolated spike or idle. No usable frequency estimate.
    assert(!t.update(i*1000,(ph<50||ph==65)?170:215,50,0,next));
  }
  assert(!t.accepted);
  t.reset();t.valid(500);
  for(unsigned i=1;i<1000;i++)
    assert(!t.update(i*1000,i%80<25?170:215,int16_t(i%2?34:66),0,next));
  assert(t.accepted>=3 && !t.adjustments);
}
static void testDiscontinuity(){
  ais::DiverseReceiver d;
  d.reset(nullptr);
  d.samples=0xfffffff0u;
  d.pendingN=21;d.pendingAt=d.samples;d.conflict=false;
  memset(d.pending,1,sizeof d.pending);
  d.word(0);
  assert(d.good==1 && d.extra==1 && d.samples==16);
  d.active[0]=1;d.pendingN=20;d.dec[0].lanes[0].active=true;
  d.discontinuity();d.flush();
  assert(d.samples==16 && d.good==1 && d.extra==1 && !d.lastN);
  assert(!d.active[0] && !d.dec[0].lanes[0].active && !d.warmup);
  unsigned end=0;
  uint8_t bytes[ais::FIFO_BYTES]={};
  assert(!ais::unpackFifo(bytes,27,d.verifier,end));
  assert(!ais::unpackFifo(bytes,28,d.verifier,end));
  assert(!ais::unpackFifo(bytes,29,d.verifier,end));
}
static unsigned seq=0;
static char ch='A';
static void printLine(const char* line){puts(line);}
static void hit(const uint8_t* d,unsigned n){ais::nmea(d,n,ch,seq++,printLine);}
int main(int argc,char** argv){
  testRadio();testTuner();testDiscontinuity();
  if(argc<2){puts("PASS radio, tuner, I2S, protocol and CRC");return 0;}
  FILE* f=fopen(argv[1],"rb");assert(f);
  if(argc>=3){ch=argv[2][0];assert(ch=='A'||ch=='B');}
  ais::DiverseReceiver d;d.reset(hit);
  if(argc==4 && !strcmp(argv[3],"trace")){
    uint8_t rec[8];
    while(fread(rec,1,sizeof rec,f)==sizeof rec){
      for(int i=0;i<4;i++)d.byte(rec[i]);
    }
  }else if(argc==4 && !strcmp(argv[3],"i2s")){
    uint8_t rec[2];
    while(fread(rec,1,2,f)==2){
      uint16_t w=ais::fromI2S(uint16_t(rec[0]|(rec[1]<<8)));
      d.byte(uint8_t(w));d.byte(uint8_t(w>>8));
    }
  }else{
    int b;
    while((b=fgetc(f))!=EOF)d.byte(uint8_t(b));
  }
  d.flush();fclose(f);
  fprintf(stderr,"%u raw samples, %u unique frames\n",d.samples,d.good);
  return 0;
}
