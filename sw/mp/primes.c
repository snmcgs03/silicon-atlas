// primes.c : parallel speed-up and load balance (Volume 5). Count the primes below LIMIT by trial division.
//   static   hart h takes h, h+N, h+2N, ... With N even, hart 0 gets every even number (rejected at once)
//            and the odd harts get all the real work: the harts finish at very different times.
//   dynamic  harts take the next CHUNK numbers from a shared counter (one amoadd.w per chunk) until none
//            are left: whoever is free takes more, so the work evens out.
// Each hart counts into a private variable and adds it to the total once. Hart 0 prints the cycles of
// each version (from the barrier before to the barrier after: the slowest hart decides).
#include "mp.h"
#define LIMIT 3000
#define CHUNK 16
static volatile uint32_t total_s, total_d, next;
static barrier_t bar;

static int is_prime(uint32_t n) {
  if (n < 2) return 0;
  for (uint32_t d = 2; d * d <= n; d++) if (n % d == 0) return 0;
  return 1;
}
int test(uint32_t h) {
  uint32_t s = 0, t0, t1, t2, mine = 0;
  barrier(&bar, &s);
  t0 = rdcycle();
  for (uint32_t n = h; n < LIMIT; n += NHARTS) mine += is_prime(n);
  amoadd(&total_s, mine);
  barrier(&bar, &s);
  t1 = rdcycle();
  mine = 0;
  for (;;) {
    uint32_t start = amoadd(&next, CHUNK);
    if (start >= LIMIT) break;
    for (uint32_t n = start; n < start + CHUNK && n < LIMIT; n++) mine += is_prime(n);
  }
  amoadd(&total_d, mine);
  barrier(&bar, &s);
  t2 = rdcycle();
  if (h) return 0;
  puts_("primes below "); putu(LIMIT); puts_(" on "); putu(NHARTS); puts_(" harts: "); putu(total_s); puts_(", "); putu(total_d); puts_("\n");
  puts_("  static round-robin  cycles "); putu(t1 - t0); puts_("\n");
  puts_("  dynamic chunks      cycles "); putu(t2 - t1); puts_("\n");
  return total_s != 430 || total_d != 430;
}
