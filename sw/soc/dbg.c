// dbg.c : the program the JTAG debug test runs against (Volume 6; tb_soc +jtag_test drives the debugger side).
//   hart 0: sets GPIO OUT[14] ("running"), spins in a 3-instruction loop on FLAG with a1 = 0; when the debugger
//           sets FLAG (through system bus access) it leaves the loop, executes EBREAK (the debugger has set
//           dcsr.ebreakm, so the hart halts and the debugger moves dpc past it), then checks that a1 holds the
//           value the debugger wrote while the hart was halted.
//   other harts: count in CNT[h] until FLAG is set; the debugger reads hart 1's count twice through system bus
//           access (a coherent read of a line that is dirty in hart 1's L1) and checks that it moves while hart 0
//           is halted.
#include "soc.h"
// mailbox 64 KiB below the top of RAM (0x800F_0000 with 1 MiB); the testbench gets the same address (+mbox)
#ifndef RAM_BASE
#define RAM_BASE 0x80000000u
#endif
#ifndef RAM_SIZE
#define RAM_SIZE 0x00100000u
#endif
#define MBOX (RAM_BASE + RAM_SIZE - 0x10000u)
#define FLAG ((volatile uint32_t *)(MBOX + 0x00u))
#define CNT  ((volatile uint32_t *)(MBOX + 0x40u))        // one line away from FLAG
int test(uint32_t h) {
  if (h) { while (*FLAG == 0) CNT[16 * h]++; return 0; }
  REG32(GPIO_OUT) = 1u << 14;
  uint32_t v;
  __asm__ volatile(
    "  li   a1, 0\n"
    "1: lw   t0, 0(%1)\n"
    "   addi t1, t1, 1\n"
    "   beqz t0, 1b\n"
    "   ebreak\n"                                       // halts (dcsr.ebreakm); the debugger skips it
    "   mv   %0, a1\n"
    : "=r"(v) : "r"(FLAG) : "t0", "t1", "a1", "memory");
  REG32(GPIO_OUT) = 0;
  puts_("debug target: a1 written by the debugger = "); putx(v); puts_("\n");
  return v != 0x12345678u;
}
