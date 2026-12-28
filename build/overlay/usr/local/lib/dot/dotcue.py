"""Timers, alarms and the display queue for the Muse Dot. Logic only: no hardware, and the time is passed in.

mono = seconds since start-up (never jumps). wall = real time, or None until the network has set the clock.
Everything here runs on the Dot; Muse only fills it in through dot-tool."""
import json, math, os, re, time

SNOOZE = {'alarm': 540, 'timer': 60}
GIVE_UP = {'alarm': 600, 'timer': 300}   # stops by itself after this long and is noted as missed
LATE = 600                               # after a power cut, still rings if it is no later than this
MAX_ITEMS, MAX_TIMER = 32, 7 * 86400
DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
GROUPS = {'weekdays': [0, 1, 2, 3, 4], 'weekends': [5, 6], 'daily': list(range(7)), 'every day': list(range(7))}
SEG = {'0': 'abcdef', '1': 'bc', '2': 'abdeg', '3': 'abcdg', '4': 'bcfg', '5': 'acdfg', '6': 'acdefg', '7': 'abc',
       '8': 'abcdefg', '9': 'abcdfg', '-': 'g', ' ': '', '_': 'd', '=': 'dg', '\u00b0': 'abfg', '?': 'abeg',
       'A': 'abcefg', 'b': 'cdefg', 'C': 'adef', 'c': 'deg', 'd': 'bcdeg', 'E': 'adefg', 'F': 'aefg', 'G': 'acdef',
       'H': 'bcefg', 'h': 'cefg', 'I': 'bc', 'i': 'c', 'J': 'bcde', 'L': 'def', 'n': 'ceg', 'o': 'cdeg', 'P': 'abefg',
       'q': 'abcfg', 'r': 'eg', 'S': 'acdfg', 't': 'defg', 'U': 'bcdef', 'u': 'cde', 'y': 'bcdfg', 'Z': 'abdeg'}
COLOURS = {'red': (255, 0, 0), 'green': (0, 255, 0), 'blue': (0, 0, 255), 'white': (200, 200, 200), 'amber': (255, 95, 8),
           'orange': (255, 60, 0), 'yellow': (255, 170, 0), 'cyan': (0, 220, 255), 'purple': (140, 30, 255),
           'pink': (255, 40, 110), 'off': (0, 0, 0)}
EFFECTS = ('solid', 'pulse', 'blink', 'spin', 'drain')

class Bad(Exception):
    """A request that can't be done; the text goes back to Muse."""

def number(args, key, default, low, high):
    v = args.get(key, default)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v): raise Bad('%s must be a number' % key)
    if not low <= v <= high: raise Bad('%s must be from %g to %g' % (key, low, high))
    return v
TONES = ('bass', 'mid', 'treble')
def sound_change(now, args):
    """The music sound settings with the asked changes made."""
    new = dict(now)
    if 'tuning' in args:
        if not isinstance(args['tuning'], bool): raise Bad('tuning must be true or false')
        new['tuning'] = args['tuning']
    for k in TONES: new[k] = int(round(number(args, k, now[k], -6, 6)))
    return new
def sound_state(path):
    flat = {'tuning': True, 'bass': -1, 'mid': 0, 'treble': 0}  # bass picked by ear
    try:
        with open(path) as f: return sound_change(flat, json.load(f))
    except (OSError, ValueError, TypeError, Bad): return flat
def label_of(args):
    v = args.get('label', '')
    if not isinstance(v, str): raise Bad('label must be text')
    return ' '.join(v.split())[:60]
def glyph(ch):
    for c in (ch, ch.lower(), ch.upper()):
        if c in SEG: return SEG[c]
    raise Bad('the clock display cannot draw %r; it has digits, - _ = ? \u00b0 and letters except K M V W X' % ch)
def colour(v):
    v = str(v).strip().lower()
    if v in COLOURS: return COLOURS[v]
    if re.fullmatch('#[0-9a-f]{6}', v): return tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))
    raise Bad('unknown colour %r; use #rrggbb or one of: %s' % (v[:20], ', '.join(COLOURS)))
def light(v):
    """"green", "amber pulse" or "#00ff88 spin" -> what the ring should do."""
    w = str(v).split()
    if not 1 <= len(w) <= 2: raise Bad('ring must be "colour" or "colour effect"')
    effect = w[1].lower() if len(w) == 2 else 'solid'
    if effect not in EFFECTS: raise Bad('effect must be one of: ' + ', '.join(EFFECTS))
    return {'leds': [colour(w[0])] * 12, 'effect': effect}
