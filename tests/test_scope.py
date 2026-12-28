"""Verify the offline viewer with a synthetic one-second capture."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from scope import RECORD, dataset, render


class TestScope(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.trace=Path(self.temp.name)/'synthetic.xlraw'
        self.meta=self.trace.with_suffix('.xlraw.json')
        self.meta.write_text(json.dumps(dict(
            format='xlraw-v1', record_bytes=8, sample_rate=76800, channel='A',
            seconds=1,frequency_hz=161978000,bandwidth=10,report_ms=[120],
            note='unused sensitive value </script>')),encoding='utf-8')
        self.idle=RECORD.pack(0,218,0,0)
        burst=RECORD.pack(0x0000ffff,170,49,0)
        self.trace.write_bytes(self.idle*240+burst*60+self.idle*2100)

    def test_burst(self):
        data=dataset(self.trace)
        self.assertEqual(len(data['windows']),1)
        w=data['windows'][0]
        self.assertTrue(w['near'])
        # The seven-word average includes one low word on each flank.
        self.assertEqual(w['peak'],-85)
        self.assertAlmostEqual(w['pct'],100*60*16/(62*32),places=1)
        self.assertEqual((w['s'],w['e']),(239,301))
        self.assertAlmostEqual(w['fe'],2991,delta=1)
        self.assertEqual(data['offset'],3000)
        self.assertIn('0000ffff',w['bits'])

    def test_empty_and_truncated(self):
        self.trace.write_bytes(self.idle*2400)
        self.assertTrue(dataset(self.trace)['windows'][0]['fallback'])
        self.trace.write_bytes(self.idle*2399)
        with self.assertRaises(ValueError):
            dataset(self.trace)

    def test_labels(self):
        path=self.trace.with_suffix('.capture.html')
        with self.assertRaises(ValueError):
            render([self.trace,self.trace],path,['Wire'])
        render([self.trace,self.trace],path,['Wire','SMA </script>'])
        text=path.read_text(encoding='utf-8')
        self.assertIn('"label":"Wire"',text)
        self.assertNotIn('SMA </script>',text)
        self.assertIn(r'SMA \u003c/script>',text)

    def test_local_output(self):
        path=self.trace.with_suffix('.capture.html')
        render([self.trace],path)
        text=path.read_text(encoding='utf-8')
        self.assertIn('default-src \'none\'',text)
        self.assertNotIn('unused sensitive value',text)
        self.assertNotIn('/*RECORDINGS*/',text)
        self.assertIn('"offset":3000',text)
        self.assertNotIn('https://',text)
        with self.assertRaises(FileExistsError):
            render([self.trace],path)
        with self.assertRaises(ValueError):
            render([self.trace],path.with_name('raw.html'))


if __name__=='__main__':
    unittest.main()
