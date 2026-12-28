// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "AisBits.h"
#include "SxReceive.h"
namespace kb {
constexpr unsigned FRAMES=24;
struct Block { uint8_t bytes[FRAMES*4]; };
struct Message { char channel; uint8_t len; uint8_t body[ais::MAX_BYTES]; };
struct Network {
  char ssid[33], password[64];
  uint8_t ip[4];
  uint16_t port;
  bool enabled()const{
    return ssid[0]&&ssid[32]==0&&password[63]==0&&port&&ip[0]>0&&ip[0]<224&&ip[0]!=127;
  }
};
inline int digit(char c){
  if(c>='0'&&c<='9')return c-'0';
  if(c>='a'&&c<='f')return c-'a'+10;
  if(c>='A'&&c<='F')return c-'A'+10;
  return -1;
}
inline bool unhex(char* result,unsigned size,const char* hex){
  size_t n=strlen(hex);
  if(!n || n%2 || n/2>=size)return false;
  for(unsigned i=0;i<n;i+=2){
    int a=digit(hex[i]),b=digit(hex[i+1]);
    if(a<0||b<0||(!a&&!b))return false;
    result[i/2]=char((a<<4)|b);
  }
  result[n/2]=0;
  return true;
}
inline bool parseNetwork(const char* str, Network& out){
  Network n{};
  char ss[66],pw[128],tail;
  unsigned a[4],port;
  if(sscanf(str,"%65s %127s %3u.%3u.%3u.%3u %5u %c",ss,pw,&a[0],&a[1],&a[2],&a[3],&port,&tail)!=7)return false;
  if(!unhex(n.ssid,sizeof n.ssid,ss)||!unhex(n.password,sizeof n.password,pw)||strlen(n.password)<8)return false;
  for(int i=0;i<4;i++){if(a[i]>255)return false;n.ip[i]=uint8_t(a[i]);}
  if(!port||port>65535)return false;
  n.port=uint16_t(port);
  if(!n.enabled())return false;
  out=n;
  return true;
}
inline bool tune(const char* str,xl::Settings& value){
  char tail;
  xl::Settings s;
  if(sscanf(str,"%c %6d %2u %c",&s.channel,&s.offset,&s.bandwidth,&tail)!=3 || !s.valid())return false;
  value=s;
  return true;
}
inline uint32_t updateCrc(uint32_t state,const uint8_t* bytes,unsigned len){
  for(unsigned i=0;i<len;i++){
    state^=bytes[i];
    for(unsigned j=0;j<8;j++)state=(state>>1)^((state&1)?0xedb88320u:0);
  }
  return state;
}
} // namespace kb
