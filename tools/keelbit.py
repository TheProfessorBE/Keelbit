#!/usr/bin/env python3
"""USB provisioning and raw recording for Keelbit. No secrets on the command line."""
import argparse
from getpass import getpass
import ipaddress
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
    stop=time.monotonic()+timeout
    pending=b''
    while time.monotonic()<stop:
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


def rp_capture(dev,path,seconds):
    if path.exists():raise FileExistsError(path)
    # Retain bit samples only. The optional RSSI/FEI trace has its own tool.
    request(dev,'T1',b'XL1,')
    buf=bytearray()
    expect=None
    try:
        for record in line(dev,seconds+5):
            if not record.startswith(b'T,'):continue
            _,num,payload=record.split(b',')
            offset=int(num)
            block=bytes.fromhex(payload.decode())
            if len(block)!=192 or (expect is not None and expect!=offset):
                raise ValueError('Missing or damaged trace data')
            expect=offset+24
            buf.extend(b''.join(block[j:j+4] for j in range(0,192,8)))
            if len(buf)>=seconds*9600:break
    finally:
        status=request(dev,'T0',b'XL1,')
    stats=dict(field.split('=',1) for field in status.decode().split(',')[1:])
    if len(buf)!=seconds*9600 or int(stats['gaps']):raise ValueError('Discontinuous recording discarded')
    with path.open('xb') as f:f.write(buf)
    print(len(buf)*8,'samples',path)


def main():
    import serial
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',required=True,help='USB serial port, e.g. COM7 or /dev/ttyACM0')
    sub=p.add_subparsers(dest='operation',required=True)
    for name in ('status','forget','save','listen'):sub.add_parser(name)
    wifi=sub.add_parser('wifi')
    wifi.add_argument('ssid');wifi.add_argument('destination')
    wifi.add_argument('--udp-port',default=10110,type=int)
    auto=sub.add_parser('auto');auto.add_argument('channel',choices='AB')
    tune=sub.add_parser('tune');tune.add_argument('channel',choices='AB')
    tune.add_argument('offset',type=int);tune.add_argument('--bw',type=int,choices=[10,12,16,21],default=10)
    rec=sub.add_parser('record')
    rec.add_argument('path',type=Path);rec.add_argument('--seconds',default=10,type=int)
    args=p.parse_args()
    action=args.operation
    if action=='record' and not 1<=args.seconds<=300:p.error('Choose 1..300 seconds')
    if action=='tune' and abs(args.offset)>8000:p.error('Limit is ±8000 Hz')
    with serial.Serial(args.port,115200,timeout=.55,write_timeout=2) as dev:
        time.sleep(.35)
        status=request(dev,'STATUS',(b'KB1 ',b'XL1,'))
        rp=status.startswith(b'XL1,')
        if rp and action in ('wifi','forget','save'):p.error('This command requires an ESP32-C3')
        if action=='status':print(status.decode());return
        if action=='listen':
            try:
                while True:
                    for raw in line(dev):
                        if raw.startswith(b'!AIVDM,'):print(raw.decode(),flush=True)
            except KeyboardInterrupt:return
        if action=='record':
            (rp_capture if rp else capture)(dev,args.path,args.seconds)
            return
        if action=='wifi':
            cmd=network(args.ssid,getpass('Wi-Fi password: '),args.destination,args.udp_port)
        elif action=='auto':cmd='AUTO '+args.channel
        elif action=='tune':cmd=f'TUNE {args.channel} {args.offset} {args.bw}'
        else:cmd=action.upper()
        print(request(dev,cmd,b'XL1,' if rp else b'OK ').decode())


if __name__=='__main__':main()
