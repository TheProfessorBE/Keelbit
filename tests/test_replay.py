"""Replay local DIO2 levels with controlled duty-cycle distortion. No station data."""
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

from test_firmware import ROOT, build, pack, parse_lines, samples


def narrow_lows(body, corrupt=False):
    # The low level survives for four out of eight samples. Its position
    # alternates so that no single phase can recover the complete frame.
    masks = ('00111100', '11100001', '00011110')
    for i, bit in enumerate(samples(body, corrupt)):
        yield bit or int(masks[(i // 8) % 3][i % 8])


class TestReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name)
        cls.exe = build(cls.path / ('replay.exe' if os.name == 'nt' else 'replay'),
                        ROOT / 'tools' / 'replay.cpp')
        cls.fifo = build(cls.path / ('fifo.exe' if os.name == 'nt' else 'fifo'),
                         ROOT / 'tools' / 'fifo_model.cpp')
        cls.native = build(cls.path / ('native.exe' if os.name == 'nt' else 'native'))
        cls.body = bytes([4, 1, 2, 3, 4]) + bytes(range(16))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def replay(self, data, *args, channel='A', trace=False):
        path = self.path / ('test.xlraw' if trace else 'test.raw')
        if trace:
            # Telemetry may contain apparent transitions. Skip all four bytes.
            data = bytes(data) + bytes(-len(data) % 4)
            data = b''.join(data[i:i+4] + b'\xaa\x55\xfe\xff'
                            for i in range(0, len(data), 4))
        path.write_bytes(data)
        return subprocess.run([self.exe, path, channel, *args], text=True,
                              capture_output=True, check=True)

    def test_bias_and_repeated_frames(self):
        distorted = list(narrow_lows(self.body))
        levels = []
        for phase in range(8):
            levels += [0] * (110 + phase)
            levels += [bit ^ (phase % 2) for bit in distorted]
        data = pack(levels + [0] * 80)
        self.assertEqual(self.replay(data).stdout, '')
        for trace in (False, True):
            run = self.replay(data, '--enhanced', channel='B', trace=trace)
            self.assertEqual(parse_lines(run.stdout, 'B'), [self.body] * 8)
            self.assertIn('0 baseline, 8 extra, 8 total messages', run.stderr)

    def test_embedded_matches_scalar(self):
        distorted = list(narrow_lows(self.body))
        levels = [0]*200
        for phase in range(8):
            levels += [1]*(51+phase) + [bit^(phase%2) for bit in distorted] + [0]*101
            levels += list(samples(self.body, phase%2 == 0)) + [0]*150
        data = pack(levels)
        expected = self.replay(data, '--enhanced').stdout
        self.assertEqual(parse_lines(expected, 'A'), [self.body]*12)
        raw = self.path / 'test.raw'
        self.assertEqual(subprocess.check_output([self.native,raw,'A'],text=True), expected)
        table = bytes(int(f'{n:08b}'[::-1],2) for n in range(256))
        words = data.translate(table)
        words[::2],words[1::2] = words[1::2],words[::2]
        raw.write_bytes(words)
        self.assertEqual(subprocess.check_output([self.native,raw,'A','i2s'],text=True),expected)

    def test_packet_mode(self):
        wave = list(samples(self.body))
        levels = [0]*512 + wave + [0]*700 + [1-b for b in wave] + [0]*700
        levels += list(samples(self.body,True)) + [0]*512
        levels += list(samples(bytes([20])+bytes(52))) + [0]*700
        data = pack(levels)
        data += bytes(-len(data)%4)
        trace = self.path / 'fifo.xlraw'
        trace.write_bytes(b''.join(data[i:i+4]+bytes([0xcc])*4 for i in range(0,len(data),4)))
        run = subprocess.run([self.fifo,trace,'--events'],check=True,text=True,capture_output=True)
        events = [row.split() for row in run.stdout.splitlines()]
        self.assertEqual({bytes.fromhex(r[2]) for r in events}, {self.body})
        for i in range(9):
            times = [int(t) for phase,t,d in events if int(phase)==i]
            self.assertEqual(len(times),2,(i,times))
            self.assertLess(times[0],times[1])
        for bad in (b'',bytes(17)):
            trace.write_bytes(bad)
            self.assertEqual(subprocess.run([self.fifo,trace],capture_output=True).returncode,2)

    def test_order_multipart_and_timing(self):
        multi = bytes([20]) + bytes(range(52))
        # Deliberately span a 32 KiB trace read boundary inside the first burst.
        levels = [1] * (4096 * 32 - 700)
        for packet in (samples(multi), narrow_lows(self.body), samples(self.body)):
            levels += list(packet) + [0] * 80
        data = pack(levels)
        base = self.replay(data, trace=True)
        self.assertEqual(parse_lines(base.stdout, 'A'), [multi, self.body])
        run = self.replay(data, '--enhanced', '--timed', trace=True)
        rows = [r.split('\t') for r in run.stdout.splitlines()]
        self.assertEqual([r[1] for r in rows], ['baseline', 'baseline', 'extra', 'baseline'])
        times = [int(r[0]) for r in rows]
        self.assertEqual(times, sorted(times))
        self.assertEqual(times[0], times[1])
        self.assertLess(times[1], times[2])
        self.assertLess(times[2], times[3])
        lines = '\n'.join(r[2] for r in rows)
        self.assertEqual(parse_lines(lines, 'A'), [multi, self.body, self.body])
        self.assertIn('2 baseline, 1 extra, 3 total messages', run.stderr)

    def test_noise_and_corrupt_fcs(self):
        noise = random.Random(705).randbytes(96_000)
        levels = [0] * 80 + list(narrow_lows(self.body, True)) + [0] * 80
        levels += list(samples(self.body, True)) + [1] * 80
        run = self.replay(pack(levels) + noise, '--enhanced')
        self.assertEqual(run.stdout, '')
        self.assertIn('0 total messages', run.stderr)

    def test_input_errors(self):
        bad = self.path / 'partial.xlraw'
        for content in (b'', bytes(17)):
            bad.write_bytes(content)
            run = subprocess.run([self.exe, bad, 'A'], capture_output=True)
            self.assertEqual(run.returncode, 2)
            self.assertFalse(run.stdout)
        for name, args in [('x.raw', ['C']), ('x.raw', ['A', '--guess']),
                           ('x.bin', ['A']), ('x.raw', ['B'])]:
            run = subprocess.run([self.exe, self.path / name, *args], capture_output=True)
            self.assertEqual(run.returncode, 2)
            self.assertFalse(run.stdout)


if __name__ == '__main__':
    unittest.main()
