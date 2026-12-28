// SPDX-License-Identifier: MIT
// Keelbit, single-channel receive-only AIS for XIAO ESP32C3.
// Arduino-ESP32 3.0.7 (ESP-IDF 5.1). No LoRa library or external clock required.
#include <Arduino.h>
#include <SPI.h>
#include <Preferences.h>
#include <WiFi.h>
#include <WiFiUdp.h>
#include <driver/i2s_std.h>
#include <atomic>
#include <KeelbitCore.h>

#if !defined(CONFIG_IDF_TARGET_ESP32C3)
#error Select Seeed XIAO ESP32C3 in the Espressif Arduino core.
#endif
static_assert(D2==4 && D3==5 && D4==6 && D8==8 && D9==9 && D10==10,
              "Select XIAO ESP32C3, not another XIAO pinout");
struct Bus {
  void begin(){
    pinMode(D2,OUTPUT); digitalWrite(D2,HIGH);
    pinMode(D3,INPUT);
    SPI.begin(D8,D9,D10,-1);
  }
  void reset(){
    pinMode(D3,OUTPUT_OPEN_DRAIN); digitalWrite(D3,LOW); delayMicroseconds(180);
    pinMode(D3,INPUT); delay(15);
  }
  void delayMs(unsigned n){delay(n);}
  uint8_t xfer(uint8_t a,uint8_t v){
    SPI.beginTransaction(SPISettings(1000000,MSBFIRST,SPI_MODE0));
    digitalWrite(D2,LOW);
    SPI.transfer(a);
    uint8_t r=SPI.transfer(v);
    digitalWrite(D2,HIGH);
    SPI.endTransaction();
    return r;
  }
  int16_t fei(){
    SPI.beginTransaction(SPISettings(1000000,MSBFIRST,SPI_MODE0));
    digitalWrite(D2,LOW);
    SPI.transfer(0x1d);
    uint16_t hi=SPI.transfer(0);
    uint16_t lo=SPI.transfer(0);
    digitalWrite(D2,HIGH);SPI.endTransaction();
    return int16_t((hi<<8)|lo);
  }
  uint8_t read(uint8_t a){return xfer(a&0x7f,0);}
  void write(uint8_t a,uint8_t v){
    if(a==1 && v!=xl::STANDBY && v!=xl::RECEIVE && v!=xl::SLEEP)return;
    xfer(a|0x80,v);
  }
};
static Bus bus;
static xl::Radio<Bus> radio(bus);
static xl::Settings setting;
static kb::Network net{};
static kb::Tuner tuner;
static bool automatic=true;
static uint32_t previousPoll=0,previousGood=0;
static Preferences prefs;
static WiFiUDP udp;
static i2s_chan_handle_t rx=nullptr;
static ais::DiverseReceiver decoder;
static QueueHandle_t messages,rawQueue;
static bool streaming=false,enabled=false;
static uint32_t previousTry=0,sent=0,netLoss=0,packetSeq=0;
static volatile uint32_t dmaLoss=0; // sole writer is the I2S ISR
static std::atomic<uint32_t> blocks{0},rawLeft{0},rawLoss{0},queueLoss{0},good{0};
static uint32_t requested=0,written=0,initialLoss=0;
static std::atomic<uint32_t> ones{0};
static unsigned rawCrc=0;
static char currentChannel='A';

static bool IRAM_ATTR overflow(i2s_chan_handle_t,i2s_event_data_t*,void*){
  ++dmaLoss;
  return false;
}

static void startI2S(){
  // Stereo frames are just convenient containers for 32 asynchronous levels.
  // 2400 x 2 x 16 = 76800 samples/s. 512 x gives a viable master clock divider.
  i2s_chan_config_t c=I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0,I2S_ROLE_MASTER);
  c.dma_desc_num=16; c.dma_frame_num=kb::FRAMES;
  ESP_ERROR_CHECK(i2s_new_channel(&c,nullptr,&rx));
  i2s_std_config_t fmt{};
  fmt.clk_cfg=I2S_STD_CLK_DEFAULT_CONFIG(2400);
  fmt.clk_cfg.mclk_multiple=I2S_MCLK_MULTIPLE_512;
  fmt.slot_cfg=I2S_STD_MSB_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT,I2S_SLOT_MODE_STEREO);
  fmt.gpio_cfg.mclk=I2S_GPIO_UNUSED;
  fmt.gpio_cfg.bclk=I2S_GPIO_UNUSED;
  fmt.gpio_cfg.ws=I2S_GPIO_UNUSED;
  fmt.gpio_cfg.dout=I2S_GPIO_UNUSED;
  fmt.gpio_cfg.din=gpio_num_t(D4);
  pinMode(D4,INPUT_PULLDOWN);
  ESP_ERROR_CHECK(i2s_channel_init_std_mode(rx,&fmt));
  i2s_event_callbacks_t callbacks{};
  callbacks.on_recv_q_ovf=overflow;
  ESP_ERROR_CHECK(i2s_channel_register_event_callback(rx,&callbacks,nullptr));
  ESP_ERROR_CHECK(i2s_channel_enable(rx));
}

