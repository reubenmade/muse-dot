"""musegadget with the Dot's ring told what a voice call is doing. States and levels only, never words."""
import array, asyncio, ctypes, math, os, re, socket, sys, time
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

NOBODY = 8.0                           # nobody has said anything since the wake
CHECK = os.environ.get('DOT_WAKE_CHECK') == '1'   # hang up if Muse's transcript of the first words lacks its name

NAME = re.compile(r"\b(a?muse[ds]?|mews|muze|moose|mus|mu's|hey ?news|hey ?use)\b")
def called(text):
    """How the first words of a call began: 'name', 'hey' or 'neither'. Only this answer is ever logged."""
    w = ' '.join(re.findall(r"[a-z']+", text.lower())[:6])
    return 'name' if NAME.search(w) else 'hey' if re.match(r'(hey|hay|hi)\b', w) else 'neither'

class Scores:
    """Watches the wake model's score (mean of 5, as its own detector does), to log how close calls were. Numbers only."""
    ALMOST, OVER = 0.13, 0.08
    def __init__(self, say): self.say, self.last, self.top = say, [], 0.0
    def add(self, p):
        self.last = (self.last + [p])[-5:]; m = sum(self.last) / 5
        if m > self.top: self.top = m
        elif m < self.OVER:
            if self.top > self.ALMOST: self.say('almost woke, score %.2f' % self.top)
            self.top = 0.0
    def woke(self): self.say('woke, score %.2f' % self.top); self.last, self.top = [], 0.0

class Gate:
    """Holds a new call's audio back until someone speaks after the wake word. Sent alone, "Hey Muse" gets an answer
    of its own. Then all of it goes, with only true silence shortened, so the two make one sentence. 40 ms frames.
    When in doubt it opens: an unwanted answer is better than a lost request."""
    NEED, OF, ECHO, KEEP = 4, 14, 13, 8   # loud frames needed, of the last so many; longest the wake word's own end lasts; silence kept
    def __init__(self, preroll_bytes):
        self.pre_left, self.pre, self.held, self.lv, self.open = preroll_bytes, [], [], [], False
        self.after, self.dips, self.settled, self.floor, self.limit, self.peak = [], 0, False, 0, 0, 1
    def feed(self, pcm):
        """The frames to send now."""
        if self.open: return [pcm]
        v = level(pcm); self.lv = (self.lv + [v])[-75:]; self.floor = sorted(self.lv)[len(self.lv) // 5]
        if self.pre_left > 0: self.pre_left -= len(pcm); self.pre.append(pcm); self.peak = max(self.lv + [1]); return []
        self.limit = min(max(2 * self.floor, 0.035 * self.peak, 80), 0.35 * self.peak)
        self.held.append((v, pcm)); self.after.append(v)
        if not self.settled:                                 # the wake word dies away, or runs straight on into the request
            self.dips = self.dips + 1 if v <= self.limit else 0
            if self.dips < 2 and len(self.held) < self.ECHO: return []
            self.settled = True
            if self.dips >= 2: self.from_ = len(self.after); return []
            self.from_ = 0
        if sum(x > self.limit for x in self.after[self.from_:][-self.OF:]) < self.NEED:
            if len(self.held) > 1000: del self.held[:200]
            return []
        self.open, out, quiet = True, self.pre, 0
        silent = min(self.limit, 1.4 * self.floor + 10)
        for x, f in self.held:
            quiet = quiet + 1 if x <= silent else 0
            if quiet <= self.KEEP: out.append(f)
        self.pre = self.held = []; return out
    def shape(self):
        """Loudness only, the most in each 200 ms since the wake: for tuning the limit."""
        return 'floor %d, limit %d, wake word %d, then %s' % (self.floor, self.limit, self.peak, ' '.join(str(max(self.after[k:k + 5])) for k in range(0, min(len(self.after), 200), 5)))

NOTED = ('input_audio_buffer.speech_started', 'input_audio_buffer.speech_stopped', 'response.created', 'response.done', 'hatch.voice.turn_started', 'hatch.voice.turn_settled', 'hatch.voice.input_suppressed')

class Ending:
    """Decides when the Dot itself ends a call."""
    def __init__(self, sock=None): self.sock, self.now = sock, time.monotonic; self.reset()
    def reset(self):
        self.read(); self.hangup, self.quick, self.asked = False, None, False
        self.start, self.sound, self.speech, self.first = self.now(), None, None, None
    def read(self):
        while self.sock:
            try: m = self.sock.recv(32)
            except OSError: return
            if m == b'hangup': self.hangup = True
            elif m == b'quick': self.quick, self.asked = self.now(), False
    def played(self, level):                                 # Muse is audible
        if level > 150: self.sound = self.now()
    def heard(self): self.speech = self.now()                # someone, or something, started talking
    def transcript(self, text):                              # what Muse heard; the first one holds the wake word
        if self.first is None and text.strip(): self.first = called(text); return self.first
    def words(self, text): self.asked = text.rstrip().endswith('?')
    def reason(self, call):
        self.read(); now = self.now()
        if self.hangup: return 'hung_up'
        if CHECK and self.first == 'neither' and self.quick is None and self.sound is None: return 'not_called'
        base = max(self.start, self.sound or 0, self.quick + 1.5 if self.quick else 0)  # the tool's reply may not have started yet
        gap = now - base
        if self.speech is None and self.sound is None and self.quick is None and gap >= NOBODY and call.ready.is_set(): return 'nobody_spoke'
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
    scores = Scores(lambda what: print(time.strftime('%H:%M:%S'), what, flush=True))
    hook = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_float)(lambda _, p: scores.add(p))
    from musegadget import wakeword
    make = wakeword.WakeWordDetector.__init__
    def told_make(self, *a, **k):
        make(self, *a, **k); f = self._library.ww_runner_set_score_hook
        f.argtypes, f.restype = [ctypes.c_void_p, type(hook), ctypes.c_void_p], None; f(self._handle, hook, None)
    wakeword.WakeWordDetector.__init__ = told_make
    async def told_wait(self):
        woke = await wait(self)
        if woke: scores.woke(); end.reset(); tell('wake')
        return woke
    wakeword_input.WakeWordInput.wait = told_wait
    frames = wakeword_input.WakeWordInput.frames
    async def told_frames(self):
        gate = end.gate = Gate(self.preroll_bytes); self.dot_gate = 0
        async for pcm in frames(self):
            out, was = None, gate.open; out = gate.feed(pcm)
            if gate.open and not was: end.heard(); note('someone spoke: ' + gate.shape())
            elif not gate.open: tell('waiting')              # the ring keeps listening
            left = sum(map(len, out))
            for f in out: left -= len(f); self.dot_gate = left; yield f
    wakeword_input.WakeWordInput.frames = told_frames
    # The call catches up faster while this says audio is queued, so it must count what the gate let go at once.
    wakeword_input.WakeWordInput.backlog_bytes = property(lambda self: self._buffer_bytes + getattr(self, 'dot_gate', 0))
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
            if kind == 'conversation.item.input_audio_transcription.completed' and isinstance(r.get('transcript'), str):
                how = end.transcript(r['transcript'])
                if how: note('first words had: ' + how)
            yield r
    async def told_watchdog(self):
        base = asyncio.ensure_future(watchdog(self))
        try:
            while not base.done():
                why = end.reason(self)
                if why == 'nobody_spoke' and getattr(end, 'gate', None): note('nobody spoke: ' + end.gate.shape())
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
