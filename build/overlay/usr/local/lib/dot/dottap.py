"""A tap on the Dot, felt by its motion sensor (LIS2DW12). It is read only while something rings.

Measured on one Echo Dot 3 (2026-12-28), biggest reading on any axis: eight finger taps 2700 to 7500; the timer sound 245 at
volume 12 and 455 at 15, so about 1200 at 20; the alarm at 20 about 1000 (worked out from its soft start); pressing a button 1560.
The driver already takes gravity out of the buffered readings."""
import os, struct
DEV, BUF = '/sys/bus/iio/devices/', '/dev/'
GRACE = 0.4    # s after the ring starts in which nothing counts
WAIT = 0.15    # s a tap waits, in case it was the shake of a button press
AFTER = 0.3    # s after a button press or release in which nothing counts

def limit(vol): return 1500 if vol <= 17 else 1900

class Judge:
    """Decides what is a tap. No hardware in here."""
    def __init__(self, now): self.deaf, self.since, self.peak = now + GRACE, None, 0
    def button(self, now): self.deaf, self.since = max(self.deaf, now + AFTER), None
    def feel(self, peak, now, vol):
        if now >= self.deaf and peak >= limit(vol):
            if self.since is None: self.since, self.peak = now, 0
            self.peak = max(self.peak, peak)
    def tapped(self, now):
        if self.since is None or now - self.since < WAIT: return False
        self.since = None; return True

class Tap:
    """The sensor itself. If anything fails it says so once and stays off; the buttons still work."""
    def __init__(self, log):
        self.log, self.fd, self.judge, self.dir = log, None, None, None
        try:
            for d in sorted(os.listdir(DEV)):
                with open(DEV + d + '/name') as f:
                    if f.read().strip() == 'lis2dw12_accel': self.dir, self.dev = DEV + d + '/', BUF + d
        except OSError: pass
        if not self.dir: log('no motion sensor: tap is off')
    def put(self, name, value):
        with open(self.dir + name, 'w') as f: f.write(str(value))
    def start(self, now):
        if self.fd is not None or not self.dir: return
        try:
            self.put('buffer/enable', 0)
            for a in ('accel_x', 'accel_y', 'accel_z', 'timestamp'): self.put('scan_elements/in_%s_en' % a, 1)
            for name, value in (('sampling_frequency', 400), ('buffer/length', 512), ('hwfifo_watermark', 8), ('buffer/enable', 1)): self.put(name, value)
            self.fd = os.open(self.dev, os.O_RDONLY | os.O_NONBLOCK); self.judge = Judge(now)
        except OSError as e: self.fail(e)
    def stop(self):
        if self.fd is None: return
        os.close(self.fd); self.fd = self.judge = None
        try: self.put('buffer/enable', 0)
        except OSError as e: self.fail(e)
    def fail(self, e):
        self.log('tap is off:', e)
        if self.fd is not None: os.close(self.fd); self.fd = self.judge = None
        self.dir = None
    def read(self, now, vol):
        try: data = os.read(self.fd, 16 * 256)
        except BlockingIOError: return
        except OSError as e: self.fail(e); return
        self.judge.feel(biggest(data), now, vol)
    def button(self, now):
        if self.judge: self.judge.button(now)
    def tapped(self, now): return bool(self.judge and self.judge.tapped(now))

def biggest(data):
    """16 bytes a reading: x, y, z as 14 bits in the top of 16, padding, a time."""
    return max((abs(v >> 2) for i in range(0, len(data) - 15, 16) for v in struct.unpack_from('<hhh', data, i)), default=0)
