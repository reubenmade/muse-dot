/* dot-pcm mix|rec for Echo Dot 3 (doebrite). The kernel lacks SysV IPC, so ALSA cannot mix.
 * mix:  voice + music FIFOs -> 96k stereo S16 on hw:0,6. The DL1 ring must stay above 36 KB or the
 *       kernel panics, so the ring is set exactly and checked before anything starts.
 * rec:  4 mics, 16k S32 on hw:0,1 -> averaged, high-passed, gained, 24k mono S16 on stdout. */
#define _GNU_SOURCE
#include <alsa/asoundlib.h>
#include <fcntl.h>
#include <math.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sched.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>
#include "tune.h"
#define DIE(...) do { fprintf(stderr, "dot-pcm: " __VA_ARGS__); fputc('\n', stderr); exit(1); } while (0)
#define CK(x) do { int e_ = (x); if (e_ < 0) DIE("%s: %s", #x, snd_strerror(e_)); } while (0)

/* windowed-sinc prototype for up-by-U: T taps per phase, cutoff fc (cycles per upsampled sample) */
static void design(float *h, int U, int T, double fc) {
	int n = U * T;
	for (int i = 0; i < n; i++) {
		double x = i - (n - 1) / 2.0, s = x == 0 ? 2 * fc : sin(2 * M_PI * fc * x) / (M_PI * x);
		h[i] = s * U * (0.42 - 0.5 * cos(2 * M_PI * i / (n - 1)) + 0.08 * cos(4 * M_PI * i / (n - 1)));
	}
}
static short clip(float v) { return v > 32767 ? 32767 : v < -32768 ? -32768 : (short)lrintf(v); }
static snd_pcm_t *open_hw(const char *dev, snd_pcm_stream_t dir, snd_pcm_format_t f, unsigned ch, unsigned rate,
			  snd_pcm_uframes_t per, snd_pcm_uframes_t buf) {
	snd_pcm_t *p; snd_pcm_hw_params_t *hw; snd_pcm_uframes_t gp, gb;
	CK(snd_pcm_open(&p, dev, dir, 0));
	snd_pcm_hw_params_alloca(&hw);
	CK(snd_pcm_hw_params_any(p, hw));
	CK(snd_pcm_hw_params_set_access(p, hw, SND_PCM_ACCESS_RW_INTERLEAVED));
	CK(snd_pcm_hw_params_set_format(p, hw, f));
	CK(snd_pcm_hw_params_set_channels(p, hw, ch));
	CK(snd_pcm_hw_params_set_rate(p, hw, rate, 0));
	CK(snd_pcm_hw_params_set_period_size(p, hw, per, 0));
	CK(snd_pcm_hw_params_set_buffer_size(p, hw, buf));
	CK(snd_pcm_hw_params_get_period_size(hw, &gp, 0));
	CK(snd_pcm_hw_params_get_buffer_size(hw, &gb));
	if (gp != per || gb != buf) DIE("%s: wanted %lu/%lu frames, offered %lu/%lu", dev, per, buf, gp, gb);
	if (dir == SND_PCM_STREAM_PLAYBACK && snd_pcm_format_size(f, gb * ch) <= 36 * 1024) DIE("playback ring too small; refusing");
	CK(snd_pcm_hw_params(p, hw));
	return p;
}

enum { RU = 3, RD = 2, RT = 24, RN = 160 };

/* ---- mix: sole owner of the speaker ----
 * /run/dot/voice  24k mono S16 (Muse), /run/dot/music  44.1k stereo S16 (AirPlay).
 * Control datagrams on /run/dot/mix.sock: "vol 0..20", "call 0|1" (music goes quiet during a call),
 * "tune 0|1 BASS MID TREBLE" (speaker tuning for music, tone in dB),
 * /run/dot/airvol: AirPlay's volume, 0 to -30 or -144, a line each. AirPlay has already applied it; it only helps pick the filter.
 * "alarm 0|1|2" (off, timer, alarm; made here, so it needs nothing else running; stops unless repeated within 10 s). */