def leds(look, age, total):
    """12 RGB values for a look that has been on for `age` of `total` seconds."""
    e, base = look['effect'], look['leds']
    if e == 'pulse': k = [0.12 + 0.88 * (0.5 - 0.5 * math.cos(age * 2.1))] * 12
    elif e == 'blink': k = [1.0 if age % 1 < 0.5 else 0.0] * 12
    elif e == 'spin': k = [max(0.03, 1 - ((age * 10 - i) % 12) / 5) for i in range(12)]
    elif e == 'drain': n = 12 * max(0, 1 - age / total); k = [max(0, min(1, n - i)) for i in range(12)]
    else: k = [1.0] * 12
    return [tuple(c * f for c in led) for led, f in zip(base, k)]

class Text:
    """What the four digits show: fits, scrolls, or is live (@time, @date, @timer)."""
    STEP = 0.35
    def __init__(self, text):
        if isinstance(text, (int, float)) and not isinstance(text, bool): text = '%g' % text
        if not isinstance(text, str) or not text.strip(): raise Bad('text is required')
        text = text.rstrip(); self.live = None; self.colon = False; self.text = text
        if text.startswith('@'):
            if text not in ('@time', '@date', '@timer'): raise Bad('live text is @time, @date or @timer')
            self.live = text; self.cells = []; return
        if re.fullmatch(r'\d{1,2}:\d\d', text): self.colon = True; text = text.replace(':', '').rjust(4)
        if len(text) > 32: raise Bad('text can be at most 32 characters')
        self.cells = [glyph(c) for c in text]
        if len(self.cells) <= 4: self.cells = [''] * (4 - len(self.cells)) + self.cells
    @property
    def least(self): return (len(self.cells) + 4) * self.STEP if len(self.cells) > 4 else 0
    def at(self, age):
        if len(self.cells) <= 4: return self.cells, self.colon
        run = [''] * 4 + self.cells + [''] * 4; i = int(age / self.STEP) % (len(self.cells) + 4)
        return run[i:i + 4], False

def next_time(hhmm, days, wall, date=None):
    """The next moment local clocks read hhmm on one of `days` (any day if empty), after `wall`."""
    h, m = int(hhmm[:2]), int(hhmm[3:]); t = time.localtime(wall)
    if date:
        due = time.mktime((date[0], date[1], date[2], h, m, 0, 0, 0, -1))
        if due <= wall: raise Bad('that date and time has already passed')
        return due
    for off in range(9):
        due = time.mktime((t.tm_year, t.tm_mon, t.tm_mday + off, h, m, 0, 0, 0, -1))
        if due > wall and (not days or time.localtime(due).tm_wday in days): return due
    raise Bad('no such time')
def clock_text(v):
    m = re.fullmatch(r'\s*(\d{1,2})(?::(\d\d))?\s*([ap]m)?\s*', str(v).lower())
    if not m: raise Bad('time must look like 07:00 or 6:30pm')
    h, mi, half = int(m[1]), int(m[2] or 0), m[3]
    if not m[2] and not half: raise Bad('time must look like 07:00 or 6:30pm')
    if half:
        if not 1 <= h <= 12: raise Bad('no such time')
        h = h % 12 + (12 if half == 'pm' else 0)
    if h > 23 or mi > 59: raise Bad('no such time')
    return '%02d:%02d' % (h, mi)
def day_list(v):
    if v in (None, '', []): return []
    if isinstance(v, str): v = GROUPS.get(v.strip().lower()) or re.split(r'[,\s]+', v.strip().lower())
    out = set()
    for d in v:
        if isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6: out.add(d)
        elif isinstance(d, str) and d.lower() in GROUPS: out.update(GROUPS[d.lower()])
        elif isinstance(d, str) and len(d) >= 3 and d.lower()[:3] in DAYS: out.add(DAYS.index(d.lower()[:3]))
        else: raise Bad('days must be mon to sun, or weekdays, weekends, daily')
    return sorted(out)
def when(due): return time.strftime('%a %d %b %H:%M', time.localtime(due))
def span(s):
    s = max(0, int(math.ceil(s))); h, m, s = s // 3600, s % 3600 // 60, s % 60
    return '%d:%02d:%02d' % (h, m, s) if h else '%d:%02d' % (m, s)

