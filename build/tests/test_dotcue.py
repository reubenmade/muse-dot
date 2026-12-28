import json, os, sys, tempfile, time, unittest
os.environ['TZ'] = 'NZST-12NZDT,M9.5.0,M4.1.0/3'; time.tzset()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../overlay/usr/local/lib/dot'))
import dotcue
from dotcue import Bad
def at(*a): return time.mktime(tuple(a) + (0,) * (6 - len(a)) + (0, 0, -1))
MON = at(2026, 12, 28, 15, 0)   # a Monday
class T(unittest.TestCase):
    def setUp(s): s.d = tempfile.TemporaryDirectory(); s.p = s.d.name + '/cue.json'; s.c = s.new('b1')
    def tearDown(s): s.d.cleanup()
    def new(s, boot): return dotcue.Cue(s.p, boot)
    def do(s, tool, m=0, w=MON, **a): return s.c.call(tool, a, m, w)
    def test_timer(s):
        s.do('timer.set', seconds=600, label='pasta'); s.c.tick(599.9, MON + 599.9); s.assertFalse(s.c.ringing)
        s.c.tick(600.1, MON + 600.1); s.assertEqual(s.c.alert(), 1); s.assertTrue(s.c.dismiss(MON + 601)); s.assertEqual((s.c.alert(), s.c.items), (0, []))
    def test_timer_ignores_clock_steps(s):
        s.do('timer.set', seconds=600); s.c.tick(10, MON + 9999); s.assertFalse(s.c.ringing); s.c.tick(601, MON - 9999); s.assertTrue(s.c.ringing)
    def test_timer_panel_restart(s):
        s.do('timer.set', seconds=600); s.c = s.new('b1'); s.c.tick(599, None); s.assertFalse(s.c.ringing); s.c.tick(601, None); s.assertTrue(s.c.ringing)
        s.c = s.new('b1'); s.c.tick(602, None); s.assertTrue(s.c.ringing)
    def test_timer_power_cut(s):
        s.do('timer.set', 1000, seconds=600); s.c = s.new('b2'); s.c.tick(5, None); s.assertFalse(s.c.ringing)
        s.c.tick(20, MON + 100); s.assertAlmostEqual(s.c.soonest(20, MON + 100)[0], 500); s.c.tick(521, MON + 601); s.assertTrue(s.c.ringing)
    def test_timer_cut_late(s):
        s.do('timer.set', seconds=60); s.c = s.new('b2'); s.c.tick(5, MON + 60 + 599); s.assertTrue(s.c.ringing)
    def test_timer_cut_missed(s):
        s.do('timer.set', seconds=60, label='egg'); s.c = s.new('b2'); s.c.tick(5, MON + 60 + 601); s.assertFalse(s.c.ringing)
        s.assertEqual(s.do('timer.list', 6, MON + 700)['missed'][0]['label'], 'egg'); s.assertIsNotNone(s.c.ring(1, MON)); s.assertTrue(s.c.dismiss(MON)); s.assertIsNone(s.c.ring(1, MON))
    def test_timer_before_clock(s):
        s.do('timer.set', 5, None, seconds=600); s.c.tick(50, MON); s.assertAlmostEqual(s.c.items[0]['due'], MON + 555)
        s.do('timer.set', 5, None, seconds=600)
        x = s.c.items[-1]; x['due'] = None; s.c.save(); s.c = s.new('b2'); s.c.tick(1, None); s.assertEqual(len(s.c.items), 1); s.assertEqual(len(s.c.missed), 1)
    def test_alarm_once(s):
        r = s.do('alarm.set', time='7:00'); s.assertEqual(r['set']['next'], 'Tue 29 Dec 07:00'); due = at(2026, 12, 29, 7)
        s.c.tick(9, due - 1); s.assertFalse(s.c.ringing); s.c.tick(10, due); s.assertEqual(s.c.alert(), 2); s.c.stop(due + 3); s.assertEqual(s.c.items, [])
        s.assertEqual(s.do('alarm.set', time='6:30pm')['set']['next'], 'Mon 28 Dec 18:30')
        s.assertEqual(s.do('alarm.set', time='15:00')['set']['next'], 'Tue 29 Dec 15:00')
    def test_alarm_repeat(s):
        s.do('alarm.set', time='07:00', days=['weekdays']); fri = at(2027, 1, 1, 7); s.c.items[0]['due'] = fri; s.c.tick(1, fri + 1)
        s.assertTrue(s.c.ringing); s.c.stop(fri + 5); s.assertEqual(s.c.items[0]['due'], at(2027, 1, 4, 7))
    def test_alarm_daylight_saving(s):
        for day in ((2027, 4, 3), (2027, 9, 25)):  # clocks change early the next morning
            w = at(*day, 12); due = dotcue.next_time('07:00', [], w); t = time.localtime(due); s.assertEqual((t.tm_hour, t.tm_min, t.tm_mday), (7, 0, day[2] + 1))
        s.assertEqual(dotcue.next_time('07:00', [], at(2027, 4, 3, 12)) - at(2027, 4, 3, 12), 20 * 3600)
        s.assertEqual(dotcue.next_time('07:00', [], at(2027, 9, 25, 12)) - at(2027, 9, 25, 12), 18 * 3600)
    def test_alarm_date(s):
        s.assertEqual(s.do('alarm.set', time='08:15', date='2027-02-03')['set']['next'], 'Wed 03 Feb 08:15')
        for a in ({'time': '08:00', 'date': '2026-12-01'}, {'time': '08:00', 'date': '2027-02-30'}, {'time': '08:00', 'date': '2027-02-03', 'days': ['mon']}):
            with s.assertRaises(Bad): s.do('alarm.set', **a)
    def test_alarm_power_cut(s):
        s.do('alarm.set', time='07:00', days='daily', label='up'); due = at(2026, 12, 29, 7)
        s.c = s.new('b2'); s.c.tick(5, None); s.assertFalse(s.c.ringing); s.c.tick(20, due + 120); s.assertTrue(s.c.ringing)
        s.c = s.new('b3'); s.c.tick(20, due + 3600); s.assertFalse(s.c.ringing); s.assertEqual(s.c.items[0]['due'], due + 86400); s.assertEqual(len(s.c.missed), 1)
    def test_give_up(s):
        s.do('alarm.set', time='07:00'); due = at(2026, 12, 29, 7); s.c.tick(0, due); s.c.tick(599, due + 599); s.assertTrue(s.c.ringing); s.c.tick(601, due + 601); s.assertFalse(s.c.ringing); s.assertEqual(len(s.c.missed), 1)
        s.c.tick(700, due + 90000); s.assertEqual(s.c.missed, [])
    def test_tap(s):
        due = at(2026, 12, 29, 7); s.assertEqual(s.c.tap(0, due - 60), 0)
        s.do('alarm.set', 0, due - 60, time='07:00'); s.do('timer.set', 0, due - 5, seconds=5); s.c.tick(5, due); s.assertEqual(len(s.c.ringing), 2)
        s.assertEqual(s.c.tap(6, due + 1), 2); s.assertFalse(s.c.ringing); s.assertEqual([x['kind'] for x in s.c.items], ['alarm']); s.assertTrue(s.c.items[0]['snoozed'])
    def test_snooze(s):
        s.do('alarm.set', time='07:00', days='daily'); due = at(2026, 12, 29, 7); s.c.tick(0, due); s.assertEqual(s.c.snooze(3, due + 3), 1); s.assertFalse(s.c.alert())
        s.c.tick(542, due + 542); s.assertFalse(s.c.ringing); s.c.tick(544, due + 544); s.assertTrue(s.c.ringing); s.c.stop(due + 545); s.assertEqual(s.c.items[0]['due'], due + 86400)
        s.do('timer.set', 1000, due + 1000, seconds=5); s.c.tick(1006, due + 1006); s.do('alert.snooze', 1006, due + 1006, minutes=3); s.assertAlmostEqual(s.c.soonest(1006, None)[0], 180)
        with s.assertRaises(Bad): s.do('alert.snooze', 1007, due + 1007)
    def test_choose(s):
        s.do('timer.set', seconds=600, label='pasta'); s.do('timer.set', seconds=900, label='bread')
        with s.assertRaisesRegex(Bad, 'pasta'): s.do('timer.cancel')
        s.assertEqual(s.do('timer.cancel', label='PASTA')['cancelled'][0]['label'], 'pasta'); s.do('timer.add', seconds=-300); s.assertAlmostEqual(s.c.soonest(0, None)[0], 600)
        with s.assertRaises(Bad): s.do('timer.add', seconds=-700)
        s.do('timer.set', seconds=9); s.assertEqual(len(s.do('timer.cancel', all=True)['cancelled']), 2)
        with s.assertRaises(Bad): s.do('timer.cancel')
    def test_cancel_only_the_ringing_one(s):
        s.do('timer.set', seconds=5); s.do('timer.set', seconds=900); s.c.tick(6, MON + 6); s.assertEqual(len(s.do('timer.cancel', 6, MON + 6)['cancelled']), 1); s.assertFalse(s.c.ringing)
    def test_bad(s):
        for tool, a in [('timer.set', {}), ('timer.set', {'seconds': 0}), ('timer.set', {'seconds': True}), ('timer.set', {'seconds': float('nan')}), ('timer.set', {'seconds': 1e9}), ('alarm.set', {'time': '25:00'}), ('alarm.set', {'time': '7'}),
                        ('alarm.set', {'time': '13pm'}), ('alarm.set', {'time': '7:00', 'days': ['noday']}), ('display.show', {'text': 'MAX'}), ('display.show', {'text': ' '}), ('display.show', {'text': '8' * 33}), ('display.show', {'text': '@x'}),
                        ('display.show', {'text': '1', 'ring': 'green wobble'}), ('display.queue', {'frames': []}), ('display.queue', {'frames': ['3']}), ('display.queue', {'frames': [{'text': '1', 'x': 1}]}), ('display.queue', {'frames': [{'text': '1', 'seconds': 80000}], 'repeat': 9}),
                        ('ring.set', {}), ('ring.set', {'color': 'plaid'}), ('ring.set', {'leds': ['red']}), ('display.brightness', {'day': 101}), ('nope', {})]:
            with s.subTest(tool=tool, a=a), s.assertRaises(Bad): s.do(tool, **a)
        with s.assertRaises(Bad): s.do('alarm.set', 0, None, time='07:00')
        s.assertEqual(s.c.items, [])
    def test_broken_file(s):
        for text in ('', '{', '[]', '{"items":[{"kind":"alarm","id":1}],"missed":[],"seq":1}'):
            open(s.p, 'w').write(text); c = s.new('b1'); s.assertEqual(c.items, []); c.call('timer.set', {'seconds': 5}, 0, MON); s.assertEqual(len(s.new('b1').items), 1)
    def test_disk_full_still_rings(s):
        s.do('timer.set', seconds=5); s.c.path = '/nonexistent/x'; s.c.tick(6, MON + 6); s.assertTrue(s.c.ringing)
    def read(s, m, w=MON):
        inv = {''.join(sorted(v)): k for k, v in reversed(list(dotcue.SEG.items()))}; d, colon = s.c.digits(m, w)
        return ''.join(inv[''.join(sorted(x))] for x in d) + (':' if colon else '')
    def test_display(s):
        s.assertEqual(s.read(0), '1500:'); s.assertEqual(s.read(0, None), '----:')
        s.do('display.queue', frames=[{'text': '@time'}, {'text': '18°C', 'ring': 'green'}, {'text': '9:30'}, {'text': '3', 'seconds': 2}, {'text': 'HELLO'}])
        seen = []
        for t in range(0, 300): 
            m = t / 10; s.c.tick(m, MON + m); r = s.read(m, MON); seen += [r] if not seen or seen[-1] != r else []
        s.assertEqual(seen[:4], ['1500:', '18°C', ' 930:', '   3']); s.assertIn('hELL', [x.replace('H', 'h') for x in seen]); s.assertEqual(seen[-1], '1500:'); s.assertIsNone(s.c.queue)
        s.do('timer.set', 100, seconds=600); s.assertEqual(s.read(100), '1000:'); s.assertEqual(s.read(160.5), ' 900:'); s.do('display.show', 101, text='7', seconds=99999 // 2); s.assertEqual(s.read(102), '   7'); s.assertEqual(s.read(641), '  59:'.replace('  59', ' 059'))
        s.c.tick(701, MON); s.assertEqual(s.read(701), ' 000:'); s.assertEqual(s.read(701.7), '    '); s.c.dismiss(MON); s.assertEqual(s.read(702), '   7'); s.c.dismiss(MON); s.assertEqual(s.read(702), '1500:')
        s.do('timer.set', 1000, seconds=5400); s.assertEqual(s.read(1000), '1500:')
    def test_ring(s):
        for e in dotcue.EFFECTS:
            s.do('ring.set', color='#ff8800', effect=e, seconds=4)
            for m in (0, 1.3, 3.9): v = s.c.ring(m, MON); s.assertEqual(len(v), 12); s.assertTrue(all(0 <= x <= 255 for l in v for x in l))
        s.c.tick(4.1, MON); s.assertIsNone(s.c.ring(4.1, MON)); s.do('ring.set', leds=['red'] * 6 + ['blue'] * 6); s.assertGreater(s.c.ring(0, MON)[0][0], s.c.ring(0, at(2026, 12, 28, 23))[0][0])
    def test_night(s):
        s.assertEqual([s.c.bright(at(2026, 12, 28, h)) for h in (6, 7, 21, 22, 23)], [12, 50, 50, 12, 12]); s.do('display.brightness', night=5, night_from='9pm'); s.assertEqual(s.new('b1').bright(at(2026, 12, 28, 21)), 5)
    def test_limit(s):
        for i in range(dotcue.MAX_ITEMS): s.do('timer.set', seconds=99)
        with s.assertRaises(Bad): s.do('timer.set', seconds=99)
    def test_descriptions(s):
        d = os.path.join(os.path.dirname(__file__), '../overlay/etc/musegadget/commands.d'); s.assertEqual({f[:-5] for f in os.listdir(d)}, set(dotcue.TOOLS) | {'sound.tune'})  # the panel answers that one
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../overlay/opt/muse')); from pathlib import Path; from musegadget import commands
        s.assertEqual(len(commands.load(Path(d))), len(dotcue.TOOLS) + 1)
class Sound(unittest.TestCase):
    def test_change(s):
        flat = dotcue.sound_state('/nonexistent'); s.assertEqual(flat, {'tuning': True, 'bass': -1, 'mid': 0, 'treble': 0})
        n = dotcue.sound_change(flat, {'bass': 3, 'tuning': False}); s.assertEqual((n['bass'], n['treble'], n['tuning'], flat['bass']), (3, 0, False, -1))
        for bad in ({'bass': 7}, {'treble': 'x'}, {'tuning': 1}, {'mid': float('nan')}): s.assertRaises(dotcue.Bad, dotcue.sound_change, flat, bad)

if __name__ == '__main__': unittest.main()