enum { OR = 96000, OP = 2048, PH = 128, TP = 16, CAP = 1 << 16 };
struct src {
	const char *path; int fd, ch, rate, target; /* target: frames to hold before and while playing */
	float *b; unsigned r, w; double pos; int on; float h[(PH + 1) * TP]; short left[2]; size_t nleft;
	double fill; unsigned idle;
};
static void src_open(struct src *s, const char *path, int ch, int rate, int target) {
	memset(s, 0, sizeof *s); s->path = path; s->ch = ch; s->rate = rate; s->target = target;
	s->b = calloc(CAP * 2, sizeof *s->b); if (!s->b) DIE("memory");
	unlink(path); if (mkfifo(path, 0620)) DIE("mkfifo %s", path);
	if ((s->fd = open(path, O_RDWR | O_NONBLOCK | O_CLOEXEC)) < 0) DIE("open %s", path);
	for (int p = 0; p <= PH; p++) { double sum = 0; float *h = s->h + p * TP;
		for (int k = 0; k < TP; k++) { double x = k - (TP / 2 - 1) - (double)p / PH, y = (x + TP / 2.0) / TP;
			double sn = fabs(x) < 1e-9 ? 0.94 : sin(M_PI * 0.94 * x) / (M_PI * x);
			sum += h[k] = sn * (y <= 0 || y >= 1 ? 0 : 0.42 - 0.5 * cos(2 * M_PI * y) + 0.08 * cos(4 * M_PI * y)); }
		for (int k = 0; k < TP; k++) h[k] /= sum; }
}
static void src_read(struct src *s) {
	static char tmp[16384 + 8]; int fb = 2 * s->ch;
	for (;;) {
		/* hold at most ~0.75 s here; past that the writer waits on its pipe */
		unsigned have = s->w - s->r; int room = s->rate * 3 / 4 - (int)have;
		if (room <= 0) return;
		size_t want = (size_t)room * fb; if (want > 16384) want = 16384;
		memcpy(tmp, s->left, s->nleft);
		ssize_t n = read(s->fd, tmp + s->nleft, want - s->nleft); if (n <= 0) return;
		s->idle = 0;
		n += s->nleft; int f = n / fb; short *v = (short *)tmp;
		for (int i = 0; i < f; i++, s->w++) { unsigned j = s->w % CAP; s->b[j * 2] = v[i * s->ch]; s->b[j * 2 + 1] = v[i * s->ch + s->ch - 1]; }
		s->nleft = n - f * fb; memcpy(s->left, tmp + f * fb, s->nleft);
	}
}
/* add one period into o; the step is nudged by at most 0.3 % to hold the buffer at its target */
static void src_mix(struct src *s, float *o, int n, int rate, float g0, float g1) {
	int have = s->w - s->r;
	if (!s->on) { if (have < s->target + TP) { if (++s->idle > 100) s->r = s->w; return; } s->on = 1; s->pos = 0; s->fill = have; }
	s->fill += 0.02 * (have - s->fill);
	double e = (s->fill - s->target) / s->target, step = (double)s->rate / rate * (1 + (e > 1 ? 1 : e < -1 ? -1 : e) * 0.003);
	for (int i = 0; i < n; i++) {
		if ((int)(s->w - s->r) < TP) { s->on = 0; break; }
		double fp = s->pos * PH; int p = (int)fp; float f = fp - p, l = 0, r = 0, *a = s->h + p * TP, *b = a + TP;
		for (int k = 0; k < TP; k++) { unsigned j = (s->r + k) % CAP; float c = a[k] + f * (b[k] - a[k]); l += c * s->b[j * 2]; r += c * s->b[j * 2 + 1]; }
		float g = g0 + (g1 - g0) * i / n; o[i * 2] += l * g; o[i * 2 + 1] += r * g;
		s->pos += step; while (s->pos >= 1) { s->pos -= 1; s->r++; }
	}
}
static float limit(float v) { /* straight to 80 %, then eases into full scale */
	float a = fabsf(v) / 32767; if (a <= 0.8f) return v;
	a = 0.8f + 0.2f * tanhf((a - 0.8f) / 0.2f); return (v < 0 ? -a : a) * 32767;
}
/* one sample of the alert, t seconds after it began: a soft-edged note with one overtone */
static float note(double t, double len, double hz, double decay) {
	if (t < 0 || t >= len) return 0;
	double e = fmin(1, t / 0.004) * fmin(1, (len - t) / 0.02) * exp(-t * decay);
	return e * (0.8 * sin(2 * M_PI * hz * t) + 0.2 * sin(4 * M_PI * hz * t));
}
static float alert(int kind, double t) {
	if (kind == 1) { double u = fmod(t, 1.3); return note(u, 0.13, 1319, 0) + note(u - 0.2, 0.13, 1319, 0) + note(u - 0.4, 0.13, 1319, 0); }
	double u = fmod(t, 2.6), ramp = 0.2 + 0.8 * fmin(1, t / 25);  /* alarms start soft */
	return ramp * (note(u, 0.5, 784, 4) + note(u - 0.25, 0.5, 988, 4) + note(u - 0.5, 0.5, 1175, 4) + note(u - 0.75, 0.9, 1568, 3));
}
/* AirPlay's slider to roughly the dB it takes off (its "standard" curve over our 45 dB range) */
static float airdb(float v) {
	if (!(v > -30)) return -45;
	float a = v * 0.75f, b = v < -5 ? (v + 5) * 1.5f : 0, c = v < -17 ? (v + 17) * 45 / 13 : 0; return a < b ? (a < c ? a : c) : (b < c ? b : c);
}
/* Music, tuned or not, made at 48 kHz and then doubled to the speaker's 96 kHz. Its volume goes in front of the tuning,
 * as the tuning expects; the drop for calls and alarms comes after it. */
