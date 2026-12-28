// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>
#include <stdlib.h>

namespace kb {
// Feed RegRssiValue (positive half-dB counts) and signed RegFei once per
// 0.4 to 1.5 ms. Only change frequency AFTER a burst and a quiet guard.
// This is an estimator, not a way to turn an RSSI peak into a decoded frame.
struct Tuner {
  static constexpr int limit=8000;
  int32_t floorQ=216*256;
  uint32_t previous=0,start=0,last=0,consensusAt=0,validAt=0;
  uint32_t accepted=0,adjustments=0;
  bool active=false,haveFix=false,dirty=false;
  int hz[5]={},n=0;
  int64_t sum2=0;
  int32_t sum=0;
  unsigned count=0;
  int peak=255,estimate=0;
  int floorCounts()const{return (floorQ+128)/256;}
  void reset(){*this=Tuner{};}
  void valid(uint32_t t){haveFix=true;validAt=t;}
  void clearWindow(){active=false;sum=0;sum2=0;count=0;peak=255;dirty=false;}
  void observe(uint32_t t,int frequency){
    if(n && t-consensusAt>120000000u)n=0;
    consensusAt=t;
    ++accepted;
    if(n==5){for(int i=1;i<5;i++)hz[i-1]=hz[i];--n;}
    hz[n++]=frequency;
    int sorted[5];
    for(int i=0;i<n;++i){
      int j=i;
      while(j && sorted[j-1]>hz[i]){sorted[j]=sorted[j-1];--j;}
      sorted[j]=hz[i];
    }
    estimate=sorted[n/2];
  }
  bool update(uint32_t t,uint8_t rssi,int16_t fei,int current,int& next){
    if(previous && (t-previous)>3500u)clearWindow();
    previous=t;
    if(haveFix && t-validAt>45000000u)haveFix=false;
    const int base=floorCounts();
    if(!active){
      // A slow, clipped baseline follows changes in the ambient noise.
      int32_t delta=(int32_t(rssi)*256-floorQ)/256;
      floorQ+=delta>6?6:delta< -6?-6:delta;
      if(rssi>base-20)return false;
      active=true;start=last=t;
    }
    if(t-start>40000u)dirty=true;  // reject long carriers
    if(rssi<=base-12){
      last=t;
      if(!dirty && t-start>=500u){
        const int f=int((int32_t(fei)*15625)/256); // 32 MHz / 2^19
        if(abs(f)>12000)dirty=true;
        else{sum+=f;sum2+=int64_t(f)*f;++count;}
      }
      if(peak>rssi)peak=rssi;
      return false;
    }
    if(t-last<4000u)return false;
    uint32_t length=last-start;
    const bool usable=!dirty && length>=17000u && length<=31000u && count>=11 && peak<=base-24;
    bool acceptedNow=false;
    if(usable){
      const int mean=sum/int(count);
      const int64_t var=sum2/int(count)-int64_t(mean)*mean;
      // The changing information symbols cause frequency spread. Discard
      // steady carriers and obviously incoherent bursts.
      if(var>=250*250 && var<2100*2100 && abs(mean)<=limit+500){observe(t,mean);acceptedNow=true;}
    }
    clearWindow();
    if(!acceptedNow || n<3 || haveFix)return false;
    unsigned agree=0;
    for(int i=0;i<n;i++)agree+=abs(hz[i]-estimate)<=550;
    if(agree<3 || abs(estimate)<425)return false;
    const int candidate=current+estimate;
    if(candidate< -limit || candidate>limit)return false;
    next=candidate;
    n=0;++adjustments;
    return true;
  }
};
} // namespace kb
