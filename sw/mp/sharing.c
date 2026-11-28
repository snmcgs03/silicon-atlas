// sharing.c : false sharing (Volume 5). Every hart increments its own private counter ITER times.
//   packed  the counters are neighbours in one 16-byte line: each increment needs the line in M,
//           so the line moves from cache to cache on almost every store
//   padded  each counter has a line of its own: after the first miss every increment hits
// The code is identical; only the data layout differs. Hart 0 prints the cycles each version took.
#include "mp.h"
#define ITER 400
static volatile uint32_t packed[NHARTS] __attribute__((aligned(LINE)));
static struct { volatile uint32_t v; uint32_t pad[LINE / 4 - 1]; } padded[NHARTS] __attribute__((aligned(LINE)));
static barrier_t bar;

int test(uint32_t h) {
  uint32_t s = 0, t0, t1, t2;
  barrier(&bar, &s);
  t0 = rdcycle();
  for (int i = 0; i < ITER; i++) packed[h] = packed[h] + 1;
  barrier(&bar, &s);
  t1 = rdcycle();
  for (int i = 0; i < ITER; i++) padded[h].v = padded[h].v + 1;
  barrier(&bar, &s);
  t2 = rdcycle();
  if (h) return 0;
  int bad = 0;
  for (int k = 0; k < NHARTS; k++) bad |= packed[k] != ITER || padded[k].v != ITER;
  puts_("harts "); putu(NHARTS); puts_(", "); putu(ITER); puts_(" increments each\n");
  puts_("  packed (one line)   cycles "); putu(t1 - t0); puts_("\n");
  puts_("  padded (own lines)  cycles "); putu(t2 - t1); puts_("\n");
  return bad;
}
