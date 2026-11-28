// coremark_main.c : CoreMark on the SoC (Volume 6). Hart 0 runs the benchmark; other harts idle.
// Built by tests/run_soc_coremark.sh with CoreMark's main renamed to cm_main. The hardware performance
// counters (mhpmcounter3-6) count instruction-fetch wait cycles, data wait cycles, loads and stores around it.
#include "mp.h"
int cm_main(void);
int test(uint32_t h) {
  if (h) return 0;
  uint32_t c0, i0, c1, i1, fw, dw, ld, st;
  __asm__ volatile("csrw mhpmevent3, %0\n csrw mhpmevent4, %1\n csrw mhpmevent5, %2\n csrw mhpmevent6, %3\n"
                   "csrw mhpmcounter3, x0\n csrw mhpmcounter4, x0\n csrw mhpmcounter5, x0\n csrw mhpmcounter6, x0"
                   :: "r"(1), "r"(2), "r"(3), "r"(4));
  __asm__ volatile("csrr %0, mcycle\n csrr %1, minstret" : "=r"(c0), "=r"(i0));
  int r = cm_main();
  __asm__ volatile("csrr %0, mcycle\n csrr %1, minstret" : "=r"(c1), "=r"(i1));
  __asm__ volatile("csrr %0, mhpmcounter3\n csrr %1, mhpmcounter4\n csrr %2, mhpmcounter5\n csrr %3, mhpmcounter6"
                   : "=r"(fw), "=r"(dw), "=r"(ld), "=r"(st));
  puts_("HPM cycles "); putu(c1 - c0); puts_(" instret "); putu(i1 - i0); puts_(" fetch-wait "); putu(fw);
  puts_(" data-wait "); putu(dw); puts_(" loads "); putu(ld); puts_(" stores "); putu(st); puts_("\n");
  return r != 0;
}
