/* host check of the alert sounds: level, clipping, clicks. Builds the same functions the mixer uses. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "alert.inc"
int main(void) { for (int k = 1; k <= 2; k++) for (int from = 0; from <= 30; from += 30) { double pk = 0, sq = 0, jump = 0, last = 0; int n = 96000 * 3;
	for (int i = 0; i < n; i++) { double x = alert(k, from + i / 96000.0) * 24000; if (fabs(x) > pk) pk = fabs(x); if (i && fabs(x - last) > jump) jump = fabs(x - last); sq += x * x; last = x; }
	printf("kind %d from %2ds: peak %.0f rms %.0f biggest step %.0f\n", k, from, pk, sqrt(sq / n), jump); } }
