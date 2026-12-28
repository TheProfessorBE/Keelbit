"""Exercise the firmware headers with synthetic data. Standard library only."""
import functools
import operator
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
def build(path):
    src=ROOT/'tests/native.cpp'
    if os.environ.get('CXX') or shutil.which('g++') or shutil.which('clang++'):
        cxx=os.environ.get('CXX') or shutil.which('g++') or shutil.which('clang++')
        cmd=[cxx,'-std=c++17','-Wall','-Wextra','-O2',str(src),'-o',str(path)]
    else:
        cmd=['cl','/nologo','/std:c++17','/W4','/O2','/EHsc','/D_CRT_SECURE_NO_WARNINGS',str(src),'/Fe'+str(path)]
    subprocess.run(cmd,cwd=path.parent,check=True)
    return path

def fcs(data):
    v=65535
    for b in data:
        for i in range(8):
            v=(v>>1)^(0x8408 if (v^(b>>i))&1 else 0)
    return (v^65535).to_bytes(2,'little')
def samples(body,bad=False):
    bits=[0,1]*12+[0,1,1,1,1,1,1,0]
    ones=0
    for byte in body+fcs(body):
        for j in range(8):
            v=(byte>>j)&1
            bits.append(v)
            ones=(ones+1) if v else 0
            if ones==5:bits.append(0);ones=0
    if bad:bits[64]^=1
    bits.extend([0,1,1,1,1,1,1,0])
    x=0
    for b in bits:
        x^=1-b
        yield from [x]*8
def pack(bits):
    data=bytearray((len(bits)+7)//8)
    for i,b in enumerate(bits):
        data[i//8]|=(b&1)<<(i%8)
    if len(data)%2:data.append(0)
    return data
def parse_lines(lines,ch):
    frames=[]
    buf=''
    for raw in lines.splitlines():
        content,cs=raw[1:].split('*')
        assert len(raw)<=80 and raw.startswith('!AIVDM,')
        assert int(cs,16)==functools.reduce(operator.xor,content.encode(),0)
        _,total,index,seq,chan,payload,fill=content.split(',')
        assert chan==ch
        if index=='1':assert not buf
        if int(total)>1:assert seq.isdigit()
        for c in payload:
            n=ord(c)-48
            buf+=format(n if n<40 else n-8,'06b')
        if total==index:
            if int(fill):buf=buf[:-int(fill)]
            assert len(buf)%8==0
            frames.append(int(buf,2).to_bytes(len(buf)//8,'big'))
            buf=''
    assert not buf
    return frames

class TestRadio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.tmp.name)
        cls.exe=build(cls.path/('native.exe' if os.name=='nt' else 'native'))
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def test_driver(self):
        r=subprocess.check_output([self.exe],text=True)
        self.assertIn('PASS',r)
    def test_samples(self):
        rng=random.Random(44)
        x=[];expected=[]
        for i in range(72):
            body=bytes([4 if i%4 else 20])+rng.randbytes(20 if i%4 else 52)
            if i%5==1:body=body[:6]+b'\xff'*8+body[14:]
            bad=i%6==0
            y=list(samples(body,bad))
            if i%3==0:y[85]^=1
            x+=([0]*(40+i%8))+[v^(i%2) for v in y]
            if not bad:expected.append(body)
        x+=[0]*5000+[1]*5000
        packed=pack(x)+rng.randbytes(96000)
        data=self.path/'demo.raw'
        data.write_bytes(packed)
        a=subprocess.check_output([self.exe,data,'A'],text=True)
        self.assertEqual(parse_lines(a,'A'),expected)
        # Reproduce ESP32-C3 little-endian DMA, first sample in bit 15.
        data.write_bytes(b''.join(int(f'{int.from_bytes(packed[i:i+2],"little"):016b}'[::-1],2).to_bytes(2,'little') for i in range(0,len(packed),2)))
        b=subprocess.check_output([self.exe,data,'B','i2s'],text=True)
        self.assertEqual(parse_lines(b,'B'),expected)
        self.assertEqual(len(expected),60)
if __name__=='__main__':unittest.main()
