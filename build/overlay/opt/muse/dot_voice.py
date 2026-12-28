"""musegadget with the Dot's ring told what a voice call is doing. States and levels only, never words."""
import array, asyncio, math, os, socket, sys, time
SOCK = '/run/dot-ring.sock'
_s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM); _s.setblocking(False)

def tell(text):
    try: _s.sendto(text.encode(), SOCK)
    except OSError: pass  # no panel running: voice carries on
def level(pcm):
    a = array.array('h', bytes(pcm))[::4]
    return int(math.sqrt(sum(v * v for v in a) / max(1, len(a))))

CALL = '/run/dot/call.sock'   # the panel says "hangup" (Action button) or "quick" (a simple tool just worked)
# Seconds after Muse last made a sound. Room noise and other people's talk count as speech to Muse, so they
# may stretch a call only up to MOST; otherwise a television could hold one open for ever.
QUICK, QUIET, ASKED = 2.5, 6.0, 10.0   # after a simple tool; after any other reply; after a question
MORE, MOST = 6.0, 20.0                 # from the start of the last speech heard; the limit on that
FIRST, WORKING = 45.0, 45.0            # before Muse's first reply; while it says it is working

NOTED = ('input_audio_buffer.speech_started', 'input_audio_buffer.speech_stopped', 'response.created', 'response.done', 'hatch.voice.turn_started', 'hatch.voice.turn_settled', 'hatch.voice.input_suppressed')

class Ending:
    """Decides when the Dot itself ends a call."""
    def __init__(self, sock=None): self.sock, self.now = sock, time.monotonic; self.reset()
    def reset(self):
        self.read(); self.hangup, self.quick, self.asked = False, None, False
        self.start, self.sound, self.speech = self.now(), None, None
    def read(self):
        while self.sock:
            try: m = self.sock.recv(32)
            except OSError: return
            if m == b'hangup': self.hangup = True
            elif m == b'quick': self.quick, self.asked = self.now(), False
    def played(self, level):                                 # Muse is audible
        if level > 150: self.sound = self.now()
    def heard(self): self.speech = self.now()                # someone, or something, started talking
    def words(self, text): self.asked = text.rstrip().endswith('?')
    def reason(self, call):
        self.read(); now = self.now()
        if self.hangup: return 'hung_up'
        base = max(self.start, self.sound or 0, self.quick + 1.5 if self.quick else 0)  # the tool's reply may not have started yet
        gap = now - base
        if call._working: return 'stuck' if gap >= WORKING else None
        talk = self.speech is not None and self.speech > base
        if self.sound is None and self.quick is None: limit = FIRST   # the wake word's own checks cover silence here
        else:
            limit = ASKED if self.asked else QUICK if self.quick else QUIET
            if talk: limit = max(limit, min(MOST, self.speech - base + MORE))
        if gap < limit: return None
        return 'quick_done' if self.quick and not talk else 'reply_done'

def install():
    import sounddevice
    from musegadget import voice_call, wakeword_input
    wait = wakeword_input.WakeWordInput.wait
    if os.path.exists(CALL): os.unlink(CALL)
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM); sock.bind(CALL); os.chmod(CALL, 0o600); sock.setblocking(False)
    end = Ending(sock)
    def on_block(mic, out):
        a, b = level(mic), level(out); end.played(b); tell('level %d %d' % (a, b))
    sounddevice.on_block = on_block
    def note(what): print('%s %5.1f %s' % (time.strftime('%H:%M:%S'), time.monotonic() - end.start, what), flush=True)  # event names only
    async def told_wait(self):
        woke = await wait(self)
        if woke: end.reset(); tell('wake')
        return woke
    wakeword_input.WakeWordInput.wait = told_wait
    init, run = voice_call.VoiceCall.__init__, voice_call.VoiceCall.run
    def event(e):
        if isinstance(e, voice_call.Working): tell('working' if e.working else 'waiting'); note('working' if e.working else 'not working')
        elif isinstance(e, voice_call.TranscriptDone): end.words(e.text)
    records, watchdog = voice_call.read_ndjson, voice_call.VoiceCall._watchdog
    async def told_records(stream):
        async for r in records(stream):
            kind = r.get('type')
            if kind == 'input_audio_buffer.speech_started': end.heard()
            if kind in NOTED: note(kind)
            yield r
    async def told_watchdog(self):
        base = asyncio.ensure_future(watchdog(self))
        try:
            while not base.done():
                why = end.reason(self)
                if why: note(why); self.reason = why; return
                await asyncio.wait([base], timeout=0.1)
            return base.result()
        finally: base.cancel()
    voice_call.read_ndjson, voice_call.VoiceCall._watchdog = told_records, told_watchdog
    def told_init(self, *a, **k):
        k.setdefault('on_event', event); init(self, *a, **k)
    async def told_run(self, *a, **k):
        try: return await run(self, *a, **k)
        finally: tell('end')
    voice_call.VoiceCall.__init__, voice_call.VoiceCall.run = told_init, told_run
    return end

if __name__ == '__main__':
    install()
    from musegadget.cli import main
    try: sys.exit(main())
    finally: tell('end')