enum { UT = 32 };
static struct { struct tune *t; int on, tone[3]; float w, air; long rest; float h[2 * UT], hist[2][UT + TB]; int fd; } M = {.on = 1, .rest = 1 << 20};
static void music_open(void) {
	const char *why = ""; M.t = tune_load("/var/lib/dot/tuning.bin", &why);
	fprintf(stderr, "dot-pcm: speaker tuning %s%s\n", M.t ? "loaded" : "off: ", M.t ? "" : why);
	design(M.h, 2, UT, 0.47 / 2);
	unlink("/run/dot/airvol"); if (mkfifo("/run/dot/airvol", 0620) || (M.fd = open("/run/dot/airvol", O_RDWR | O_NONBLOCK | O_CLOEXEC)) < 0) DIE("airvol");
}
static void music(struct src *s, float *o, float g0, float g1, float d0, float d1) {
	static float m[TB * 2], x[TB]; char b[256]; ssize_t n = read(M.fd, b, sizeof b - 1);
	if (n > 0) { b[n] = 0; while (n && b[n - 1] == '\n') b[--n] = 0; char *l = strrchr(b, '\n'); float v; if (sscanf(l ? l + 1 : b, "%f", &v) == 1) M.air = airdb(v); }
	memset(m, 0, sizeof m); src_mix(s, m, TB, OR / 2, g0, g1);
	if (s->on) { if (M.rest > 50 && M.t) { tune_reset(M.t); M.w = M.on; } M.rest = 0; } else if (++M.rest > 50) { M.rest = 51; return; } /* about a second for it to ring out */
	if (M.t) {
		tune_tone(M.t, M.tone[0], M.tone[1], M.tone[2]);
		for (int i = 0; i < TB; i++) x[i] = (m[i * 2] + m[i * 2 + 1]) / 65536;
		tune_run(M.t, x, tune_set((g1 > 0 ? 20 * log10f(g1) : -90) + M.air));
		float w = M.w, to = M.on; M.w = to;
		for (int i = 0; i < TB; i++) { float k = w + (to - w) * (i + 1) / TB, y = x[i] * 32768 * k; m[i * 2] = m[i * 2] * (1 - k) + y; m[i * 2 + 1] = m[i * 2 + 1] * (1 - k) + y; }
	}
	for (int c = 0; c < 2; c++) { float *z = M.hist[c]; memcpy(z, z + TB, UT * sizeof *z); for (int i = 0; i < TB; i++) z[UT + i] = m[i * 2 + c];
		for (int i = 0; i < TB; i++) for (int p = 0; p < 2; p++) { float y = 0; for (int k = 0; k < UT; k++) y += M.h[k * 2 + p] * z[UT + i - k];
			o[(i * 2 + p) * 2 + c] += y * (d0 + (d1 - d0) * (i * 2 + p) / OP); } }
}
static int mix(void) {
	int alarm = 0, sound = 0; double an = 0; float ag = 0; long quiet = 0;
	static struct src v, m; static float o[OP * 2]; static short out[OP * 2];
	float vol = 0.25f, vnow = 0, duck = 1; int call = 0; long under = 0;
	mkdir("/run/dot", 0755); umask(0);
	src_open(&v, "/run/dot/voice", 1, 24000, 24000 * 60 / 1000);
	src_open(&m, "/run/dot/music", 2, 44100, 44100 * 200 / 1000);
	music_open();
	int c = socket(AF_UNIX, SOCK_DGRAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
	struct sockaddr_un sa = {.sun_family = AF_UNIX, .sun_path = "/run/dot/mix.sock"};
	unlink(sa.sun_path); if (c < 0 || bind(c, (void *)&sa, sizeof sa)) DIE("control socket"); chmod(sa.sun_path, 0600);
	struct sched_param sp = {.sched_priority = 10}; sched_setscheduler(0, SCHED_FIFO, &sp);
	snd_pcm_t *p = open_hw("hw:0,6", SND_PCM_STREAM_PLAYBACK, SND_PCM_FORMAT_S16_LE, 2, OR, OP, OP * 6);
	for (;;) {
		snd_pcm_sframes_t q = 0;
		if (snd_pcm_state(p) == SND_PCM_STATE_RUNNING && snd_pcm_delay(p, &q) == 0 && q > OP * 2) usleep((q - OP * 2) * 1000000LL / OR);
		char b[64]; ssize_t n;
		while ((n = recv(c, b, sizeof b - 1, 0)) > 0) { b[n] = 0; int x;
			if (sscanf(b, "vol %d", &x) == 1) { x = x < 0 ? 0 : x > 20 ? 20 : x; vol = x ? powf(10, -(20 - x) * 1.7f / 20) : 0; }
			else if (sscanf(b, "call %d", &x) == 1) call = !!x;
			else if (!strncmp(b, "tune ", 5)) { int q[4]; if (sscanf(b + 5, "%d %d %d %d", q, q + 1, q + 2, q + 3) == 4) { M.on = !!q[0]; memcpy(M.tone, q + 1, sizeof M.tone); } }
			else if (sscanf(b, "alarm %d", &x) == 1) { alarm = x == 1 || x == 2 ? x : 0; quiet = 0; if (alarm && alarm != sound) { sound = alarm; an = 0; } } }
		if (alarm && ++quiet > 10 * OR / OP) alarm = 0;
		src_read(&v); src_read(&m);
		memset(o, 0, sizeof o);
		float d = duck + ((call || alarm ? 0 : 1) - duck) * (call || alarm ? 0.5f : 0.06f), g = vnow + (vol - vnow) * 0.4f;
		src_mix(&v, o, OP, OR, vnow, g); music(&m, o, vnow, g, duck, d);
		if (alarm || ag > 0) { /* never quieter than volume 12; softer during a call so Muse can still hear */
			float floor_ = 0.209f, to = alarm ? (vol > floor_ ? vol : floor_) * (call ? 0.25f : 1) : 0;
			for (int i = 0; i < OP; i++, an++) { float x = alert(sound, an / OR) * 24000 * (ag + (to - ag) * i / OP); o[i * 2] += x; o[i * 2 + 1] += x; }
			ag = to; if (!alarm) sound = 0;
		}
		vnow = g; duck = d < 0.001f ? 0 : d;
		for (int i = 0; i < OP * 2; i++) out[i] = clip(limit(o[i]));
		snd_pcm_sframes_t w = snd_pcm_writei(p, out, OP);
		if (w < 0) { fprintf(stderr, "dot-pcm: mix %s (%ld)\n", snd_strerror(w), ++under); CK(snd_pcm_recover(p, w, 1)); }
	}
}

static int rec(void) {
	static float h[RU * RT], hist[RT + RN]; static int in[RN * 4]; static short out[RN * RU / RD];
	const char *a = getenv("DOT_MIC_GAIN_DB"); float g = powf(10, (a ? atof(a) : 12) / 20) / 4 / 65536;
	float x1 = 0, y1 = 0;
	design(h, RU, RT, 0.47 / RU);
	snd_pcm_t *p = open_hw("hw:0,1", SND_PCM_STREAM_CAPTURE, SND_PCM_FORMAT_S32_LE, 4, 16000, RN, RN * 8);
	for (;;) {
		snd_pcm_sframes_t n = snd_pcm_readi(p, in, RN);
		if (n < 0) { fprintf(stderr, "dot-pcm: capture %s\n", snd_strerror(n)); CK(snd_pcm_recover(p, n, 1)); continue; }
		if (n != RN) continue;
		for (int i = 0; i < RN; i++) {
			float x = ((float)in[i * 4] + in[i * 4 + 1] + in[i * 4 + 2] + in[i * 4 + 3]) * g;
			y1 = x - x1 + 0.97f * y1; x1 = x; /* ~80 Hz high-pass */
			hist[RT + i] = y1;
		}
		for (int k = 0; k < RN * RU / RD; k++) {
			int i = k * RD / RU, u = k * RD % RU; float s = 0;
			for (int t = 0; t < RT; t++) s += h[t * RU + u] * hist[RT + i - t];
			out[k] = clip(s);
		}
		memmove(hist, hist + RN, RT * sizeof *hist);
		for (size_t o = 0; o < sizeof out;) { ssize_t w = write(1, (char *)out + o, sizeof out - o); if (w <= 0) return 0; o += w; }
	}
}

int main(int c, char **v) {
	signal(SIGPIPE, SIG_IGN);
	if (c == 2 && !strcmp(v[1], "mix")) return mix();
	if (c == 2 && !strcmp(v[1], "rec")) return rec();
	DIE("usage: dot-pcm mix|rec");
}
