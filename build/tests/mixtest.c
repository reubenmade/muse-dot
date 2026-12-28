/* Runs the mixer's music path without a sound card. mixtest PLAN < s16 stereo 44.1k > s16 stereo 96k
 * PLAN is "block:command,..." e.g. "100:tune 0 0 0 0,200:vol 5". Needs /run/dot and /var/lib/dot/tuning.bin. */
#define main real_main
#include "../dotpcm/dot-pcm.c"
#undef main
int main(int c, char **v) {
	static struct src m; static float o[OP * 2]; static short out[OP * 2]; char plan[999] = ""; float vol = 1, vn = 1; int n = 0, quiet = 0; static short in[941 * 2];
	if (c > 1) snprintf(plan, sizeof plan, "%s", v[1]);
	mkdir("/run/dot", 0755); src_open(&m, "/run/dot/music", 2, 44100, 44100 / 5); music_open();
	for (; quiet < 60; n++) { int got = 0;
		if (!feof(stdin) && (got = fread(in, 4, 941, stdin)) > 0) { if (write(m.fd, in, got * 4) != got * 4) return 2; } else quiet++;
		char *p = plan; while (p && *p) { int at, x, q[4]; char *k = strchr(p, ':'); at = atoi(p);
			if (at == n && k) { if (sscanf(k + 1, "vol %d", &x) == 1) vol = x ? powf(10, -(20 - x) * 1.7f / 20) : 0;
				if (sscanf(k + 1, "tune %d %d %d %d", q, q + 1, q + 2, q + 3) == 4) { M.on = q[0]; memcpy(M.tone, q + 1, 12); } 
				if (sscanf(k + 1, "air %d", &x) == 1) { char a[20]; int l = sprintf(a, "%d.0\n", x); if (write(M.fd, a, l) != l) return 3; } }
			p = strchr(p, ','); if (p) p++; }
		src_read(&m); memset(o, 0, sizeof o); music(&m, o, vn, vol, 1, 1); vn = vol;
		for (int i = 0; i < OP * 2; i++) out[i] = clip(limit(o[i]));
		fwrite(out, 4, OP, stdout); }
	(void)mix; (void)rec; return 0;
}
