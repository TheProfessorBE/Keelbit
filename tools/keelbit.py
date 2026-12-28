#!/usr/bin/env python3
"""USB provisioning and raw recording for Keelbit. No secrets on the command line."""
import argparse
from getpass import getpass
import ipaddress
import json
import re
import socket
from pathlib import Path
import time
import zlib


def network(ssid,password,host,port):
    ip=ipaddress.IPv4Address(host)
    if ip.is_loopback or ip.is_multicast or ip.is_unspecified or ip.is_reserved or not 1<=port<=65535:
        raise ValueError('Specify a unicast IPv4 address and UDP port 1..65535')
    s,p=ssid.encode(),password.encode()
    if not 1<=len(s)<=32 or not 8<=len(p)<=63 or b'\x00' in s+p:
        raise ValueError('SSID must be 1..32 bytes and passphrase 8..63 bytes')
    return f'NET {s.hex()} {p.hex()} {ip} {port}'


def line(dev,timeout=4):
    stop=None if timeout is None else time.monotonic()+timeout
    pending=b''
    while stop is None or time.monotonic()<stop:
        pending+=dev.read_until(b'\n',600)
        if len(pending)>600:raise ValueError('Serial line too long')
        if pending.endswith(b'\n'):
            yield pending.strip()
            pending=b''


def request(dev,cmd,prefix):
    dev.write((cmd+'\n').encode())
    for raw in line(dev):
        if raw.startswith(b'ERR'):raise RuntimeError('Command rejected by board')
        if raw.startswith(prefix):return raw
    raise TimeoutError('No matching board reply. Check port, firmware and USB cable.')


def sentence(raw):
    """Validate a complete USB sentence. Return bytes with CRLF or None."""
    if len(raw)>80 or not raw.startswith(b'!AIVDM,'):
        return None
    body,sep,crc=raw[1:].partition(b'*')
    if not sep or re.fullmatch(b'[0-9A-Fa-f]{2}',crc) is None:
        return None
    check=0
    for octet in body:
        check^=octet
    if check!=int(crc,16):
        return None
    fields=body.split(b',')
    if len(fields)!=7:
        return None
    _,parts,index,seq,channel,data,padding=fields
    if (re.fullmatch(b'[1-9]',parts) is None or re.fullmatch(b'[1-9]',index) is None
            or index>parts or channel not in (b'A',b'B')
            or re.fullmatch(b'[0-9]?',seq) is None or (parts!=b'1' and not seq)
            or re.fullmatch(rb'[0-W\x60-w]{1,60}',data) is None
            or re.fullmatch(b'[0-5]',padding) is None or (index!=parts and padding!=b'0')):
        return None
    return raw+b'\r\n'


def bridge(dev,port,seconds=None):
    """Only forward to AIS-catcher on this computer. Never forward diagnostics."""
    if not 1<=port<=65535:
        raise ValueError('Choose a local UDP port between 1 and 65535')
    forwarded=ignored=0
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sender:
        print(f'Forwarding validated AIVDM to 127.0.0.1:{port} (Ctrl+C to stop)',flush=True)
        try:
            for raw in line(dev,seconds):
                packet=sentence(raw)
                if packet is None:
                    ignored+=int(raw.startswith(b'!'))
                    continue
                sender.sendto(packet,('127.0.0.1',port))
                forwarded+=1
        except KeyboardInterrupt:
            pass
    print(f'{forwarded} NMEA lines forwarded, {ignored} invalid lines ignored')
    return forwarded,ignored


def capture(dev,path,seconds):
    if path.exists():raise FileExistsError(path)
    header=request(dev,'RAW '+str(seconds),b'RAW1 ')
    _,count,rate,*_=header.split()
    if int(count)!=seconds*9600 or int(rate)!=76800:raise ValueError('Invalid stream header')
    data=bytearray()
    while len(data)<int(count):
        chunk=dev.read(min(4096,int(count)-len(data)))
        if not chunk:raise TimeoutError('Short capture. Recording discarded.')
        data.extend(chunk)
    # A missing block results in a short stream, never a partial file.
    end=next((x for x in line(dev) if x.startswith(b'END ')),b'').split()
    if len(end)!=4 or int(end[1])!=len(data) or int(end[2],16)!=zlib.crc32(data) or int(end[3]):
        raise ValueError('CRC or continuity check failed. Recording discarded.')
    with path.open('xb') as f:f.write(data)
    print(header.decode(),path)


