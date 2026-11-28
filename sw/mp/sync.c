// sync.c : four ways to make a shared counter correct (Volume 5). Every hart adds ITER to each counter.
//   amo     one amoadd.w per increment (the hardware does read-modify-write atomically)
//   lrsc    lr.w / add / sc.w, retried until the store-conditional succeeds
//   spin    a test-and-test-and-set spinlock (amoswap.w.aq to take, fence + sw to release) around c++
//   ticket  a ticket lock (amoadd.w for the ticket, spin on now_serving): first come, first served
// Expected: each counter == NHARTS * ITER. The plain counter (no synchronization) usually loses updates.
#include "mp.h"
#define ITER 300
static volatile uint32_t c_amo, c_lrsc, c_spin, c_ticket, c_plain;
static volatile uint32_t spin_lock;
static volatile uint32_t next_ticket, now_serving;
static barrier_t bar;

static void spin_acquire(volatile uint32_t *l) {
  for (;;) {
    while (*l) ;                                   // test (read-only spinning stays in the local cache)
    if (amoswap_aq(l, 1) == 0) return;             // and set
  }
}
static void spin_release(volatile uint32_t *l) { store_release(l, 0); }

int test(uint32_t h) {
  uint32_t s = 0;
  barrier(&bar, &s);
  for (int i = 0; i < ITER; i++) amoadd(&c_amo, 1);
  for (int i = 0; i < ITER; i++) { uint32_t v; do v = lr(&c_lrsc); while (sc(&c_lrsc, v + 1)); }
  for (int i = 0; i < ITER; i++) { spin_acquire(&spin_lock); c_spin = c_spin + 1; spin_release(&spin_lock); }
  for (int i = 0; i < ITER; i++) {
    uint32_t t = amoadd(&next_ticket, 1);
    while (now_serving != t) ;
    fence();
    c_ticket = c_ticket + 1;
    store_release(&now_serving, t + 1);
  }
  for (int i = 0; i < ITER; i++) c_plain = c_plain + 1;      // racy on purpose
  barrier(&bar, &s);
  if (h) return 0;
  uint32_t want = NHARTS * ITER;
  puts_("harts "); putu(NHARTS); puts_(", expected "); putu(want); puts_("\n");
  puts_("  amoadd.w        "); putu(c_amo);    puts_("\n");
  puts_("  lr.w/sc.w       "); putu(c_lrsc);   puts_("\n");
  puts_("  spinlock        "); putu(c_spin);   puts_("\n");
  puts_("  ticket lock     "); putu(c_ticket); puts_("\n");
  puts_("  no lock (racy)  "); putu(c_plain);  puts_("\n");
  return (c_amo != want) | (c_lrsc != want) << 1 | (c_spin != want) << 2 | (c_ticket != want) << 3;
}
