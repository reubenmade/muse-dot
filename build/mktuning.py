"""Makes tuning.bin for dot-pcm from the speaker tuning in your own Dot's Fire OS backup.
usage: mktuning.py <backup's system/vendor/etc/audio-algorithms> <output>. The output is Amazon's data: keep it to yourself."""
import json, re, struct, sys
src, out = sys.argv[1:3]
def text(name): return re.sub(r'//[^\n]*', '', re.sub(r'/\*.*?\*/', '', open(src + '/' + name).read(), flags=re.S))
b = b'DOTTUNE1'
for n in (50, 60, 70, 80, 90, 100):
    taps = [float(x) for x in re.findall(r'-?\d+\.?\d*(?:[eE][-+]?\d+)?', text('EQ_%d.cfg' % n))]
    assert len(taps) == 2048, (n, len(taps))
    b += struct.pack('<2048f', *taps)
m = json.loads(text('MBCL.cfg'))
assert not m['Bypass'] and m['PreFilterBypass'] and m['NumBands'] == 4
lim = lambda d: [d['lim_inVol'], d['lim_thresh'], d['lim_release']]
v = [m['inVol'], *m['FilterBank FC']]
for d in m['Bands Definition']: v += [d['comp_inVol'], d['comp_ratio'], d['comp_thresh'], d['comp_gainMin'], *lim(d)]
v += lim(m['Full-band limiter']); assert len(v) == 35
open(out, 'wb').write(b + struct.pack('<35f', *v)); print('wrote', out, len(b) + 140, 'bytes')
