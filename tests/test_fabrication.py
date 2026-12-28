"""Regression checks against the actual distribution files, no CAD install needed."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import fabricate
import check_pair


class TestFabrication(unittest.TestCase):
    def test_order_package(self):
        fabricate.verify()
        fabricate.verify(b1=True)

    def test_pair_options(self):
        for hand in (False,True):
            check_pair.check_pair(hand)

    def test_b1_receive_switch_and_antenna(self):
        with ZipFile(fabricate.B1_ARCHIVE) as z:
            top = z.read("Keelbit-B1-F_Cu.gtl").decode()
        for pin in ("6,RXEN", "7,TXEN", "21,ANT", "13,DIO1", "14,BUSY"):
            with self.assertRaises(ValueError):
                fabricate.check_copper(top.replace("TO.P,U2,"+pin,"TO.P,U2,81,TEST"),True)

    def test_swapped_antenna_detected(self):
        with ZipFile(fabricate.ARCHIVE) as z:
            top = z.read('Keelbit-F_Cu.gtl').decode()
        with self.assertRaisesRegex(ValueError, 'VHF'):
            fabricate.check_copper(top.replace('TO.P,U2,16,ANT', 'TO.P,U2,17,ANT'))

    def test_rf_width_detected(self):
        with ZipFile(fabricate.ARCHIVE) as z:
            top = z.read('Keelbit-F_Cu.gtl').decode()
        with self.assertRaisesRegex(ValueError, 'RF track'):
            fabricate.check_copper(top.replace('C,1.300000*%', 'C,0.250000*%'))

    def test_prints(self):
        # STL in print orientation, with matching opposite edges and positive volume.
        self.check_prints(ROOT / 'enclosure', ('base','lid-sma','lid-wire'))
        self.check_prints(ROOT / 'enclosure' / 'B1', ('lid-sma','lid-wire'))

    def check_prints(self, case, parts):
        spec = json.loads((case/'dimensions.json').read_text())
        for part in parts:
            with self.subTest(part=part):
                data = (case/(part+'.stl')).read_bytes()
                n, = struct.unpack_from('<I', data, 80)
                self.assertEqual(len(data), 84+50*n)
                edges = Counter()
                vol6 = 0.0
                for tri in struct.iter_unpack('<12fH', data[84:]):
                    a, b, c = tri[3:6], tri[6:9], tri[9:12]
                    edges.update([(a,b),(b,c),(c,a)])
                    vol6 += sum(a[i]*(b[(i+1)%3]*c[(i+2)%3] - b[(i+2)%3]*c[(i+1)%3]) for i in range(3))
                self.assertTrue(all(u != v and k == 1 and edges[v,u] == 1 for (u,v),k in edges.items()))
                self.assertAlmostEqual(vol6/6, spec[part]['volume_mm3'], delta=0.11)
                for i, size in enumerate((62.7,40.7,{'base':14.4, 'lid-sma':15.02, 'lid-wire':8.62}[part])):
                    self.assertAlmostEqual(min(a[i] for a,b in edges), 0, places=4)
                    self.assertAlmostEqual(max(a[i] for a,b in edges), size, places=4)


if __name__ == '__main__':
    unittest.main()
