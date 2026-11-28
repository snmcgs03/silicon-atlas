// litmus.c : memory-model litmus tests on harts 0 and 1 (Volume 5). Each test runs ITER times, the two
// harts started together by a barrier; every outcome is counted.
//   SB  (store buffering)   h0: x=1; r0=y        h1: y=1; r1=x        r0=r1=0 allowed by RVWMO, not by SC
//   MP  (message passing)   h0: d=1; f=1         h1: r0=f; r1=d       r0=1,r1=0 allowed by RVWMO, not by SC
//   LB  (load buffering)    h0: r0=x; y=1        h1: r1=y; x=1        r0=r1=1 allowed by RVWMO, not by SC
// Each again with fences (SB: fence rw,rw; MP: fence w,w / fence r,r; LB: fence r,w): the relaxed outcome
// is then forbidden, and seeing it once fails the run.
// Synchronisation (as litmus tools do it): hart 0 publishes a start time a little in the future; after the
// barrier both harts spin on the shared time CSR (rdtime reads the one mtime) until that time plus their own
// offset. The relative offset sweeps -20..+20 clocks over the iterations, so the two harts' accesses meet at
// every relative timing, including truly simultaneous ones. An in-order core that completes every access in
// order (this cluster) is sequentially consistent: it never shows the relaxed outcomes, which is allowed.
#include "mp.h"
#define ITER 400
static volatile uint32_t x, y, d, f, r0v, r1v, t_go;
static inline uint32_t rdtime(void) { uint32_t t; __asm__ volatile("rdtime %0" : "=r"(t)); return t; }
static uint32_t cnt[6][4];                          // [test][outcome r0*2+r1]
static barrier_t bar;
#define F(s) __asm__ volatile(s ::: "memory")

static void run(int t, uint32_t h) {
  uint32_t r;
  switch (t) {
    case 0: if (h == 0) { x = 1; r = y; r0v = r; } else { y = 1; r = x; r1v = r; } break;
    case 1: if (h == 0) { x = 1; F("fence rw, rw"); r = y; r0v = r; } else { y = 1; F("fence rw, rw"); r = x; r1v = r; } break;
    case 2: if (h == 0) { d = 1; f = 1; } else { r = f; r0v = r; r = d; r1v = r; } break;
    case 3: if (h == 0) { d = 1; F("fence w, w"); f = 1; } else { r = f; F("fence r, r"); r0v = r; r = d; r1v = r; } break;
    case 4: if (h == 0) { r = x; y = 1; r0v = r; } else { r = y; x = 1; r1v = r; } break;
    case 5: if (h == 0) { r = x; F("fence r, w"); y = 1; r0v = r; } else { r = y; F("fence r, w"); x = 1; r1v = r; } break;
  }
}
static const char *name[6] = {"SB        ", "SB+fences ", "MP        ", "MP+fences ", "LB        ", "LB+fences "};
static const int relaxed[6] = {0, 0, 2, 2, 3, 3};   // outcome index r0*2+r1 that SC forbids

int test(uint32_t h) {
  uint32_t s = 0;
  for (int t = 0; t < 6; t++)
    for (int i = 0; i < ITER; i++) {
      if (h == 0) { x = y = d = f = 0; r0v = r1v = 0; t_go = rdtime() + 300; }
      barrier(&bar, &s);
      int32_t rel = (int32_t)((i * 13) % 41) - 20;                         // hart 1 relative to hart 0
      uint32_t go = t_go + (h == 0 ? (rel < 0 ? -rel : 0) : (rel > 0 ? rel : 0));
      while ((int32_t)(rdtime() - go) < 0) ;
      if (h < 2) run(t, h);
      barrier(&bar, &s);
      if (h == 0) cnt[t][(r0v ? 2 : 0) | (r1v ? 1 : 0)]++;
    }
  if (h) return 0;
  int bad = 0;
  puts_("test        r0r1=00   01   10   11   relaxed outcome\n");
  for (int t = 0; t < 6; t++) {
    puts_(name[t]);
    for (int o = 0; o < 4; o++) { puts_("  "); putu(cnt[t][o]); }
    puts_("   "); putu(cnt[t][relaxed[t]]);
    if ((t & 1) && cnt[t][relaxed[t]]) { bad = 1; puts_("  FORBIDDEN"); }
    puts_("\n");
  }
  return bad;
}
