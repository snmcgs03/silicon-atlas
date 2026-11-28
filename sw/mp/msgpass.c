// msgpass.c : message passing around a ring of harts (Volume 5). Hart h writes an 8-word message for
// hart h+1 and then sets a flag with release ordering (fence rw,w; sw). The receiver spins on the flag,
// orders its reads after it (fence r,rw) and checks every word. Without the fences RVWMO would allow the
// receiver to see the flag before the data.
#include "mp.h"
#define ROUNDS 40
#define WORDS 8
static volatile uint32_t box[NHARTS][WORDS];
static volatile uint32_t full[NHARTS];             // box[h] holds a message for hart h
static volatile uint32_t errors;
static barrier_t bar;

int test(uint32_t h) {
  uint32_t s = 0, to = (h + 1) % NHARTS, from = (h + NHARTS - 1) % NHARTS;
  barrier(&bar, &s);
  for (uint32_t r = 0; r < ROUNDS; r++) {
    while (full[to]) ;                              // previous message taken
    fence();
    for (int w = 0; w < WORDS; w++) box[to][w] = (h << 24) | (r << 8) | w;
    store_release(&full[to], 1);
    while (!full[h]) ;                              // receive
    __asm__ volatile("fence r, rw" ::: "memory");
    for (int w = 0; w < WORDS; w++)
      if (box[h][w] != ((from << 24) | (r << 8) | w)) amoadd(&errors, 1);
    store_release(&full[h], 0);
  }
  barrier(&bar, &s);
  if (h) return 0;
  puts_("ring of "); putu(NHARTS); puts_(" harts, "); putu(ROUNDS); puts_(" rounds of "); putu(WORDS);
  puts_("-word messages, wrong words received: "); putu(errors); puts_("\n");
  return errors != 0;
}
