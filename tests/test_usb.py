import sys
import unittest
from pathlib import Path
import tempfile
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from keelbit import network,capture,rp_capture

class FakePort:
    def __init__(self,lost=False):
        self.data=bytes(range(96))*100
        self.lost=lost
        self.replies=[]
        self.recording=False
        self.trace=bytearray()
    def write(self,cmd):
        if cmd.startswith(b'RAW'):
            self.replies=[b'RAW1 9600 76800 A 3000 10\n',b'\n',f'END 9600 {zlib.crc32(self.data):08X} {int(self.lost)}\n'.encode()]
        elif cmd==b'T1\n':
            self.recording=True
            self.replies=[b'XL1,gaps=0\n']
            d=b''.join(self.data[j:j+4]+bytes(4) for j in range(0,96,4))
            self.replies+=[f'T,{i*24+(self.lost and i==5)},{d.hex()}\n'.encode() for i in range(100)]
        elif cmd==b'T0\n':
            self.recording=False
            self.replies=[b'XL1,gaps=0\n']
    def read_until(self,stop,size):return self.replies.pop(0)
    @property
    def in_waiting(self):
        if not self.trace and self.replies:
            self.trace.extend(b''.join(self.replies))
            self.replies.clear()
        # Exercise multiple lines per read and arbitrary split locations.
        return min(839,len(self.trace))
    def read(self,n):
        if self.recording:
            out=bytes(self.trace[:n])
            del self.trace[:n]
            return out
        out=self.data[:n];self.data=self.data[n:]
        return out

class TestLink(unittest.TestCase):
    def test_setup(self):
        self.assertEqual(network("lab","test1234","192.0.2.1",10110),"NET 6c6162 7465737431323334 192.0.2.1 10110")
        for host in ['bad','0.0.0.0','127.0.0.1','255.255.255.255']:
            with self.assertRaises(ValueError):network("lab","test1234",host,10110)
    def test_record(self):
        for f in [capture,rp_capture]:
            with tempfile.TemporaryDirectory() as td:
                p=Path(td)/'test.raw'
                with self.assertRaises(ValueError):f(FakePort(True),p,1)
                self.assertFalse(p.exists())
                f(FakePort(),p,1)
                self.assertEqual(p.read_bytes(),FakePort().data)
                with self.assertRaises(FileExistsError):f(FakePort(),p,1)
if __name__=='__main__':unittest.main()
