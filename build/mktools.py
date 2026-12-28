"""Writes the tool descriptions Muse sees into overlay/etc/musegadget/commands.d."""
import json, os, shutil, sys
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'overlay/etc/musegadget/commands.d')
S = lambda t: {'type': 'string', 'description': t}
I = lambda t: {'type': 'integer', 'description': t}
B = lambda t: {'type': 'boolean', 'description': t}
A = lambda t: {'type': 'array', 'description': t}
PUBLIC = ' Anyone in the room can read it: counts, times and temperatures only, never names or message content.'
RING = 'Ring light as "colour" or "colour effect", e.g. "green" or "amber pulse". Colours: red green blue white amber orange yellow cyan purple pink off, or #rrggbb. Effects: solid pulse blink spin drain.'
WHICH = {'id': I('Which one, from the list.'), 'label': S('Or part of its label.'), 'all': B('true for all of them.')}
T = {
 'timer.set': ('Start a countdown timer on the speaker. It counts and sounds on the device itself, even if Muse is offline. The clock shows the countdown.',
   {'seconds': I('Length in seconds, 1 to 604800. 10 minutes is 600.')}, {'label': S('What it is for, e.g. "pasta". Spoken use only; never displayed.')}),
 'timer.add': ('Add time to a running or ringing timer, or take some off with a negative number. id or label is needed only if there are several.',
   {'seconds': I('Seconds to add; negative to shorten.')}, dict(WHICH)),
 'timer.list': ('Running timers with time remaining, and any missed.', {}, {}),
 'timer.cancel': ('Cancel a timer, ringing or not. id or label is needed only if there are several.', {}, dict(WHICH)),
 'alarm.set': ('Set an alarm on the speaker, in local time. It is stored and sounds on the device itself, even if Muse is offline. Without days or date it rings once, at the next such time.',
   {'time': S('Local time as "07:00" or "6:30pm".')},
   {'days': A('To repeat: any of mon tue wed thu fri sat sun, or weekdays, weekends, daily.'), 'date': S('For one particular day: YYYY-MM-DD. Not with days.'), 'label': S('What it is for. Never displayed.')}),
 'alarm.list': ('Alarms with their next time, and any missed.', {}, {}),
 'alarm.cancel': ('Delete an alarm, including all its repeats. To silence one that is ringing use alert.stop. id or label is needed only if there are several.', {}, dict(WHICH)),
 'alert.stop': ('Silence whatever is ringing now. Repeating alarms stay set for next time. If nothing is ringing, clears the missed-alarm light.', {}, {}),
 'alert.snooze': ('Snooze whatever is ringing now: 9 minutes for an alarm, 1 for a timer, unless minutes is given.', {}, {'minutes': I('Minutes, 1 to 120.')}),
 'display.show': ('Show something on the 4-digit clock display for a while, then go back to the clock.' + PUBLIC,
   {'text': S('Up to 4 characters fit; up to 32 scroll. Digits, 12:30, - _ = ? \u00b0 and letters except K M V W X. Or live: @time @date @timer.')},
   {'seconds': I('How long, default 10.'), 'ring': S(RING)}),
 'display.queue': ('Give the display a queue of things to cycle through on its own, e.g. a morning run of time, temperature, first meeting and open tasks. Replaces the current queue.' + PUBLIC,
   {'frames': A('1 to 24 objects: {"text": as in display.show, "seconds": default 5, "ring": optional, as in display.show}.')}, {'repeat': I('How many times to go through it, default 1.')}),
 'display.clear': ('Stop what is being shown, on the display and ring, and go back to the clock. Timers and alarms are not affected.', {}, {}),
 'display.brightness': ('Set display brightness in percent for day and night, and when night is. With no parameters, reports them.', {},
   {'day': I('0 to 100. 0 turns the display off.'), 'night': I('0 to 100. 0 turns the display off.'), 'night_from': S('Local time, e.g. "22:00".'), 'night_until': S('Local time, e.g. "07:00".')}),
 'display.state': ('What the speaker is showing now, its clock, brightness, whether its microphones are muted, and how many timers and alarms it has.', {}, {}),
 'ring.set': ('Light the ring for a while. Give color or leds.', {},
   {'color': S('A colour: red green blue white amber orange yellow cyan purple pink, or #rrggbb.'), 'leds': A('Or 12 colours, one per light.'), 'effect': S('solid (default), pulse, blink, spin, or drain, which empties over the time given.'), 'seconds': I('How long, default 10.')}),
 'sound.tune': ('How music (AirPlay) sounds on the speaker: its tuning on or off, and bass, mid and treble. Give only what should change; with no parameters, reports the settings. Tone works only while tuning is on. This is not the volume.', {},
   {'tuning': B('true for the tuned speaker sound, false for the plain sound, to compare.'), 'bass': I('-6 to 6 dB, -1 is normal.'), 'mid': I('-6 to 6 dB.'), 'treble': I('-6 to 6 dB.')}),
 'ring.clear': ('Turn off a ring light set with ring.set.', {}, {}),
}
shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
for name, (text, req, opt) in T.items():
    with open('%s/%s.json' % (D, name), 'w') as f:
        json.dump({'description': text, 'exec': ['/usr/local/bin/dot-tool', name], 'required': req, 'optional': opt, 'timeout_ms': 8000}, f, indent=1)
print(len(T), 'tools')
