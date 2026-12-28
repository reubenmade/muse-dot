import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../overlay/usr/local/lib/dot'))
import muselook as m
class T(unittest.TestCase):
    def ok(s, f): s.assertEqual(len(f), 12); s.assertTrue(all(len(c) == 3 and all(0 <= v <= 255 for v in c) for c in f), f)
    def test_all_in_range(s):
        for n in range(400):
            t = n / 50
            for f in (m.wake(t), m.thinking(t), m.ringing(t, False), m.ringing(t, True), *(p(t, l) for p in (m.listening, m.speaking) for l in (0, 0.3, 1, 1.5)), m.volume(min(1, n / 399))): s.ok(f)
    def test_call(s):
        v = m.Voice(); t = 100.0; seen = []
        def run(sec, mic, spk):
            nonlocal t
            for _ in range(int(sec * 25)): t += 0.04; v.hear('level %d %d' % (mic, spk), t); f = v.leds(t); s.ok(f); seen.append(v.state) if not seen or seen[-1] != v.state else None
            return f
        s.assertIsNone(v.leds(t)); v.hear('wake', t); s.ok(v.leds(t + 0.01))
        f = run(2, 50, 0); s.assertTrue(all(c[2] > c[0] > c[1] for c in f))         # violet at rest
        f = run(1, 3000, 0); s.assertTrue(all(c[1] > c[0] for c in f[:4]))           # blue with a voice
        v.hear('working', t); run(1, 50, 0); f = run(1, 50, 6000); s.assertTrue(f[0][1] > f[0][2]); v.hear('waiting', t); run(2, 50, 0)  # mint when loud
        s.assertEqual(seen, ['listening', 'thinking', 'speaking', 'thinking', 'listening'][:3] + seen[3:]); s.assertEqual(seen[-1], 'listening')
        v.on = False; a = v.leds(t); b = v.leds(t + 0.3); s.assertGreater(sum(map(sum, a)), sum(map(sum, b))); s.assertTrue(v.moving(t + 0.3)); s.assertIsNone(v.leds(t + 0.7)); s.assertFalse(v.moving(t + 0.7))
    def test_voice_program_dies(s): v = m.Voice(); v.hear('wake', 5); v.leds(5.1); v.leds(8.2); s.assertFalse(v.on)
    def test_muted_alarm_shows_red(s): s.assertIn(m.RED, m.ringing(0.8, True)); s.assertNotIn(m.RED, m.ringing(0.8, False))
if __name__ == '__main__': unittest.main()
