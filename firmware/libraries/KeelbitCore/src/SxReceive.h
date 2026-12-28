#pragma once
#include <stdint.h>
#include "AisFifo.h"

// RegOpMode is restricted to FSK receive, standby or sleep. No packet
// sequencer, frequency input from the wire, PA enable or TX mode is used.
namespace xl {
constexpr uint8_t SLEEP=0x08, STANDBY=0x09, RECEIVE=0x0d;
struct Settings {
  char channel='A';
  int offset=0; // calibrate each unit from on-air bursts
  unsigned bandwidth=10, gain=1;
  bool valid()const {
    return (channel=='A'||channel=='B') && offset>=-8000 && offset<=8000 &&
        (bandwidth==5 || bandwidth==6 || bandwidth==8 ||
         bandwidth==10 || bandwidth==12 || bandwidth==16 || bandwidth==21) &&
        gain>=1 && gain<=6;
  }
  uint32_t hz()const {return (channel=='A'?161975000:162025000)+offset;}
  uint32_t frf()const {return uint32_t((uint64_t(hz())*524288+16000000)/32000000);}
  uint8_t bw()const {
    // SX127x data sheet table 40, 32 MHz reference, one-sided FSK bandwidth.
    // 5, 6 and 8 select 5.208, 6.250 and 7.813 kHz after acquisition.
    switch(bandwidth){
      case 5: return 0x16;
      case 6: return 0x0e;
      case 8: return 0x06;
      case 10: return 0x15;
      case 12: return 0x0d;
      case 16: return 0x05;
      default: return 0x14; // 20.833 kHz, checked in valid()
    }
  }
};

template<class Bus> struct Radio {
  Bus& bus;
  uint8_t id=0,irq=0,op=0,failAddr=0;
  const char* error="IDLE";
  bool ready=false,identified=false;
  explicit Radio(Bus& b):bus(b){}
  uint8_t read(uint8_t r){return bus.read(r);}
  bool mode(uint8_t v){
    if(!identified || (v!=SLEEP && v!=STANDBY && v!=RECEIVE))return false;
    bus.write(1,v);
    bus.delayMs(2);
    op=read(1);
    return op==v;
  }
  bool fail(const char* reason,uint8_t reg=0) {
    ready=false;failAddr=reg;error=reason;
    if(identified)mode(STANDBY);
    return false;
  }
  void stop(){
    ready=false;
    if(identified && !mode(STANDBY)){error="STANDBY";return;}
    error="IDLE";
  }
  bool start(const Settings& s, bool bitSync=false, bool fixedPacket=false) {
    if(!s.valid())return fail("SETTINGS");
    ready=identified=false;
    failAddr=irq=op=0;
    bus.reset();
    id=read(0x42);
    if(id!=0x12 || read(0x42)!=id || read(0x42)!=id)return fail("ID",0x42);
    identified=true;
    if(!mode(SLEEP) || !mode(STANDBY))return fail("MODE",1);
    // Verify both directions of SPI using an unused FSK sync byte.
    const uint8_t saved=read(0x28);
    bus.write(0x28,uint8_t(~saved));
    const bool ok=read(0x28)==uint8_t(~saved);
    bus.write(0x28,saved);
    if(!ok || read(0x28)!=saved)return fail("SPI",0x28);
    const uint32_t frf=s.frf();
    const uint8_t regs[][2]={
      // 32 MHz / (3333 + 5/16) = 9600.06 bits/s. Fdev about 2.4 kHz.
      {0x02,0x0d},{0x03,0x05},{0x5d,5},{0x04,0},{0x05,39},
      {0x06,uint8_t(frf>>16)},{0x07,uint8_t(frf>>8)},{0x08,uint8_t(frf)},
      {0x09,0}, // put PA configuration at minimum for image calibration
      {0x0d,0}, // manual LNA, no AFC or trigger
      {0x0e,2},{0x12,s.bw()},{0x13,s.bw()},
      {0x31,uint8_t(fixedPacket?0x40:0)}, // fixed length or continuous FSK
      {0x32,ais::FIFO_BYTES}, // ignored in continuous mode
      {0x14,uint8_t((bitSync||fixedPacket)?0x28:0x08)}, // DIO2, optional hardware clock recovery
      {0x1f,0x0a}, // no 0x55 preamble detector
      {0x27,uint8_t(fixedPacket?0x51:0)}, // restart at same frequency, 2-byte sync
      {0x28,uint8_t(ais::FIFO_SYNC>>8)},{0x29,uint8_t(ais::FIFO_SYNC&0xff)},
      {0x30,0}, // no packet coding, no automatic CRC
      {0x40,0},{0x41,0} // DIO2 DATA
    };
    for(auto& row:regs) {
      bus.write(row[0],row[1]);
      if(read(row[0])!=row[1])return fail("READBACK",row[0]);
    }
    // POR calibrates at 434 MHz. Repeat at our actual frequency in standby.
    bus.write(0x3b,uint8_t((read(0x3b)&0x1f)|0x40));
    bus.delayMs(1);
    unsigned timeout=80;
    while((read(0x3b)&0x20)&&timeout){bus.delayMs(1);--timeout;}
    if(!timeout)return fail("IMAGECAL",0x3b);
    bus.write(0x0c,uint8_t(s.gain<<5));
    if(!mode(RECEIVE))return fail("RX",1);
    for(unsigned n=0;n<80;n++){
      irq=read(0x3e);
      // Mode ready, RX ready and PLL locked, TX flag clear.
      if((irq&0xf0)==0xd0) {
        ready=true;error="OK";return true;
      }
      bus.delayMs(1);
    }
    return fail("LOCK",0x3e);
  }
};
} // namespace xl
