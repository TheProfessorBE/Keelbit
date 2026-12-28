"""Catch missing relative links, inconsistent statistics and broken PNGs."""
import csv
from pathlib import Path
import re
import struct
import unittest
from urllib.parse import unquote, urlsplit
import zlib

ROOT = Path(__file__).resolve().parents[1]


class TestDocs(unittest.TestCase):
    def test_links(self):
        for doc in (ROOT / 'README.md', ROOT / 'AGENTS.md', *ROOT.glob('*/README.md'), *ROOT.glob('*/*/README.md'), *ROOT.glob('docs/*.md')):
            for url in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
                link = urlsplit(url)
                if link.scheme:
                    self.assertEqual(link.scheme, 'https', url)
                    continue
                target = (doc.parent / unquote(link.path)).resolve() if link.path else doc
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(), (doc.name,url))
                if link.fragment:
                    if target.is_dir():
                        target = target / 'README.md'
                    headers = re.findall(r'^#+ (.+)$',target.read_text(encoding='utf-8'),re.M)
                    anchors = [re.sub(r'[^\w -]', '', s.lower()).replace(' ', '-') for s in headers]
                    self.assertIn(link.fragment, anchors, url)

    def test_figures(self):
        for stem in ('board','case-pair','case-exploded','reception','tuning','antennas',
                     'b1-board','b1-case-pair','b1-case-exploded'):
            with (ROOT/'docs'/(stem+'.png')).open('rb') as f:
                self.assertEqual(f.read(8), b'\x89PNG\r\n\x1a\n')
                while True:
                    n, kind = struct.unpack('>I4s', f.read(8))
                    data = f.read(n)
                    self.assertEqual(zlib.crc32(kind+data), int.from_bytes(f.read(4),'big'))
                    if kind == b'IHDR':
                        self.assertGreaterEqual(int.from_bytes(data[:4],'big'),1200)
                    if kind == b'IEND':
                        break

    def test_antennas(self):
        with (ROOT/'docs'/'antennas.csv').open(encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r['antenna'] for r in rows], ['wire_45cm', 'external_ais'])
        self.assertEqual([int(r['live_messages']) for r in rows], [80, 82])
        for r in rows:
            self.assertEqual(int(r['seconds']), 537)
            self.assertEqual(int(r['samples']), 537*76800)
            self.assertEqual(int(r['sample_gaps']), 0)
            self.assertEqual(r['live_messages'], r['replay_messages'])
            counts = ['vessel_positions', 'base_reports', 'static_binary']
            self.assertEqual(sum(int(r[k]) for k in counts), int(r['live_messages']))
            self.assertLessEqual(int(r['position_senders']), int(r['vessel_positions']))
            self.assertLessEqual(int(r['base_senders']), int(r['base_reports']))

    def test_measurements(self):
        with (ROOT/'docs'/'measurements.csv').open(encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f))
        for row in rows:
            self.assertEqual(int(row['seconds']) * 76800, int(row['samples']))
            self.assertEqual(row['live_messages'], row['replay_messages'])
            self.assertEqual(int(row['sample_gaps']), 0)
        self.assertEqual(sum(int(r['live_messages']) for r in rows),154)
        self.assertEqual(sum(int(r['samples']) for r in rows),110592000)
        with (ROOT/'docs'/'minutes.csv').open(encoding='utf-8', newline='') as f:
            minutes = list(csv.DictReader(f))
        self.assertEqual([int(r['minute']) for r in minutes], list(range(1,11)))
        for ch,percent in [('A',23.8),('B',14.0)]:
            paired, = [r for r in rows if r['run'] == ch+'_paired']
            self.assertEqual(paired['channel'], ch)
            count = int(paired['live_messages'])
            self.assertEqual(sum(int(r[ch+'_wire_messages']) for r in minutes), count)
            self.assertAlmostEqual(100*count/int(paired['ais_catcher_same_channel']),percent,places=1)


if __name__ == '__main__':
    unittest.main()