static void receivePacket(const uint8_t* d,unsigned n){
  kb::Message m{};
  m.len=uint8_t(n);m.channel=currentChannel;
  memcpy(m.body,d,n);
  if(xQueueSend(messages,&m,0)!=pdTRUE)++queueLoss;
  ++good;
}
static std::atomic<bool> pauseRx{true},paused{false};
static void receiveTask(void*){
  // Separate DMA drain from USB, Wi-Fi association, DNS and UDP delays.
  alignas(4) uint16_t data[kb::FRAMES*2];
  uint32_t lastLoss=0;
  decoder.reset(receivePacket);
  for(;;){
    size_t n=0;
    esp_err_t err=i2s_channel_read(rx,data,sizeof data,&n,500);
    if(err!=ESP_OK || n!=sizeof data){
      ++rawLoss; decoder.discontinuity(); vTaskDelay(1); continue;
    }
    if(pauseRx){
      decoder.discontinuity();paused=true;continue;
    }
    paused=false;
    if(lastLoss!=dmaLoss){decoder.discontinuity();lastLoss=dmaLoss;}
    kb::Block b;
    uint32_t high=0;
    for(unsigned i=0;i<kb::FRAMES*2;i++){
      uint16_t value=ais::fromI2S(data[i]);
      b.bytes[2*i]=uint8_t(value);
      b.bytes[2*i+1]=uint8_t(value>>8);
      decoder.byte(b.bytes[2*i]);
      decoder.byte(b.bytes[2*i+1]);
      high+=__builtin_popcount(value);
    }
    ones+=high;
    ++blocks;
    if(rawLeft.load()){
      if(xQueueSend(rawQueue,&b,0)!=pdTRUE)++rawLoss;
      --rawLeft;
    }
  }
}

