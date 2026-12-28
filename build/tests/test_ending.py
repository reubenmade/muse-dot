"""The Dot's own hang-up rules, against the real VoiceCall class with a stand-in connection."""
import asyncio, os, socket, sys, tempfile, time, types, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../overlay/opt/muse'))
import dot_voice
class Rules(unittest.TestCase):
    def setUp(s): s.t = 100.0; s.e = dot_voice.Ending(); s.e.now = lambda: s.t; s.e.reset(); s.c = types.SimpleNamespace(_working=False, ready=types.SimpleNamespace(is_set=lambda: True))
    def at(s, t): s.t = t; return s.e.reason(s.c)
    def muse(s, t): s.t = t; s.e.played(3000)
    def talk(s, t): s.t = t; s.e.heard()
    def quick(s, t): s.t = t; s.e.quick, s.e.asked = t, False
    def test_answer(s): s.talk(101); s.muse(110); s.e.played(20); s.assertIsNone(s.at(115.9)); s.assertEqual(s.at(116.1), 'reply_done')
    def test_long_first_request(s): s.talk(101); s.assertIsNone(s.at(140)); s.assertEqual(s.at(146), 'reply_done')
    def test_quick(s): s.quick(104); s.muse(106); s.assertIsNone(s.at(108.4)); s.assertEqual(s.at(108.6), 'quick_done')
    def test_quick_without_reply(s): s.muse(103); s.quick(104); s.assertIsNone(s.at(107.9)); s.assertEqual(s.at(108.1), 'quick_done')
    def test_question(s): s.muse(110); s.e.words('Which one? '); s.assertIsNone(s.at(119.9)); s.assertEqual(s.at(120.1), 'reply_done')
    def test_follow_up(s): s.muse(110); s.talk(115); s.assertIsNone(s.at(120)); s.c._working = True; s.assertIsNone(s.at(140)); s.muse(141); s.c._working = False; s.assertIsNone(s.at(146)); s.assertEqual(s.at(147.1), 'reply_done')
    def test_noisy_room(s):
        s.muse(110)
        for t in range(111, 130): s.talk(t); s.assertIsNone(s.at(t + 0.5))
        s.assertEqual(s.at(130.1), 'reply_done')
    def test_noise_does_not_undo_quick(s): s.quick(104); s.muse(106); s.talk(107); s.assertIsNone(s.at(112.9)); s.assertEqual(s.at(113.1), 'reply_done')
    def test_nobody(s): s.assertIsNone(s.at(107.9)); s.assertEqual(s.at(108.1), 'nobody_spoke'); s.talk(108); s.assertIsNone(s.at(130))
    def test_called(s):
        for t, want in (('Hey Muse, set a timer', 'name'), ('Hey, Muse.', 'name'), ('hey moose what time is it', 'name'), ('Hey, what time is it?', 'hey'), ('so I said to him', 'neither'), ('they were on the news', 'neither'), ('What about the museum', 'neither')): s.assertEqual(dot_voice.called(t), want, t)
    def test_check(s):
        s.talk(101); s.e.transcript('and then we went home'); s.assertIsNone(s.at(103))
        with mock.patch.object(dot_voice, 'CHECK', True):
            s.assertEqual(s.at(103), 'not_called'); s.muse(104); s.assertIsNone(s.at(105))
            s.e.reset(); s.talk(106); s.e.transcript('Hey Muse stop'); s.e.transcript('no name here'); s.assertIsNone(s.at(107))
    def test_scores(s):
        out = []; m = dot_voice.Scores(out.append)
        for p in [0] * 9 + [.2] * 6 + [0] * 9 + [.05] * 9 + [.9] * 3: m.add(p)
        m.woke(); s.assertEqual(out, ['almost woke, score 0.20', 'woke, score 0.56'])
    def test_stuck(s): s.muse(110); s.c._working = True; s.assertIsNone(s.at(154)); s.assertEqual(s.at(155.1), 'stuck')
    def test_hangup(s): s.c._working = True; s.e.hangup = True; s.assertEqual(s.at(100), 'hung_up'); s.e.reset(); s.assertIsNone(s.at(100))
class Wired(unittest.TestCase):
    """install() on the real classes: a button press ends run() and still sends end-call."""
    def test_all(s):
        with tempfile.TemporaryDirectory() as d:
            dot_voice.CALL = d + '/call.sock'
            sd = types.ModuleType('sounddevice'); sys.modules['sounddevice'] = sd; end = dot_voice.install()
            from musegadget import voice_call
            sent = []; out = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            class Stream:
                def __init__(self): self.q = asyncio.Queue()
                async def send_body(self, data, check=None): sent.append(data)
                async def wait_response(self): pass
                async def half_close(self): self.q.put_nowait(None)
                async def aclose(self): pass
                def __aiter__(self): return self
                async def __anext__(self):
                    x = await self.q.get()
                    if x is None: raise StopAsyncIteration
                    return x
            class Session:
                async def stream_request(self, *a, **k): self.s = Stream(); return self.s
                async def request(self, m, path, *a, **k): sent.append(path); return {'ok': True, 'response': {'ok': True, 'result': {'ok': True}}}
            class Out:
                def write(self, b): pass
                def flush(self): return 0
            async def quiet():
                while True: await asyncio.sleep(0.02); yield b'\0' * 1920
            async def go(msgs):
                call = voice_call.VoiceCall(Session(), device_id='x', idle_timeout=20)
                call.ready.set()
                async def press():
                    for wait, m in msgs: await asyncio.sleep(wait); out.sendto(m, dot_voice.CALL)
                p = asyncio.ensure_future(press()); t = time.monotonic()
                r = await asyncio.wait_for(call.run(quiet(), Out(), realtime_input=True), 9); await p
                return r, time.monotonic() - t
            r, t = asyncio.run(go([(0.3, b'hangup')])); s.assertEqual(r, 'hung_up'); s.assertLess(t, 0.8); s.assertIn('/voice/end-call', sent)
            s.assertIn('/voice/end-call', sent); sent.clear(); end.reset(); dot_voice.NOBODY = 1.0
            r, t = asyncio.run(go([(2.0, b'x')])); s.assertEqual(r, 'nobody_spoke'); s.assertIn('/voice/end-call', sent)
            sys.modules['dot_voice'] = dot_voice
if __name__ == '__main__': unittest.main()
