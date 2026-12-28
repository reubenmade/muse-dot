import os, struct, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../overlay/usr/local/lib/dot'))
import dottap as d
class T(unittest.TestCase):
    def run_(s, hits, vol=11, buttons=(), base=250):
        j = d.Judge(0); out = []
        for n in range(500):
            t = n * 0.02
            if any(abs(t - b) < 0.01 for b in buttons): j.button(t)
            j.feel(next((p for w, p in hits if abs(t - w) < 0.01), base), t, vol)
            if j.tapped(t): out.append(round(t, 2))
        return out
    def test_ring_alone(s): s.assertEqual(s.run_([]), []); s.assertEqual(s.run_([], vol=20, base=1200), []); s.assertEqual(s.run_([], vol=15, base=460), [])
    def test_tap(s):
        for v in (0, 11, 20): r = s.run_([(3, 2730)], v); s.assertEqual(len(r), 1); s.assertLess(r[0], 3.25)
    def test_start_ignored(s): s.assertEqual(s.run_([(0.2, 5000)]), [])
    def test_button_wins(s):
        s.assertEqual(s.run_([(3, 5000)], buttons=[3.08]), [])      # shake felt before the key
        s.assertEqual(s.run_([(3.2, 5000)], buttons=[3.0]), [])     # and after it
        s.assertEqual(len(s.run_([(4, 5000)], buttons=[3.0])), 1)
    def test_biggest(s):
        r = lambda x, y, z: struct.pack('<hhhxxq', x << 2, y << 2, z << 2, 1)
        s.assertEqual(d.biggest(r(5, -7000, 3) + r(1, 2, 300) + b'abc'), 7000); s.assertEqual(d.biggest(b''), 0)
    def test_no_sensor(s):
        d.DEV = '/nonexistent/'; said = []; t = d.Tap(lambda *a: said.append(a)); t.start(1); t.button(1); s.assertFalse(t.tapped(2)); t.stop(); s.assertEqual(len(said), 1)
if __name__ == '__main__': unittest.main()
