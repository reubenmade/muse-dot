"""A sounddevice stand-in for the Echo Dot: the few calls Muse's LiveAudio makes, on dot-pcm.

PortAudio picks its own ring size, which can panic this kernel; dot-pcm fixes it.
Only 24 kHz mono int16 duplex, which is what LiveAudio asks for first."""
import os, subprocess, sys, threading

on_block = None  # optional observer(mic_pcm, speaker_pcm)
RATE, TOOL, SPEAKER = 24000, '/usr/local/sbin/dot-pcm', '/run/dot/voice'

class PortAudioError(Exception): pass

def _check(samplerate, channels, dtype):
    if (int(samplerate), channels, dtype) != (RATE, 1, 'int16'): raise PortAudioError('24 kHz mono int16 only')
def check_input_settings(device=None, channels=1, dtype='int16', samplerate=RATE): _check(samplerate, channels, dtype)
check_output_settings = check_input_settings
def query_devices(device=None, kind=None): return {'name': 'Echo Dot', 'default_samplerate': float(RATE)}

class RawStream:
    latency = (0.03, 0.17)
    def __init__(self, samplerate, blocksize, channels, dtype, callback, latency=None):
        _check(samplerate, channels, dtype)
        self._n, self._cb, self.active = blocksize, callback, False
        self._rec = self._play = self._thread = None
    def start(self):
        # Fails at once if the mixer isn't running; writes then block, never drop.
        fd = os.open(SPEAKER, os.O_WRONLY | os.O_NONBLOCK); os.set_blocking(fd, True)
        self._play = os.fdopen(fd, 'wb', buffering=0)
        self._rec = subprocess.Popen([TOOL, 'rec'], stdout=subprocess.PIPE)
        self.active = True
        self._thread = threading.Thread(target=self._run, name='dot-audio', daemon=True); self._thread.start()
    def _run(self):
        size = self._n * 2
        try:
            while self.active:
                data = self._rec.stdout.read(size)
                if len(data) < size: break
                out = bytearray(size)
                self._cb(data, memoryview(out), self._n, None, None)
                self._play.write(out)
                if on_block: on_block(data, out)
        except (OSError, ValueError) as e:
            if self.active: print('dot audio stopped:', e, file=sys.stderr)
        finally: self.active = False
    def abort(self):
        self.active = False
        p = self._rec
        if p:
            if p.poll() is None: p.terminate()
            try: p.wait(2)
            except subprocess.TimeoutExpired: p.kill(); p.wait()
        if self._thread and self._thread is not threading.current_thread(): self._thread.join(2)
    stop = abort
    def close(self):
        self.abort()
        if self._rec: self._rec.stdout.close()
        if self._play: self._play.close()
        self._rec = self._play = None
    def __enter__(self): self.start(); return self
    def __exit__(self, *a): self.close()
