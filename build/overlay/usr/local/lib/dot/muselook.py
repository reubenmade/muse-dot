"""How the ring looks: Muse's own colours and moves. No hardware; the time is passed in.

The colours follow muse-gadget-sdk's avatar palette (violet #a77dff, listening #5cb8ff, thinking #e07bff,
speaking #6ff0bf, working amber #ffb54d). Screen colours look washed out on LEDs, so these are deeper versions."""
import math

VIOLET, LAVENDER = (140, 30, 255), (140, 80, 255)
BLUE, MAGENTA, MINT = (20, 105, 255), (200, 20, 255), (20, 255, 105)
AMBER, RED, DARK = (255, 95, 8), (120, 0, 0), (0, 0, 0)
TOP = 5  # the light at the back. Light 0 is at the front left (checked by eye) and they run clockwise from above (techo5), so the front is about 11
N = 12

def mix(a, b, k): k = max(0.0, min(1.0, k)); return tuple(x + (y - x) * k for x, y in zip(a, b))
def dim(c, k): return tuple(x * k for x in c)
def from_top(i): d = (i - TOP) % N; return min(d, N - d)      # 0 at the top to 6 at the bottom
def breath(t, period): return 0.5 - 0.5 * math.cos(2 * math.pi * t / period)

def wake(age):
    """Violet opens from the top down both sides behind a bright edge."""
    edge = age / 0.45 * 7
    return [DARK if from_top(i) > edge else mix(LAVENDER, dim(VIOLET, 0.45), (edge - from_top(i)) / 3) for i in range(N)]
def listening(t, level):
    """A violet ring breathing softly; your voice pushes blue down both sides."""
    base = dim(VIOLET, 0.16 + 0.10 * breath(t, 3.2)); reach = level * 7
    return [mix(base, dim(BLUE, 0.85), reach - from_top(i)) for i in range(N)]
def thinking(t):
    """A magenta comet with a violet tail."""
    head = t * 13 % N; out = []
    for i in range(N):
        back = (head - i) % N
        out.append(dim(mix(MAGENTA, VIOLET, back / 4), max(0.05, (1 - back / 8) ** 2 if back < 8 else 0)))
    return out
def speaking(t, level):
    """Violet at rest, blooming to mint with Muse's voice."""
    k = min(1.0, level)
    return [dim(mix(VIOLET, MINT, 0.15 + 1.3 * k), 0.22 + 0.68 * max(0.0, k - 0.05 * from_top(i)) + 0.06 * breath(t, 2.0)) for i in range(N)]
def volume(part):
    lit = part * N
    return [dim(LAVENDER, max(0.03, 0.55 * max(0.0, min(1.0, lit - i)))) for i in range(N)]
def ringing(t, muted):
    """Amber and violet take turns, so it can't be missed; red shows between if the microphones are off."""
    a, b = (AMBER, RED if muted else dim(VIOLET, 0.35)) if t % 1 < 0.6 else (RED if muted else dim(VIOLET, 0.35), DARK if not muted else RED)
    return [a if (i // 3) % 2 == 0 or t % 1 < 0.6 else b for i in range(N)]

class Voice:
    """What the ring shows for a voice call, from dot_voice.py's messages."""
    WAKE, FADE = 0.55, 0.6
    def __init__(self):
        self.on = self.working = self.spoke = False
        self.mic = self.spk = 0.0; self.floor = 40.0
        self.seen = self.loud = self.said = self.woke = self.off = -9.0; self.state = 'idle'
        self.now = [DARK] * N
    def hear(self, msg, now):
        self.seen = now; w = msg.split()
        if w[0] == 'wake': self.on, self.working, self.spoke, self.loud, self.said, self.woke, self.now = True, False, False, now, -9.0, now, [DARK] * N
        elif w[0] == 'end': self.on = False
        elif w[0] == 'working': self.working = True
        elif w[0] == 'waiting': self.working = self.spoke = False
        elif w[0] == 'level':
            mic, spk = float(w[1]), float(w[2])
            self.spk = max(spk, self.spk * 0.7); self.mic = max(mic, self.mic * 0.7)
            if spk > 150: self.said = now; self.spoke = False
            elif now - self.said > 0.5:
                if mic > max(250, self.floor * 5): self.loud, self.spoke = now, True
                else: self.floor = min(400.0, self.floor * 0.98 + mic * 0.02)
    def moving(self, now): return self.on or now - self.off < self.FADE
    def leds(self, now):
        # Audio blocks arrive 25 times a second; silence means the voice program stopped.
        if now - self.seen > 3: self.on = False
        if not self.on:
            if self.state != 'idle': self.state = 'idle'; self.off = now
            left = 1 - (now - self.off) / self.FADE
            return [dim(c, left * left) for c in self.now] if 0 < left <= 1 else None
        if now - self.said < 0.4: self.state, want = 'speaking', speaking(now, self.spk / 5000)
        elif self.working or (self.spoke and now - self.loud > 0.8): self.state, want = 'thinking', thinking(now)
        else: self.state, want = 'listening', listening(now, min(1, self.mic / 3000))
        if now - self.woke < self.WAKE: self.now = wake(now - self.woke)
        else: self.now = [mix(a, b, 0.5) for a, b in zip(self.now, want)]  # states melt into each other
        return self.now
