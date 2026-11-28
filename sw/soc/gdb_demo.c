// gdb_demo.c : a program to debug with GDB through OpenOCD and JTAG (tests/run_soc_openocd.sh, Volume 6).
// Hart 0 calls tick() forever; GDB sets a software breakpoint on tick, reads and writes `counter`, steps,
// and checks that the program saw the value it wrote (`seen`).
#include "soc.h"
volatile uint32_t counter, seen;
__attribute__((noinline)) void tick(uint32_t i) { counter += 1; if (counter > 5000) seen = counter; (void)i; }
int test(uint32_t h) {
  if (h) { while (1) __asm__ volatile("wfi"); }
  puts_("gdb_demo: running\n");
  REG32(GPIO_OUT) = 1u << 13;                             // the testbench lets OpenOCD connect now
  for (uint32_t i = 0;; i++) tick(i);
}