static void emit(const char* line){
  if(!streaming && Serial)Serial.println(line);
  if(!net.enabled())return;
  if(WiFi.status()!=WL_CONNECTED){++netLoss;return;}
  IPAddress dest(net.ip[0],net.ip[1],net.ip[2],net.ip[3]);
  if(!udp.beginPacket(dest,net.port)){++netLoss;return;}
  const size_t n=strlen(line);
  bool ok=udp.write((const uint8_t*)line,n)==n;
  ok=(udp.write((const uint8_t*)"\r\n",2)==2)&&ok;
  if(udp.endPacket()==1 && ok)++sent;else ++netLoss;
}
static void wifiStart(){
  udp.stop();
  if(!net.enabled()){WiFi.mode(WIFI_OFF);return;}
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(net.ssid,net.password);
  previousTry=millis();
}
static bool reconfigure(const xl::Settings& next,bool newSession){
  if(streaming||!next.valid())return false;
  pauseRx=true;
  const uint32_t t=millis();
  while(!paused){
    if(millis()-t>1000)return false;
    delay(1);
  }
  enabled=radio.start(next);
  if(!enabled)return false;
  setting=next;currentChannel=next.channel;
  // Drain DMA data queued during the tuning change.
  delay(200);
  if(newSession){
    tuner.reset();blocks=0;ones=0;good=0;previousGood=0;
  }
  pauseRx=false;
  return true;
}
static void tunePoll(){
  if(!enabled || !automatic || streaming)return;
  uint32_t t=micros();
  if(t-previousPoll<850u)return;
  previousPoll=t;
  uint32_t valid=good.load();
  if(previousGood!=valid){tuner.valid(t);previousGood=valid;}
  const uint8_t rssi=bus.read(0x11);
  const int16_t error=bus.fei();
  int candidate;
  if(tuner.update(t,rssi,error,setting.offset,candidate)){
    xl::Settings next=setting;
    next.offset=candidate;
    if(!reconfigure(next,false)){
      enabled=false;
      if(Serial)Serial.println("ERR tuning");
    }
  }
}
static void status(){
  Serial.printf("KB1 state=%s id=%02X op=%02X irq=%02X channel=%c offset=%d bw=%u blocks=%lu high=%lu good=%lu dma_loss=%lu queue_loss=%lu io_loss=%lu wifi=%s sent=%lu udp_loss=%lu auto=%u observations=%lu estimate=%d adjustments=%lu rssi_x2=%d\n",
    radio.error,bus.read(0x42),bus.read(1),bus.read(0x3e),setting.channel,setting.offset,setting.bandwidth,
    (unsigned long)blocks.load(),(unsigned long)ones.load(),(unsigned long)good.load(),
    (unsigned long)dmaLoss,(unsigned long)queueLoss.load(),(unsigned long)rawLoss.load(),
    !net.enabled()?"off":WiFi.status()==WL_CONNECTED?"up":"down",
    (unsigned long)sent,(unsigned long)netLoss,unsigned(automatic),
    (unsigned long)tuner.accepted,tuner.estimate,(unsigned long)tuner.adjustments,-int(bus.read(0x11)));
}
static bool command(char* s){
  if(!strcmp(s,"STATUS")){status();return true;}
  if(!strcmp(s,"FORGET")){
    prefs.remove("network");
    net={};WiFi.disconnect(true,true);udp.stop();
    Serial.println("OK FORGET");return true;
  }
  if(!strncmp(s,"NET ",4)){
    kb::Network n{};
    if(!kb::parseNetwork(s+4,n))return false;
    if(prefs.putBytes("network",&n,sizeof n)!=sizeof n)return false;
    net=n;wifiStart();Serial.println("OK NET");return true;
  }
  if(!strcmp(s,"AUTO A")||!strcmp(s,"AUTO B")){
    xl::Settings next;next.channel=s[5];
    if(!reconfigure(next,true))return false;
    automatic=true;
    Serial.println("OK AUTO");return true;
  }
  if(!strncmp(s,"TUNE ",5)){
    xl::Settings next;
    if(!kb::tune(s+5,next)||!reconfigure(next,true))return false;
    automatic=false;
    Serial.println("OK TUNE");return true;
  }
  if(!strcmp(s,"SAVE")&&enabled){
    if(prefs.putBytes("radio",&setting,sizeof setting)!=sizeof setting)return false;
    if(!prefs.putBool("auto",automatic))return false;
    Serial.println("OK SAVE");return true;
  }
  unsigned sec;char extra;
  if(sscanf(s,"RAW %3u %c",&sec,&extra)==1&&sec>=1&&sec<=300&&enabled){
    xQueueReset(rawQueue);
    requested=sec*100; written=0; rawCrc=0xffffffff;
    initialLoss=dmaLoss+rawLoss.load();
    streaming=true;
    Serial.printf("RAW1 %lu 76800 %c %d %u\n",(unsigned long)(requested*sizeof(kb::Block)),setting.channel,setting.offset,setting.bandwidth);
    rawLeft=requested;
    return true;
  }
  return false;
}
static void usbLoop(){
  static char line[256];static size_t used=0;static bool skip=false;
  if(streaming){
    kb::Block b;
    // Load the counter before reading the queue. The receive task commits
    // the final block to the queue before it decrements rawLeft to zero.
    const bool finished=rawLeft.load()==0;
    if(xQueueReceive(rawQueue,&b,0)==pdTRUE){
      size_t n=Serial.write(b.bytes,sizeof b.bytes);
      if(n!=sizeof b.bytes)++rawLoss;
      rawCrc=kb::updateCrc(rawCrc,b.bytes,sizeof b.bytes);
      written+=n;
    }else if(finished){
      uint32_t errors=dmaLoss+rawLoss.load()-initialLoss;
      Serial.printf("\nEND %lu %08lX %lu\n",(unsigned long)written,(unsigned long)(rawCrc^0xffffffff),(unsigned long)errors);
      streaming=false;
    }
    return;
  }
  while(Serial.available()&&!streaming){
    int c=Serial.read();
    if(c<0)break;
    if(c=='\r')continue;
    if(c=='\n'){
      line[used]=0;
      if(skip || (used&&!command(line)))Serial.println("ERR command");
      memset(line,0,sizeof line);
      used=0;skip=false;
    }else if(c==0||used>=sizeof(line)-1)skip=true;
    else if(!skip)line[used++]=char(c);
  }
}
void setup(){
  Serial.begin(115200);
  bus.begin();
  prefs.begin("keelbit",false);
  if(prefs.getBytesLength("network")==sizeof(net))prefs.getBytes("network",&net,sizeof net);
  if(prefs.getBytesLength("radio")==sizeof(setting)){
    xl::Settings temp;
    prefs.getBytes("radio",&temp,sizeof temp);
    if(temp.valid())setting=temp;
  }
  messages=xQueueCreate(12,sizeof(kb::Message));
  rawQueue=xQueueCreate(32,sizeof(kb::Block));
  if(!messages||!rawQueue)abort();
  startI2S();
  if(xTaskCreate(receiveTask,"ais-rx",6144,nullptr,4,nullptr)!=pdPASS)abort();
  automatic=prefs.getBool("auto",true);
  reconfigure(setting,true);
  wifiStart();
}
void loop(){
  tunePoll();
  usbLoop();
  kb::Message m;
  while(xQueueReceive(messages,&m,0)==pdTRUE)ais::nmea(m.body,m.len,m.channel,packetSeq++,emit);
  if(net.enabled() && WiFi.status()!=WL_CONNECTED && millis()-previousTry>=30000){
    previousTry=millis();
    WiFi.reconnect();
  }
  delay(1);
}