class Cue:
    def __init__(self, path, boot, log=lambda *a: None):
        self.path, self.boot, self.log = path, boot, log
        self.items, self.missed, self.seq = [], [], 0
        self.day, self.night, self.dark = 50, 12, ['22:00', '07:00']
        self.ringing = {}            # id -> mono when it started
        self.queue = self.look = None
        self.load()
    # ---- storage ----
    def load(self):
        try:
            with open(self.path) as f: d = json.load(f)
            items = [i for i in d['items'] if i['kind'] in SNOOZE and isinstance(i['id'], int)]
            for i in items:
                i['due'] if i['kind'] == 'alarm' else (i['mono'], i['boot'], i['due'], i['length'])
                if i['kind'] == 'alarm': float(i['due']); clock_text(i['at']); i['days'] = day_list(i['days'])
            self.items, self.missed, self.seq = items, list(d['missed']), int(d['seq'])
            self.day, self.night, self.dark = d['day'], d['night'], d['dark']
        except FileNotFoundError: pass
        except Exception as e:
            self.log('saved timers unreadable, set aside:', type(e).__name__)
            try: os.replace(self.path, self.path + '.bad')
            except OSError: pass
    def save(self):
        try: self.write()
        except OSError as e: self.log('could not save timers:', type(e).__name__)  # they still ring
    def write(self):
        with open(self.path + '.new', 'w') as f:
            json.dump({'items': self.items, 'missed': self.missed[-10:], 'seq': self.seq, 'day': self.day, 'night': self.night, 'dark': self.dark}, f)
            f.flush(); os.fsync(f.fileno())
        os.replace(self.path + '.new', self.path)
        d = os.open(os.path.dirname(self.path) or '.', os.O_RDONLY)
        try: os.fsync(d)
        finally: os.close(d)
    # ---- time passing ----
    def find(self, i): return next((x for x in self.items if x['id'] == i), None)
    def left(self, item, mono, wall):
        if item['kind'] == 'timer' and item['boot'] == self.boot: return item['mono'] - mono
        return None if wall is None or item['due'] is None else item['due'] - wall
    def tick(self, mono, wall):
        changed = False
        for x in list(self.items):
            if x['kind'] == 'timer':
                if x['boot'] == self.boot:
                    if x['due'] is None and wall is not None: x['due'] = wall + x['mono'] - mono; changed = True
                elif x['due'] is None: self.miss(x, wall); changed = True; continue  # set before the clock was, then lost power
                elif wall is not None: x['mono'], x['boot'] = mono + x['due'] - wall, self.boot; changed = True
            if x['id'] in self.ringing:
                if mono - self.ringing[x['id']] > GIVE_UP[x['kind']]: self.miss(x, wall); changed = True
                continue
            left = self.left(x, mono, wall)
            if left is None or left > 0: continue
            if left < -LATE: self.miss(x, wall)
            else: self.ringing[x['id']] = mono; self.log(x['kind'], x['id'], 'ringing')
            changed = True
        q = self.queue
        while q:
            f = q['frames'][q['i']]
            if mono - q['t0'] < f['seconds']: break
            q['t0'] += f['seconds']; q['i'] += 1
            if q['i'] == len(q['frames']):
                q['i'] = 0; q['left'] -= 1
                if q['left'] <= 0: self.queue = q = None
        if self.look and mono - self.look['t0'] >= self.look['seconds']: self.look = None
        if self.missed and wall and any(m['due'] and wall - m['due'] > 86400 for m in self.missed):
            self.missed = [m for m in self.missed if not (m['due'] and wall - m['due'] > 86400)]; changed = True
        if changed: self.save()
    def miss(self, x, wall):
        self.missed.append({'kind': x['kind'], 'label': x['label'], 'due': x['due']}); self.log(x['kind'], x['id'], 'missed')
        self.finish(x, wall)
    def finish(self, x, wall):
        """Done ringing (or cancelled for today): repeating alarms move on, the rest go."""
        self.ringing.pop(x['id'], None)
        if x['kind'] == 'alarm' and x['days'] and wall is not None: x['due'] = next_time(x['at'], x['days'], wall); x['snoozed'] = False
        else: self.items.remove(x)
    # ---- buttons (and the same things asked for by voice) ----
    def stop(self, wall, kind=None):
        """Silence whatever is ringing, or only the timers or alarms."""
        n = 0
        for i in list(self.ringing):
            if kind and self.find(i)['kind'] != kind: continue
            self.finish(self.find(i), wall); n += 1
        if n: self.save()
        return n
    def snooze(self, mono, wall, seconds=None):
        n = 0
        for i in list(self.ringing):
            x = self.find(i); s = seconds or SNOOZE[x['kind']]; del self.ringing[i]; n += 1
            if x['kind'] == 'timer': x['mono'], x['boot'], x['due'], x['length'] = mono + s, self.boot, wall and wall + s, s
            else: x['due'], x['snoozed'] = wall + s, True
        if n: self.save()
        return n
    def tap(self, mono, wall):
        """A tap on the top: timers stop, alarms snooze."""
        return self.stop(wall, 'timer') + self.snooze(mono, wall)
    def dismiss(self, wall):
        """The Action button: silence, else clear a message, else clear the missed note. False if there was nothing to do."""
        if self.stop(wall): return True
        if self.queue or self.look: self.queue = self.look = None; return True
        if self.missed: self.missed = []; self.save(); return True
        return False
    # ---- what to show ----
    def soonest(self, mono, wall):
        t = [(self.left(x, mono, wall), x) for x in self.items if x['kind'] == 'timer' and x['id'] not in self.ringing]
        return min((p for p in t if p[0] is not None), key=lambda p: p[0], default=None)
    def is_night(self, wall):
        a, b = self.dark
        if wall is None or a == b: return False
        now = time.strftime('%H:%M', time.localtime(wall))
        return a <= now < b if a < b else now >= a or now < b
    def bright(self, wall): return 100 if self.ringing else self.night if self.is_night(wall) else self.day
    def now_text(self, wall):
        return ('%s' % time.strftime('%H%M', time.localtime(wall)), True) if wall is not None else ('----', True)
    def digits(self, mono, wall):
        """(four segment strings, colon on)."""
        def plain(s, colon): return [SEG[c] for c in s.rjust(4)], colon
        def timer(p):
            s = max(0, math.ceil(p[0]))
            a, b = (s // 60, s % 60) if s < 6000 else (s // 3600, s % 3600 // 60)
            return plain('%d%02d' % (a, b), True) if a < 100 else plain('----', False)
        near = self.soonest(mono, wall)
        if self.ringing:
            if mono % 1 >= 0.6: return [''] * 4, False
            alarm = any(self.find(i)['kind'] == 'alarm' for i in self.ringing)
            return plain(*self.now_text(wall)) if alarm else plain('000', True)
        if near and near[0] <= 60: return timer(near)
        if self.queue:
            t = self.queue['frames'][self.queue['i']]['text']
            if t is None or t.live == '@time' or (t.live == '@timer' and not near): return plain(*self.now_text(wall))
            if t.live == '@timer': return timer(near)
            if t.live == '@date': return plain(time.strftime('%d%m', time.localtime(wall)) if wall else '----', False)
            return t.at(mono - self.queue['t0'])
        if near and near[0] < 3600: return timer(near)
        return plain(*self.now_text(wall))
    def alert(self):
        """What the speaker should do: 0 nothing, 1 timer, 2 alarm."""
        return max((2 if self.find(i)['kind'] == 'alarm' else 1 for i in self.ringing), default=0)
    def ring(self, mono, wall):
        """Timer in its last minute, then messages, then a note that something was missed. None = dark."""
        k = 0.25 if self.is_night(wall) else 0.6
        near, out = self.soonest(mono, wall), None
        if near and near[0] <= 60: out = leds({'leds': [COLOURS['amber']] * 12, 'effect': 'drain'}, 60 - near[0], 60)
        else:
            q, l = self.queue, self.look
            f = q and q['frames'][q['i']]
            if f and f['ring']: out = leds(f['ring'], mono - q['t0'], f['seconds'])
            elif l: out = leds(l, mono - l['t0'], l['seconds'])
            elif self.missed: g = 0.1 + 0.3 * (0.5 - 0.5 * math.cos(mono * 1.5)); out = [(255 * g, 60 * g, 0)] * 2 + [(0, 0, 0)] * 10
        return out and [tuple(c * k for c in led) for led in out]
    # ---- tools ----
    def call(self, tool, args, mono, wall):
        fn = TOOLS.get(tool)
        if not fn: raise Bad('unknown tool')
        if not isinstance(args, dict): raise Bad('arguments must be an object')
        self.tick(mono, wall)
        return fn(self, args, mono, wall)
    def show(self, x, mono, wall):
        left = self.left(x, mono, wall); o = {'id': x['id'], 'label': x['label']}
        if x['kind'] == 'timer': o.update(remaining=None if left is None else span(left), remaining_seconds=None if left is None else max(0, round(left)))
        else: o.update(time=x['at'], days=[DAYS[d] for d in x['days']] or 'once', next=when(x['due']), snoozed=x.get('snoozed', False))
        o['ringing'] = x['id'] in self.ringing
        return o
    def kind(self, kind): return [x for x in self.items if x['kind'] == kind]
    def add(self, x):
        if len(self.items) >= MAX_ITEMS: raise Bad('too many timers and alarms; cancel some first')
        self.seq += 1; x['id'] = self.seq; self.items.append(x); self.save(); return x
    def pick(self, kind, args):
        """The items a request means: by id, by label, all, or the only one there is."""
        have = self.kind(kind)
        if args.get('all') is True: return have
        if 'id' in args: got = [x for x in have if x['id'] == args['id']]
        elif args.get('label'): got = [x for x in have if label_of(args).lower() in x['label'].lower()]
        else:
            got = [x for x in have if x['id'] in self.ringing] or have
            if len(got) > 1: raise Bad('there are %d; say which by id: %s' % (len(got), ', '.join('%d (%s)' % (x['id'], x['label'] or 'no label') for x in got)))
        if not got: raise Bad('no such %s' % kind)
        return got
    def timer_set(self, a, mono, wall):
        s = number(a, 'seconds', None, 1, MAX_TIMER)
        x = self.add({'kind': 'timer', 'label': label_of(a), 'length': s, 'mono': mono + s, 'boot': self.boot, 'due': None if wall is None else wall + s})
        return {'set': self.show(x, mono, wall)}
    def timer_add(self, a, mono, wall):
        s = number(a, 'seconds', None, -MAX_TIMER, MAX_TIMER); got = self.pick('timer', a)
        for x in got:
            base = mono if x['id'] in self.ringing else x['mono']
            if not mono < base + s <= mono + MAX_TIMER: raise Bad('that would leave no time, or too much')
        for x in got:
            base = mono if x['id'] in self.ringing else x['mono']; self.ringing.pop(x['id'], None)
            x['mono'] = base + s; x['length'] = max(1, x['mono'] - mono); x['due'] = None if wall is None else wall + x['mono'] - mono
        self.save(); return {'timers': [self.show(x, mono, wall) for x in got]}
    def timer_list(self, a, mono, wall): return {'timers': [self.show(x, mono, wall) for x in self.kind('timer')], 'missed': self.missed_list('timer')}
    def missed_list(self, kind): return [{'label': m['label'], 'due': when(m['due']) if m['due'] else None} for m in self.missed if m['kind'] == kind]
    def cancel(self, kind, a, mono, wall):
        got = self.pick(kind, a); gone = [self.show(x, mono, wall) for x in got]
        for x in got: self.ringing.pop(x['id'], None); self.items.remove(x)
        self.save(); return {'cancelled': gone}
    def alarm_set(self, a, mono, wall):
        if wall is None: raise Bad('the clock has not been set from the network yet; try again shortly')
        at, days, date = clock_text(a.get('time', '')), day_list(a.get('days')), a.get('date')
        if date:
            m = re.fullmatch(r'(\d{4})-(\d\d)-(\d\d)', str(date))
            if not m or days: raise Bad('date must be YYYY-MM-DD, without days')
            date = tuple(map(int, m.groups()))
            try: time.strptime('%d-%d-%d' % date, '%Y-%m-%d')
            except ValueError: raise Bad('no such date')
        x = self.add({'kind': 'alarm', 'label': label_of(a), 'at': at, 'days': days, 'due': next_time(at, days, wall, date), 'snoozed': False})
        return {'set': self.show(x, mono, wall)}
    def alarm_list(self, a, mono, wall): return {'alarms': [self.show(x, mono, wall) for x in sorted(self.kind('alarm'), key=lambda x: x['due'])], 'missed': self.missed_list('alarm')}
    def alert_stop(self, a, mono, wall):
        n = self.stop(wall); m = len(self.missed)
        if not n and m: self.missed = []; self.save()
        return {'stopped': n, 'missed_cleared': 0 if n else m}
    def alert_snooze(self, a, mono, wall):
        s = number(a, 'minutes', 0, 0, 120) * 60; n = self.snooze(mono, wall, s or None)
        if not n: raise Bad('nothing is ringing')
        return {'snoozed': n}
    def frame(self, f, default):
        if not isinstance(f, dict) or set(f) - {'text', 'seconds', 'ring'}: raise Bad('each frame has text, and optionally seconds and ring')
        t = Text(f.get('text')); s = number(f, 'seconds', default, 1, 86400)
        return {'text': t, 'seconds': max(s, t.least), 'ring': light(f['ring']) if f.get('ring') else None}
    def play(self, frames, repeat, mono):
        total = sum(f['seconds'] for f in frames) * repeat
        if total > 86400: raise Bad('that would run for over a day')
        self.queue = {'frames': frames, 'i': 0, 't0': mono, 'left': repeat}
        return {'showing': [f['text'].text for f in frames], 'seconds': round(total)}
    def display_show(self, a, mono, wall): return self.play([self.frame({k: a[k] for k in ('text', 'seconds', 'ring') if k in a}, 10)], 1, mono)
    def display_queue(self, a, mono, wall):
        fr = a.get('frames')
        if not isinstance(fr, list) or not 1 <= len(fr) <= 24: raise Bad('frames must be a list of 1 to 24')
        return self.play([self.frame(f, 5) for f in fr], int(number(a, 'repeat', 1, 1, 10000)), mono)
    def display_clear(self, a, mono, wall): self.queue = self.look = None; return {'showing': 'clock'}
    def display_brightness(self, a, mono, wall):
        day, night = number(a, 'day', self.day, 0, 100), number(a, 'night', self.night, 0, 100)
        dark = [clock_text(a.get('night_from', self.dark[0])), clock_text(a.get('night_until', self.dark[1]))]
        self.day, self.night, self.dark = day, night, dark; self.save()
        return {'day': day, 'night': night, 'night_from': dark[0], 'night_until': dark[1]}
    def ring_set(self, a, mono, wall):
        s = number(a, 'seconds', 10, 1, 86400)
        if a.get('leds'):
            if not isinstance(a['leds'], list) or len(a['leds']) != 12: raise Bad('leds must be a list of 12 colours')
            look = light('off ' + str(a.get('effect', 'solid'))); look['leds'] = [colour(c) for c in a['leds']]
        elif a.get('color'): look = light('%s %s' % (a['color'], a.get('effect', 'solid')))
        else: raise Bad('color or leds is required')
        self.look = dict(look, t0=mono, seconds=s); return {'on_for_seconds': s}
    def ring_clear(self, a, mono, wall): self.look = None; return {'ring': 'off'}
    def state(self, a, mono, wall):
        d = self.queue
        return {'time': when(wall) if wall else 'not set yet', 'showing': [f['text'].text for f in d['frames']] if d else 'clock',
                'timers': len(self.kind('timer')), 'alarms': len(self.kind('alarm')), 'ringing': len(self.ringing), 'missed': len(self.missed),
                'brightness': self.display_brightness_now(wall)}
    def display_brightness_now(self, wall): return {'now': self.bright(wall), 'day': self.day, 'night': self.night, 'night_from': self.dark[0], 'night_until': self.dark[1]}

TOOLS = {'timer.set': Cue.timer_set, 'timer.add': Cue.timer_add, 'timer.list': Cue.timer_list,
         'timer.cancel': lambda s, a, m, w: s.cancel('timer', a, m, w),
         'alarm.set': Cue.alarm_set, 'alarm.list': Cue.alarm_list, 'alarm.cancel': lambda s, a, m, w: s.cancel('alarm', a, m, w),
         'alert.stop': Cue.alert_stop, 'alert.snooze': Cue.alert_snooze,
         'display.show': Cue.display_show, 'display.queue': Cue.display_queue, 'display.clear': Cue.display_clear,
         'display.brightness': Cue.display_brightness, 'display.state': Cue.state, 'ring.set': Cue.ring_set, 'ring.clear': Cue.ring_clear}
