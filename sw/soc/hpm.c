// hpm.c : the hardware performance counters (mhpmcounter3-6, mhpmevent3-6) on the SoC.
// An assembly loop with exactly N loads, N stores, N AMOs and N taken/not-taken branches must count exactly N
// of each; then the data-wait counter must be non-zero (the loop misses in the L1 at least once).
#include "mp.h"
#define N 100
static volatile uint32_t buf[4], cnt;
int test(uint32_t h) {
  if (h) return 0;
  uint32_t ld, st, br, am, wt;
  __asm__ volatile(
    "csrw mhpmevent3, %[e3]\n csrw mhpmevent4, %[e4]\n csrw mhpmevent5, %[e5]\n csrw mhpmevent6, %[e6]\n"
    "csrw mhpmcounter3, x0\n csrw mhpmcounter4, x0\n csrw mhpmcounter5, x0\n csrw mhpmcounter6, x0\n"
    "li t0, %[n]\n li t2, 1\n"
    "1: lw t1, 0(%[b])\n sw t1, 4(%[b])\n amoadd.w x0, t2, (%[c])\n addi t0, t0, -1\n bnez t0, 1b\n"
    "csrr %[ld], mhpmcounter3\n csrr %[st], mhpmcounter4\n csrr %[br], mhpmcounter5\n csrr %[am], mhpmcounter6\n"
    : [ld] "=&r"(ld), [st] "=&r"(st), [br] "=&r"(br), [am] "=&r"(am)
    : [e3] "r"(3), [e4] "r"(4), [e5] "r"(5), [e6] "r"(6), [n] "i"(N), [b] "r"(buf), [c] "r"(&cnt)
    : "t0", "t1", "t2", "memory");
  __asm__ volatile("csrw mhpmevent3, %0\n csrw mhpmcounter3, x0" :: "r"(2));        // data-access wait cycles
  for (int i = 0; i < 64; i++) buf[i & 3] += (uint32_t)i;
  __asm__ volatile("csrr %0, mhpmcounter3" : "=r"(wt));
  puts_("hpm: loads "); putu(ld); puts_(" stores "); putu(st); puts_(" branches "); putu(br);
  puts_(" atomics "); putu(am); puts_(" data-wait cycles "); putu(wt); puts_("\n");
  return !(ld == N && st == N && br == N && am == N && wt > 0 && cnt == N);
}
