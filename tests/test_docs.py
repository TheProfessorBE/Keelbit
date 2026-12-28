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
        for doc in (ROOT / 'README.md', *ROOT.glob('*/README.md'), *ROOT.glob('docs/*.md')):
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
        for stem in ('board','case-pair','case-exploded','reception','tuning'):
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

    def test_measurements(self):
        with (ROOT/'docs'/'measurements.csv').open(encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f))
        for row in rows:
            self.assertEqual(int(row['seconds']) * 76800, int(row['samples']))
            self.assertEqual(row['live_messages'], row['replay_messages'])
            self.assertEqual(int(row['sample_gaps']), 0)
        self.assertEqual(sum(int(r['live_messages']) for r in rows),109)
        self.assertEqual(sum(int(r['samples']) for r in rows),64512000)
        paired, = [r for r in rows if r['run'] == 'A_paired']
        self.assertEqual(paired['channel'], 'A')
        self.assertAlmostEqual(100*int(paired['live_messages'])/int(paired['ais_catcher_same_channel']),23.8,places=1)


if __name__ == '__main__':
    unittest.main()
