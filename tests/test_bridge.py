import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from keelbit import bridge, sentence, rp_capture
from test_usb import FakePort


def nmea(text):
    data=text.encode('ascii')
    checksum=0
    for b in data:
        checksum^=b
    return b'!'+data+f'*{checksum:02X}'.encode()


class Port:
    def __init__(self, chunks):
        self.chunks=iter(chunks)

    def read_until(self,stop,size):
        try:
            return next(self.chunks)
        except StopIteration:
            raise KeyboardInterrupt


class TestBridge(unittest.TestCase):
    def test_sentences(self):
        for body in ['AIVDM,1,1,,A,10ww0,0','AIVDM,2,1,3,B,013,0','AIVDM,2,2,3,B,012003,2']:
            msg=nmea(body)
            self.assertEqual(sentence(msg),msg+b'\r\n')
            self.assertIsNone(sentence(msg+b'X'))
            self.assertIsNone(sentence(msg[:-1]+(b'A' if msg[-1]!=65 else b'B')))
        for body in ['AIVDM,1,1,,A,10Xw0,0','AIVDM,1,1,,X,012,0','AIVDM,2,1,3,A,0,2',
                     'AIVDM,2,3,7,A,010,0','AIVDM,2,1,,A,010,0','AIVDM,1,1,,A,100,6',
                     'AIVDM,1,1,,A,,0','AIVDM,1,1,,A,'+'0'*61+',0','AIVDM,1,1,,A,10\n0,0']:
            self.assertIsNone(sentence(nmea(body)))

    def test_local_datagrams(self):
        a,b = nmea('AIVDM,1,1,,A,1s432,0'), nmea('AIVDM,1,1,,B,1s435,0')
        fake = Port([b'XL1,good=0\n', a[:9], b'', a[9:]+b'\r\n', b'!bad\n',
                     b'KB1 wifi=off\n', b+b'\n'])
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as receiver:
            receiver.bind(('127.0.0.1',0))
            receiver.settimeout(.75)
            self.assertEqual(bridge(fake,receiver.getsockname()[1]),(2,1))
            for expected in [a,b]:
                data,addr=receiver.recvfrom(1024)
                self.assertEqual(addr[0],'127.0.0.1')
                self.assertEqual(data,expected+b'\r\n')

    def test_short_trace_stops_recorder(self):
        class CutPort(FakePort):
            def write(self,cmd):
                super().write(cmd)
                if cmd==b'T1\n':
                    self.replies=self.replies[:5]
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'test.raw'
            device=CutPort()
            with self.assertRaises(TimeoutError):rp_capture(device,out,1)
            self.assertFalse(device.recording)
            self.assertFalse(out.exists())

    def test_telemetry(self):
        class TracePort(FakePort):
            def write(self,cmd):
                super().write(cmd)
                if cmd==b'T1\n':
                    self.replies[0]=b'XL1,gaps=0,ch=A,hz=161978000,bw=10\n'
                    self.replies[11:11]=[nmea('AIVDM,2,1,2,A,1234,0')+b'\n',
                                         nmea('AIVDM,2,2,2,A,5678,2')+b'\n']
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'test.xlraw'
            sidecar=Path(str(out)+'.json')
            with self.assertRaises(ValueError):
                rp_capture(TracePort(True),out,1,True)
            self.assertFalse(out.exists() or sidecar.exists())
            rp_capture(TracePort(),out,1,True)
            self.assertEqual(out.stat().st_size,19200)
            metadata=json.loads(sidecar.read_text())
            self.assertEqual(metadata['frequency_hz'],161978000)
            self.assertEqual(metadata['report_ms'],[100])
            self.assertNotIn('AIVDM',sidecar.read_text())


if __name__=='__main__':
    unittest.main()
