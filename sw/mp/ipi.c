// ipi.c : inter-processor interrupts through the CLINT (Volume 5). A token goes round the ring of harts
// ROUNDS times. A hart sleeps in WFI with only the machine software interrupt enabled; the previous
// hart wakes it by writing 1 to its msip register (0x0200_0000 + 4*h). The handler clears its own msip.
#include "mp.h"
#define ROUNDS 20
static volatile uint32_t token, woken[NHARTS];
static barrier_t bar;

void handle_trap(uint32_t cause, uint32_t epc) {
  (void)epc;
  uint32_t h = hartid();
  if (cause == 0x80000003u) { REG32(CLINT_MSIP(h)) = 0; woken[h]++; return; }   // machine software interrupt
  exit_(90 + h);
}

int test(uint32_t h) {
  uint32_t s = 0;
  __asm__ volatile("csrw mie, %0" :: "r"(1u << 3));          // MSIE only
  __asm__ volatile("csrs mstatus, %0" :: "r"(1u << 3));      // MIE
  barrier(&bar, &s);
  uint32_t seen = 0;
  if (h == 0) REG32(CLINT_MSIP(0)) = 1;                      // start: interrupt myself
  for (uint32_t r = 0; r < ROUNDS; r++) {
    while (woken[h] == seen) __asm__ volatile("wfi");
    seen = woken[h];
    amoadd(&token, 1);
    REG32(CLINT_MSIP((h + 1) % NHARTS)) = 1;                 // wake the next hart
  }
  __asm__ volatile("csrc mstatus, %0" :: "r"(1u << 3));
  barrier(&bar, &s);
  if (h) return 0;
  puts_("token passed "); putu(token); puts_(" times by IPI (expected "); putu(ROUNDS * NHARTS); puts_(")\n");
  return token != ROUNDS * NHARTS;
}