def trace_lines(dev,timeout):
    """Read 100 telemetry lines/s in chunks. A USB read may contain split records."""
    deadline=time.monotonic()+timeout
    pending=bytearray()
    while time.monotonic()<deadline:
        chunk=dev.read(max(1,min(8192,dev.in_waiting)))
        if not chunk:
            raise TimeoutError('RP2040 telemetry stopped')
        pending.extend(chunk)
        while b'\n' in pending:
            end=pending.index(b'\n')
            if end>600:raise ValueError('Serial line too long')
            record=bytes(pending[:end]).rstrip(b'\r')
            del pending[:end+1]
            yield record
        if len(pending)>600:raise ValueError('Serial line too long')


def rp_capture(dev,path,seconds,trace=False):
    """RP2040 can include RSSI and FEI readings alongside lossless DIO2."""
    info=path.with_name(path.name+'.json')
    if path.exists() or (trace and info.exists()):
        raise FileExistsError('Choose a new recording name')
    start=request(dev,'T1',b'XL1,')
    buf=bytearray()
    expect=None
    reports=[]
    blocks=0
    try:
        for record in trace_lines(dev,seconds+5):
            if record.startswith(b'!AIVDM,'):
                if sentence(record) and record.split(b',')[1]==record.split(b',')[2]:
                    reports.append(blocks*10)
                continue
            if not record.startswith(b'T,'):
                raise ValueError('Invalid trace response')
            _,num,payload=record.split(b',')
            if not num.isdigit() or len(payload)!=384:raise ValueError('Truncated trace record')
            offset=int(num)
            block=bytes.fromhex(payload.decode())
            if len(block)!=192 or (expect is not None and expect!=offset):
                raise ValueError('Missing or damaged trace data')
            expect=(offset+24)&0xffffffff
            if trace:
                buf.extend(block)
            else:
                buf.extend(b''.join(block[j:j+4] for j in range(0,192,8)))
            blocks+=1
            if blocks>=seconds*100:
                break
    finally:
        status=request(dev,'T0',b'XL1,')
    def fields(raw):
        return dict(field.split('=',1) for field in raw.decode().split(',')[1:])
    before,after=fields(start),fields(status)
    if blocks!=seconds*100 or int(after['gaps']) or int(before['gaps']):
        raise ValueError('Discontinuous recording discarded')
    if trace:
        meta={'sample_rate':76800,'channel':before['ch'],'frequency_hz':int(before['hz']),
              'bandwidth':int(before['bw']),'seconds':seconds,'report_ms':reports,
              'format':'xlraw-v1','record_bytes':8,
              'gain':int(before.get('gain',1)),'bit_sync':bool(int(before.get('sync',0)))}
        with info.open('x',encoding='utf-8') as f:
            json.dump(meta,f,indent=2)
            f.write('\n')
    with path.open('xb') as f:
        f.write(buf)
    print(blocks*768,'samples',path)


def tune_command(channel, offset, bw, rp, *, bit_sync=False, gain=1, fifo=False):
    """Use only the bounded receive commands understood by the attached target."""
    if channel not in ('A','B') or abs(offset)>8000 or bw not in (5,6,8,10,12,16,21):
        raise ValueError('Check the channel, offset and bandwidth')
    if gain not in range(1,7):
        raise ValueError('Use G1 through G6')
    if (fifo or bit_sync or gain!=1) and not rp:
        raise ValueError('--fifo, --bit-sync and manual gain require an RP2040')
    if fifo and (bit_sync or gain!=1):
        raise ValueError('Packet mode already uses hardware sync and G1')
    settings=f'{channel} {offset} {bw}'
    if fifo:return 'FIFO '+settings
    if bit_sync or gain!=1:return f'L {settings} {int(bit_sync)} {gain}'
    return 'TUNE '+settings


