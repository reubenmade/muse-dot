/* tunetest TUNING SET BASS MID TREBLE < f32 mono 48k > f32: runs the tuning alone. With SET "time", measures its speed instead. */
#include "tune.h"
#include <time.h>
int main(int c, char **v) {
	const char *why; struct tune *t = c > 1 ? tune_load(v[1], &why) : NULL; float x[TB];
	if (!t) { fprintf(stderr, "%s\n", c > 1 ? why : "usage"); return 1; }
	if (!strcmp(v[2], "time")) { struct timespec a, b; double worst = 0, all = 0; int n = 1000; tune_tone(t, 3, 0, 3);
		for (int k = 0; k < n; k++) { for (int i = 0; i < TB; i++) x[i] = (k / 100 & 1) ? 0 : (rand() / (float)RAND_MAX - 0.5f); clock_gettime(CLOCK_MONOTONIC, &a); tune_run(t, x, k / 10 % 6); clock_gettime(CLOCK_MONOTONIC, &b);
			double d = (b.tv_sec - a.tv_sec) * 1e3 + (b.tv_nsec - a.tv_nsec) / 1e6; all += d; if (d > worst) worst = d; }
		printf("average %.2f ms, worst %.2f ms, of 21.3 ms per block\n", all / n, worst); return 0; }
	int s = atoi(v[2]); t->set = s; tune_tone(t, atoi(v[3]), atoi(v[4]), atoi(v[5]));
	while (fread(x, sizeof x, 1, stdin) == 1) { tune_run(t, x, s); fwrite(x, sizeof x, 1, stdout); }
}
