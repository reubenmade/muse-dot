/* Speaker tuning for the Echo Dot 3, 48 kHz mono, one block (TB) at a time: tone control -> volume-dependent FIR
 * -> four-band compressor and limiters -> full-band limiter.
 *
 * The design follows techo5's asp package (https://github.com/HuskerMinion/techo5, MIT, Copyright (c) 2026 TECHO5
 * contributors), which documents how the vendor's library behaves. The numbers are the vendor's: tuning.bin is made
 * from your own Dot's backup by mktuning.py and is never part of this repo. The dynamics are not optional: they
 * are what keeps the bass lift from overdriving the speaker. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
enum { TB = 1024, TN = 2 * TB, TTAPS = 2048, TSETS = 6, TPARTS = TTAPS / TB, TMS = 48, TAHEAD = 768, LAHEAD = 96, LHOLD = 20 };
struct bq { double b0, b1, b2, a1, a2, z1, z2; };
struct lim { double in, ceil, d[LAHEAD], gain, step; int front, held, rel, release; };
struct comp { double in, tdb, tpow, slope, mindb, min, fast, bg, lvl, gain, d[TAHEAD]; int front; };
struct mbcl_p { float invol, fc[3], band[4][7], full[3]; }; /* band: comp in, ratio, thresh, gain min; lim in, thresh, release */
struct tune {
	float (*hr)[TPARTS][TN], (*hi)[TPARTS][TN]; float xr[TPARTS][TN], xi[TPARTS][TN], in[TN]; int head, set;
	struct bq tone[3], lo[3][2], hi_[3][2], ap[3]; struct comp c[4]; struct lim l[4], full; double ing;
	double band[4][TB + TMS]; float qi[TB + TMS], qo[TB + 2 * TMS]; int ni, no; int tset[3];
	float wr[TB], wi[TB];
};
static double db2(double d) { return pow(10, d / 20); }
static double cl(double v, double a, double b) { return v < a ? a : v > b ? b : v; }
static inline double bqs(struct bq *f, double x) {
	double y = f->b0 * x + f->z1; f->z1 = f->b1 * x - f->a1 * y + f->z2; f->z2 = f->b2 * x - f->a2 * y; return y;
}
static void bqrun(struct bq *f, double *x, int n) { struct bq q = *f; for (int i = 0; i < n; i++) x[i] = bqs(&q, x[i]); *f = q; }
static void bqset(struct bq *f, double b0, double b1, double b2, double a1, double a2) { f->b0 = b0; f->b1 = b1; f->b2 = b2; f->a1 = a1; f->a2 = a2; }
static void bqdesign(struct bq *f, double fc, int kind) { /* 0 low, 1 high, 2 allpass; Butterworth */
	double w = 2 * M_PI * fc / 48000, c = cos(w), al = sin(w) / M_SQRT2, a0 = 1 + al, a1 = -2 * c / a0, a2 = (1 - al) / a0;
	if (kind == 2) bqset(f, a2, a1, 1, a1, a2);
	else if (kind) bqset(f, (1 + c) / 2 / a0, -(1 + c) / a0, (1 + c) / 2 / a0, a1, a2);
	else bqset(f, (1 - c) / 2 / a0, (1 - c) / a0, (1 - c) / 2 / a0, a1, a2);
}
/* bass (shelf, 200 Hz), mid (peak, 2 kHz), treble (shelf, 6 kHz): the vendor's own user EQ, -6..6 dB. A cut is the lift upside down. */
static void tune_tone(struct tune *t, int bass, int mid, int treble) {
	int g[3] = {bass, mid, treble}; double fc[3] = {200, 2000, 6000}, r = 1.4142;
	for (int i = 0; i < 3; i++) {
		int d = g[i] < -6 ? -6 : g[i] > 6 ? 6 : g[i]; if (d == t->tset[i]) continue;
		t->tset[i] = d;
		double k = tan(M_PI * fc[i] / 48000), k2 = k * k, v = db2(abs(d)), s = sqrt(v) * r, n[3], e[3];
		if (i == 0) { n[0] = 1 + s * k + v * k2; n[1] = 2 * (v * k2 - 1); n[2] = 1 - s * k + v * k2; }
		else if (i == 1) { n[0] = 1 + v * k + k2; n[1] = 2 * (k2 - 1); n[2] = 1 - v * k + k2; }
		else { n[0] = v + s * k + k2; n[1] = 2 * (k2 - v); n[2] = v - s * k + k2; }
		double q = i == 1 ? 1 : r; e[0] = 1 + q * k + k2; e[1] = 2 * (k2 - 1); e[2] = 1 - q * k + k2;
		double *a = d >= 0 ? n : e, *b = d >= 0 ? e : n;
		bqset(&t->tone[i], a[0] / b[0], a[1] / b[0], a[2] / b[0], b[1] / b[0], b[2] / b[0]);
	}
}
static void fft(const struct tune *t, float *re, float *im) {
	for (int i = 1, j = 0; i < TN; i++) { int b = TN >> 1; for (; j & b; b >>= 1) j ^= b; j ^= b;
		if (i < j) { float x = re[i]; re[i] = re[j]; re[j] = x; x = im[i]; im[i] = im[j]; im[j] = x; } }
	for (int n = 2; n <= TN; n <<= 1) { int h = n / 2, st = TN / n;
		for (int a = 0; a < TN; a += n) for (int k = 0; k < h; k++) {
			float wr = t->wr[k * st], wi = t->wi[k * st], *pr = re + a + k, *pi = im + a + k;
			float xr = pr[h] * wr - pi[h] * wi, xi = pr[h] * wi + pi[h] * wr;
			pr[h] = pr[0] - xr; pi[h] = pi[0] - xi; pr[0] += xr; pi[0] += xi; } }
}
static void fir_out(struct tune *t, int set, float *y) {
	static float ar[TN], ai[TN]; memset(ar, 0, sizeof ar); memset(ai, 0, sizeof ai);
	for (int p = 0; p < TPARTS; p++) { float *xr = t->xr[(t->head + p) % TPARTS], *xi = t->xi[(t->head + p) % TPARTS], *hr = t->hr[set][p], *hi = t->hi[set][p];
		for (int k = 0; k < TN; k++) { ar[k] += xr[k] * hr[k] - xi[k] * hi[k]; ai[k] += xr[k] * hi[k] + xi[k] * hr[k]; } }
	fft(t, ai, ar); /* swapped parts: the inverse */
	for (int i = 0; i < TB; i++) y[i] = ar[TB + i] / TN;
}
static void fir(struct tune *t, float *x, int set) {
	static float z[TB]; memmove(t->in, t->in + TB, TB * sizeof *x); memcpy(t->in + TB, x, TB * sizeof *x);
	t->head = (t->head + TPARTS - 1) % TPARTS; float *r = t->xr[t->head], *i_ = t->xi[t->head];
	memcpy(r, t->in, sizeof t->in); memset(i_, 0, sizeof t->in); fft(t, r, i_); fir_out(t, t->set, x);
	if (set != t->set) { fir_out(t, set, z); for (int i = 0; i < TB; i++) x[i] += (z[i] - x[i]) * (i + 1) / TB; t->set = set; } /* fade to the new filter */
}
/* a slow leveller: power per ms, held in pauses, 16 ms of look-ahead */
static void comp(struct comp *c, double *x, int n) {
	for (int b = 0; b < n; b += TMS) { double p = 0, *k = x + b;
		for (int i = 0; i < TMS; i++) { k[i] *= c->in; p += k[i] * k[i]; }
		p /= TMS; c->fast += 0.0104167 * (p - c->fast); c->bg += (c->fast >= c->bg ? 4.16667e-5 : 4.16667e-4) * (c->fast - c->bg);
		if (c->fast > 0.000144 * c->bg) c->lvl += (p > c->lvl ? 0.0229167 : 0.00229167) * (p - c->lvl);
		double want = 1; if (c->lvl > c->tpow) { double d = c->slope * (c->tdb - 10 * log10(c->lvl)); want = d <= c->mindb ? c->min : db2(d); }
		c->gain += 0.00152778 * (want - c->gain);
		for (int i = 0; i < TMS; i++) { double u = k[i]; k[i] = c->gain * c->d[c->front]; c->d[c->front] = u; if (++c->front == TAHEAD) c->front = 0; } }
}
/* a peak limiter with 2 ms of look-ahead: down at once, held, then a straight-line release */
static void limiter(struct lim *l, double *x, int n) {
	for (int i = 0; i < n; i++) { double v = x[i] * l->gain * l->in, a = fabs(v); x[i] = l->d[l->front]; l->d[l->front] = v;
		if (a > l->ceil) { double r = l->ceil / a, st = (1 - r) / LAHEAD, f = r; l->gain *= r;
			for (int k = 0, j = l->front; k < LAHEAD; k++, f += st) { l->d[j] *= f; if (--j < 0) j = LAHEAD - 1; }
			l->held = 1; l->rel = 0; l->step = (1 - l->gain) / l->release;
		} else if (l->held) { if (l->held >= LHOLD) { l->held = 0; l->rel = 1; l->gain += l->step; } else l->held++; }
		else if (l->rel) { l->gain += l->step; if (l->rel >= l->release) { l->rel = 0; l->gain = 1; l->step = 0; } else l->rel++; }
		if (++l->front == LAHEAD) l->front = 0; }
}
static void limset(struct lim *l, const float *p) { l->in = db2(cl(p[0], -10, 10)); l->ceil = db2(cl(p[1], -15, 0)); l->release = (int)(cl(p[2] / 1000, 0.18, 0.4) * 48000); }
static void tune_reset(struct tune *t) {
	struct bq *all[] = {t->tone, t->lo[0], t->hi_[0], t->ap}; int n[] = {3, 6, 6, 3};
	for (int k = 0; k < 4; k++) for (int i = 0; i < n[k]; i++) all[k][i].z1 = all[k][i].z2 = 0;
	memset(t->xr, 0, sizeof t->xr); memset(t->xi, 0, sizeof t->xi); memset(t->in, 0, sizeof t->in);
	for (int i = 0; i < 4; i++) { struct comp *c = &t->c[i]; c->fast = c->bg = c->lvl = 0.01; c->gain = 1; c->front = 0; memset(c->d, 0, sizeof c->d); }
	for (int i = 0; i < 5; i++) { struct lim *l = i < 4 ? &t->l[i] : &t->full; memset(l->d, 0, sizeof l->d); l->gain = 1; l->step = 0; l->front = l->held = l->rel = 0; }
	t->ni = 0; t->no = TMS - 1; memset(t->qo, 0, sizeof t->qo);
}
/* NULL with a reason if the file is missing or looks wrong; the caller then plays without tuning */
static struct tune *tune_load(const char *path, const char **why) {
	static float taps[TSETS][TTAPS]; struct mbcl_p p; char magic[9] = "", extra; FILE *f = fopen(path, "rb");
	*why = "no file"; if (!f) return NULL;
	int ok = fread(magic, 1, 8, f) == 8 && !strcmp(magic, "DOTTUNE1") && fread(taps, sizeof taps, 1, f) == 1 && fread(&p, sizeof p, 1, f) == 1 && fread(&extra, 1, 1, f) == 0;
	fclose(f); *why = "not a tuning file"; if (!ok) return NULL;
	*why = "numbers out of range";
	/* written so that a NaN fails too */
	for (int s = 0; s < TSETS; s++) for (int i = 0; i < TTAPS; i++) if (!(taps[s][i] > -16 && taps[s][i] < 16)) return NULL;
	if (!(p.fc[0] >= 40 && p.fc[0] < p.fc[1] && p.fc[1] < p.fc[2] && p.fc[2] < 20000 && p.invol >= -15 && p.invol <= 20)) return NULL;
	for (int b = 0; b < 4; b++) if (!(p.band[b][1] >= 1 && p.band[b][1] <= 20 && p.band[b][2] >= -90 && p.band[b][2] <= 0 && p.band[b][3] >= -60 && p.band[b][3] <= 0 && p.band[b][5] <= 0)) return NULL;
	if (!(p.full[1] >= -15 && p.full[1] <= 0)) return NULL;
	struct tune *t = calloc(1, sizeof *t); if (t) { t->hr = calloc(TSETS, sizeof *t->hr); t->hi = calloc(TSETS, sizeof *t->hi); }
	*why = "memory"; if (!t || !t->hr || !t->hi) return NULL;
	for (int k = 0; k < TB; k++) { t->wr[k] = cos(2 * M_PI * k / TN); t->wi[k] = -sin(2 * M_PI * k / TN); }
	for (int s = 0; s < TSETS; s++) for (int q = 0; q < TPARTS; q++) { memcpy(t->hr[s][q], taps[s] + q * TB, TB * sizeof(float)); fft(t, t->hr[s][q], t->hi[s][q]); }
	t->ing = db2(p.invol);
	for (int i = 0; i < 3; i++) { for (int k = 0; k < 2; k++) { bqdesign(&t->lo[i][k], p.fc[i], 0); bqdesign(&t->hi_[i][k], p.fc[i], 1); } t->tone[i].b0 = 1; }
	bqdesign(&t->ap[0], p.fc[1], 2); bqdesign(&t->ap[1], p.fc[2], 2); bqdesign(&t->ap[2], p.fc[2], 2);
	for (int b = 0; b < 4; b++) { struct comp *c = &t->c[b]; float *q = p.band[b];
		c->in = db2(cl(q[0], -20, 15)); c->tdb = q[2]; c->tpow = pow(10, q[2] / 10); c->slope = 1 - 1 / q[1]; c->mindb = q[3]; c->min = db2(q[3]); limset(&t->l[b], q + 4); }
	limset(&t->full, p.full); tune_reset(t); return t;
}
/* which filter for a total attenuation in dB, by the vendor's music volume table and its 50..100 % steps */
static int tune_set(float db) { return db <= -20 ? 0 : db <= -13 ? 1 : db <= -11 ? 2 : db <= -8 ? 3 : db <= -4 ? 4 : 5; }
/* one block in place, full scale at +-1; comes out about 21 ms late */
static void tune_run(struct tune *t, float *x, int set) {
	for (int k = 0; k < 3; k++) if (t->tset[k] || t->tone[k].z1 || t->tone[k].z2) { struct bq q = t->tone[k]; for (int i = 0; i < TB; i++) x[i] = bqs(&q, x[i]); t->tone[k] = q; }
	fir(t, x, set);
	memcpy(t->qi + t->ni, x, TB * sizeof *x); t->ni += TB; int n = t->ni / TMS * TMS; double *b0 = t->band[0], *b1 = t->band[1], *b2 = t->band[2], *b3 = t->band[3];
	for (int i = 0; i < n; i++) b3[i] = t->qi[i] * t->ing;
	double *b[4] = {b0, b1, b2, b3};
	for (int s = 0; s < 3; s++) { memcpy(b[s], b3, n * sizeof *b3); for (int k = 0; k < 2; k++) { bqrun(&t->lo[s][k], b[s], n); bqrun(&t->hi_[s][k], b3, n); } }
	bqrun(&t->ap[0], b0, n); bqrun(&t->ap[1], b0, n); bqrun(&t->ap[2], b1, n);
	for (int k = 0; k < 4; k++) { comp(&t->c[k], b[k], n); limiter(&t->l[k], b[k], n); }
	for (int i = 0; i < n; i++) b0[i] += b1[i] + b2[i] + b3[i];
	limiter(&t->full, b0, n);
	for (int i = 0; i < n; i++) t->qo[t->no + i] = b0[i];
	t->no += n; t->ni -= n; memmove(t->qi, t->qi + n, t->ni * sizeof *x);
	memcpy(x, t->qo, TB * sizeof *x); t->no -= TB; memmove(t->qo, t->qo + TB, t->no * sizeof *x);
}