def main():
    import serial
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',required=True,help='USB serial port, e.g. COM7 or /dev/ttyACM0')
    sub=p.add_subparsers(dest='operation',required=True)
    for name in ('status','forget','save','listen'):sub.add_parser(name)
    local=sub.add_parser('bridge',help='Forward valid USB sentences to local AIS-catcher')
    local.add_argument('--udp-port',default=10110,type=int)
    local.add_argument('--seconds',type=int,help='Forward for a limited time')
    wifi=sub.add_parser('wifi')
    wifi.add_argument('ssid');wifi.add_argument('destination')
    wifi.add_argument('--udp-port',default=10110,type=int)
    auto=sub.add_parser('auto');auto.add_argument('channel',choices='AB')
    tune=sub.add_parser('tune');tune.add_argument('channel',choices='AB')
    tune.add_argument('offset',type=int);tune.add_argument('--bw',type=int,choices=[5,6,8,10,12,16,21],default=10)
    tune.add_argument('--gain',type=int,choices=range(1,7),default=1,help='RP2040 bench LNA gain, 1 is highest')
    tune.add_argument('--bit-sync',action='store_true',help='RP2040 bench hardware clock recovery')
    tune.add_argument('--fifo',action='store_true',help='RP2040 experimental SX1278 SPI packet mode')
    rec=sub.add_parser('record')
    rec.add_argument('path',type=Path);rec.add_argument('--seconds',default=10,type=int)
    rec.add_argument('--trace',action='store_true',help='RP2040 only. Include telemetry in a .xlraw file')
    args=p.parse_args()
    action=args.operation
    if action=='record' and not 1<=args.seconds<=3600:p.error('Choose 1..3600 seconds')
    if action=='tune' and abs(args.offset)>8000:p.error('Limit is ±8000 Hz')
    if action=='bridge' and args.seconds is not None and args.seconds<=0:p.error('Choose a positive duration')
    if action=='record' and (args.path.suffix.lower()=='.xlraw')!=args.trace:
        p.error('Use the .xlraw extension with --trace, and .raw for plain samples')
    with serial.Serial(args.port,115200,timeout=.55,write_timeout=2) as dev:
        time.sleep(.35)
        status=request(dev,'STATUS',(b'KB1 ',b'XL1,'))
        rp=status.startswith(b'XL1,')
        if rp and action in ('wifi','forget','save'):p.error('This command requires an ESP32-C3')
        if action=='status':print(status.decode());return
        if action=='bridge':
            bridge(dev,args.udp_port,args.seconds)
            return
        if action=='listen':
            try:
                for raw in line(dev,None):
                    if sentence(raw):print(raw.decode(),flush=True)
            except KeyboardInterrupt:
                pass
            return
        if action=='record':
            if not rp and args.seconds>300:p.error('ESP32-C3 recordings are limited to 300 seconds')
            if not rp and args.trace:p.error('--trace requires an RP2040')
            if rp and b'fifo=1' in status.split(b','):
                p.error('Raw recording requires DIO2 mode. Use auto A or auto B first.')
            if rp:rp_capture(dev,args.path,args.seconds,trace=args.trace)
            else:capture(dev,args.path,args.seconds)
            return
        if action=='wifi':
            cmd=network(args.ssid,getpass('Wi-Fi password: '),args.destination,args.udp_port)
        elif action=='auto':cmd='AUTO '+args.channel
        elif action=='tune':
            try:
                cmd=tune_command(args.channel,args.offset,args.bw,rp,
                                 bit_sync=args.bit_sync,gain=args.gain,fifo=args.fifo)
            except ValueError as exc:
                p.error(str(exc))
        else:cmd=action.upper()
        print(request(dev,cmd,b'XL1,' if rp else b'OK ').decode())


if __name__=='__main__':main()
