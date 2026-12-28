// SPDX-License-Identifier: MIT
// XL1278-SMT on Seeed XIAO RP2040. Receive only. Arduino-Pico 3.8.0.
// The C++ headers are also tested natively with synthetic bit streams and mock SPI.
#include <Arduino.h>
#include <SPI.h>
#include <hardware/pio.h>
#include <hardware/dma.h>
#include <hardware/clocks.h>
#include <hardware/sync.h>
#include <KeelbitCore.h>
static_assert(D0==26 && D1==27 && D2==28 && D3==29 && D4==6 &&
              D8==2 && D9==4 && D10==3 && SCK==D8 && MISO==D9 && MOSI==D10,
              "Select Seeed XIAO RP2040, standard version");
constexpr uint CS_PIN=D2, RESET_PIN=D3, RX_PIN=D4;
struct SpiRadio {
  void begin(){
    gpio_init(CS_PIN);
    gpio_put(CS_PIN,1);gpio_set_dir(CS_PIN,GPIO_OUT);
    gpio_init(RESET_PIN);gpio_disable_pulls(RESET_PIN);
    SPI.begin(false);
  }
  void reset(){
    // Optional wire. Use open drain only. No high level is driven.
    gpio_put(RESET_PIN,0);gpio_set_dir(RESET_PIN,GPIO_OUT);
    delayMicroseconds(180);
    gpio_set_dir(RESET_PIN,GPIO_IN);
    delay(15);
  }
  void delayMs(unsigned n){delay(n);}
  uint8_t xfer(uint8_t addr,uint8_t v){
    SPI.beginTransaction(SPISettings(1000000,MSBFIRST,SPI_MODE0));
    gpio_put(CS_PIN,0);
    SPI.transfer(addr);
    uint8_t result=SPI.transfer(v);
    gpio_put(CS_PIN,1);
    SPI.endTransaction();
    return result;
  }
  int16_t fei(){
    SPI.beginTransaction(SPISettings(1000000,MSBFIRST,SPI_MODE0));
    gpio_put(CS_PIN,0);SPI.transfer(0x1d);
    uint16_t hi=SPI.transfer(0);
    uint16_t lo=SPI.transfer(0);
    gpio_put(CS_PIN,1);SPI.endTransaction();
    return int16_t((hi<<8)|lo);
  }
  uint8_t read(uint8_t addr){return xfer(addr&0x7f,0);}
  void write(uint8_t addr,uint8_t value){
    if(addr==1 && value!=0x08 && value!=0x09 && value!=0x0d)return;
    xfer(addr|0x80,value);
  }
};
static SpiRadio spiDev;
static xl::Radio<SpiRadio> radio(spiDev);
static xl::Settings setting;
static ais::DiverseReceiver decoder;
static uint32_t prevExtra=0;
// Average decoder time over the most recent 2,400 DMA words, in permille
// of one core. Excludes radio telemetry and includes packet delivery.
static uint32_t cpuUs=0, cpuWords=0, decoderPermille=0;
static kb::Tuner tuner;
static bool automatic=true;
static bool bitSync=false; // RP2040 bench comparison only
static unsigned prevValid=0;
static PIO const engine=pio0;
static uint sm,codePos,dmaCh;
static const uint16_t insn[]={uint16_t(pio_encode_in(pio_pins,1))};
static const pio_program programRx={insn,1,-1};
constexpr uint SAMPLE_HZ=9600*ais::SPS;
constexpr unsigned RING_BITS=14,WORDS=(1u<<RING_BITS)/4;
alignas(1u<<RING_BITS) static uint32_t samples[WORDS];
static uint32_t used=0,overruns=0,rssiAt=0,startedAt=0;
static uint32_t rssiSum=0,rssiN=0,rssiPeak=255;
static bool running=false;
static bool fifoMode=false,fifoActive=false,logFifo=false;
static uint32_t fifoAt=0,fifoBlocks=0;
// T1 enables 10 ms reports for offline analysis on USB. DIO2 words are
// chronological and lossless. RSSI and FEI refer to the end of each word.
// A late flag advises the host if DMA had already queued subsequent words.
static bool tracing=false;
constexpr unsigned BATCH=24;
static char traceBuf[BATCH*16+1];
static unsigned inBatch=0;
static void traceWord(uint32_t w, uint32_t index, uint32_t late){
  uint8_t level=radio.read(0x11);
  uint16_t fe=uint16_t(spiDev.fei());
  const uint8_t raw[8]={uint8_t(w),uint8_t(w>>8),uint8_t(w>>16),uint8_t(w>>24),
                        level,uint8_t(fe),uint8_t(fe>>8),uint8_t(late>255?255:late)};
  const char* hex="0123456789ABCDEF";
  char* p=traceBuf+inBatch*16;
  for(uint8_t x:raw) {*p++=hex[x>>4];*p++=hex[x&15];}
  if(++inBatch==BATCH){
    *p=0;
    Serial.printf("T,%lu,%s\n",(unsigned long)(index+1-BATCH),traceBuf);
    inBatch=0;
  }
}
static unsigned sequence=0;
static void emitLine(const char* line){if(Serial)Serial.println(line);}
static void packet(const uint8_t* d,unsigned n){
  tuner.valid(micros());
  ais::nmea(d,n,setting.channel,sequence++,emitLine);
}
static void initInput(){
  gpio_init(RX_PIN);gpio_set_dir(RX_PIN,GPIO_IN);
  gpio_pull_down(RX_PIN); // a missing DIO2 wire stays quiet
  sm=pio_claim_unused_sm(engine,true);
  dmaCh=dma_claim_unused_channel(true);
  codePos=pio_add_program(engine,&programRx);
  auto c=pio_get_default_sm_config();
  sm_config_set_in_pins(&c,RX_PIN);
  sm_config_set_in_shift(&c,true,true,32);
  sm_config_set_fifo_join(&c,PIO_FIFO_JOIN_RX);
  sm_config_set_wrap(&c,codePos,codePos);
  sm_config_set_clkdiv(&c,float(clock_get_hz(clk_sys))/SAMPLE_HZ);
  pio_sm_init(engine,sm,codePos,&c);
}
static void stopInput(){
  tracing=false;inBatch=0;
  pio_sm_set_enabled(engine,sm,false);
  if(running && !fifoActive)dma_channel_abort(dmaCh);
  logFifo=false;fifoActive=false;
  running=false;
  pio_sm_clear_fifos(engine,sm);
  pio_sm_restart(engine,sm);
}
static void startInput(){
  decoder.reset(packet);
  cpuUs=cpuWords=decoderPermille=0;
  used=rssiN=rssiSum=0;rssiPeak=255;
  fifoActive=fifoMode;fifoBlocks=0;
  if(fifoActive){
    startedAt=millis();fifoAt=rssiAt=micros();running=true;return;
  }
  auto cfg=dma_channel_get_default_config(dmaCh);
  channel_config_set_read_increment(&cfg,false);
  channel_config_set_write_increment(&cfg,true);
  channel_config_set_ring(&cfg,true,RING_BITS);
  channel_config_set_dreq(&cfg,pio_get_dreq(engine,sm,false));
  dma_channel_configure(dmaCh,&cfg,samples,&engine->rxf[sm],UINT32_MAX,true);
  engine->fdebug=1u<<(PIO_FDEBUG_RXSTALL_LSB+sm);
  startedAt=millis();rssiAt=micros();
  pio_sm_set_enabled(engine,sm,true);
  running=true;
}
static void restart(){
  stopInput();decoder.reset(packet);overruns=prevExtra=0;
  used=rssiN=rssiSum=0;rssiPeak=255;
  if(radio.start(setting,bitSync,fifoMode))startInput();
}
static void drainDma(){
  const uint32_t left=dma_channel_hw_addr(dmaCh)->transfer_count;
  const uint32_t end=UINT32_MAX-left;
  __dmb();
  if(!left || end-used>=WORDS-64 || (engine->fdebug&(1u<<(PIO_FDEBUG_RXSTALL_LSB+sm)))){
    overruns++;stopInput();startInput();return;
  }
  while(used<end) {
    uint32_t w=samples[used&(WORDS-1)];
    if(tracing && Serial)traceWord(w,used,end-used-1);
    const uint32_t t=micros();
    decoder.word(w);
    cpuUs+=micros()-t;
    if(++cpuWords==2400){
      decoderPermille=cpuUs/1000;
      cpuWords=cpuUs=0;
    }
    ++used;
  }
}
static void drainPacket(){
  const uint32_t t=micros();
  if(t-fifoAt<250)return;
  fifoAt=t;
  const uint8_t flags=radio.read(0x3f);
  if(flags&0x10){
    ++overruns;
    spiDev.write(0x3f,0x10); // clear FIFO and overrun
    spiDev.write(0x0d,0x40); // manually restart without retuning
    return;
  }
  if(!(flags&4))return; // PayloadReady
  uint8_t bytes[ais::FIFO_BYTES];
  for(auto& b:bytes)b=radio.read(0);
  ++fifoBlocks;
  auto& v=decoder.dec[0];
  unsigned endBit=0;
  const bool valid=ais::unpackFifo(bytes,sizeof bytes,v,endBit);
  if(logFifo && Serial){
    char hex[2*ais::FIFO_BYTES+1];
    const char* digits="0123456789ABCDEF";
    char* pos=hex;
    for(uint8_t b:bytes){*pos++=digits[b>>4];*pos++=digits[b&15];}
    *pos=0;
    Serial.printf("F,%lu,%lu,%u,%s\n",(unsigned long)fifoBlocks,
      (unsigned long)(millis()-startedAt),unsigned(valid),hex);
  }
  if(valid){++decoder.good;packet(v.last,v.lastN);}
}
static void pollInput(){
  if(!running)return;
  if(fifoActive)drainPacket();else drainDma();
  uint32_t t=micros();
  if(t-rssiAt>=910){
    rssiAt=t;
    uint8_t r=radio.read(0x11);
    if(rssiN<4000000){rssiSum+=r;rssiN++;}
    if(r<rssiPeak)rssiPeak=r;
    if(automatic && !tracing && !fifoActive){
      int next;
      if(tuner.update(t,r,spiDev.fei(),setting.offset,next)){
        prevValid+=decoder.good;
        prevExtra+=decoder.extra;
        setting.offset=next;
        stopInput();
        if(radio.start(setting,bitSync,fifoMode))startInput();
      }
    }
  }
}
static void status(){
  if(!Serial)return;
  const uint8_t id=radio.read(0x42),op=radio.read(1),irq=radio.read(0x3e);
  // Diagnostics share CDC with standard !AIVDM lines. RSSI is reported
  // in positive half-dB counts (RSSI in dBm = -count / 2).
  Serial.printf("XL1,state=%s,id=%02X,op=%02X,irq=%02X,reg=%02X,boot_irq=%02X,auto=%u,observations=%lu,estimate=%d,adjustments=%lu,"
                "ch=%c,hz=%lu,bw=%u,sync=%u,gain=%u,fifo=%u,packets=%lu,ms=%lu,words=%lu,high=%lu,"
                "edges=%lu,flags=%lu,checked=%lu,valid=%lu,extra=%lu,dec_permille=%lu,gaps=%lu,rssi=%lu,peak=%lu\n",
    radio.error,(unsigned)id,(unsigned)op,(unsigned)irq,(unsigned)radio.failAddr,(unsigned)radio.irq,(unsigned)automatic,(unsigned long)tuner.accepted,tuner.estimate,(unsigned long)tuner.adjustments,
    setting.channel,(unsigned long)setting.hz(),setting.bandwidth,unsigned(bitSync||fifoActive),setting.gain,unsigned(fifoActive),(unsigned long)fifoBlocks,
    (unsigned long)(running?millis()-startedAt:0),(unsigned long)used,(unsigned long)decoder.dec[0].highs,
    (unsigned long)decoder.dec[0].edges,(unsigned long)decoder.dec[0].flagCandidates,(unsigned long)decoder.dec[0].checks,
    (unsigned long)(decoder.good+prevValid),(unsigned long)(decoder.extra+prevExtra),
    (unsigned long)decoderPermille,(unsigned long)overruns,(unsigned long)(rssiN?rssiSum/rssiN:0),
    (unsigned long)(rssiN?rssiPeak:0));
  rssiSum=rssiN=0;rssiPeak=255;
}
static void command(char* s){
  if(!strcmp(s,"T0")){tracing=false;inBatch=0;status();return;}
  if(!strcmp(s,"F1") && fifoActive){logFifo=true;status();return;}
  if(!strcmp(s,"F0")){logFifo=false;status();return;}
  if(!strcmp(s,"T1") && running && !fifoActive){
    inBatch=0;tracing=true;status();return;
  }
  if(!strcmp(s,"I")||!strcmp(s,"STATUS")){status();return;}
  if(!strcmp(s,"S")){stopInput();radio.stop();status();return;}
  if(!strcmp(s,"R")){prevValid=0;tuner.reset();restart();status();return;}
  if(!strcmp(s,"AUTO A")||!strcmp(s,"AUTO B")){
    fifoMode=bitSync=false;automatic=true;prevValid=0;tuner.reset();setting=xl::Settings{};setting.channel=s[5];
    restart();status();return;
  }
  if(!strncmp(s,"TUNE ",5)||!strncmp(s,"FIFO ",5)){
    xl::Settings next;
    if(kb::tune(s+5,next)){
      fifoMode=s[0]=='F';bitSync=false;prevValid=0;tuner.reset();automatic=false;setting=next;restart();status();return;
    }
  }
  // Whole configuration is applied atomically. No arbitrary register writes.
  int offset=0;unsigned bw=0,sync=0,gain=0;
  char ch=0,extra=0;
  if(s[0]=='L' && s[1]==' ' && sscanf(s+2,"%c %d %u %u %u %c",&ch,&offset,&bw,&sync,&gain,&extra)==5 && sync<=1) {
    xl::Settings next;
    next.channel=ch;next.offset=offset;next.bandwidth=bw;next.gain=gain;
    if(next.valid()){fifoMode=false;bitSync=sync!=0;prevValid=0;tuner.reset();automatic=false;setting=next;restart();status();return;}
  }
  if(Serial)Serial.println("ERR,commands I | T0 | T1 | R | S | AUTO A | AUTO B | TUNE A 3000 10 | FIFO A 3000 10 | L A 0 10 0 1");
}
void setup(){
  pinMode(D0,INPUT);pinMode(D1,INPUT); // prior antenna bridge stays passive
  Serial.begin(115200);
  spiDev.begin();initInput();delay(100);
  restart();
}
void loop(){
  pollInput();
  static char cmd[48];static unsigned length=0;static bool skip=false;
  if(!Serial){length=0;skip=false;logFifo=tracing=false;inBatch=0;return;}
  while(Serial.available()){
    int v=Serial.read();
    if(v<0)break;
    if(v=='\n'){
      if(length&&!skip){cmd[length]=0;command(cmd);}
      length=0;skip=false;
    }else if(v!='\r'){
      if(length>=sizeof(cmd)-1)skip=true;
      else cmd[length++]=char(v);
    }
    pollInput();
  }
}
