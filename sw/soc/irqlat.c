// irqlat.c : interrupt latency on the SoC (Volume 6, chapter "Clocks, resets and interrupt latency").
//   arm_timer  from the store that writes mtimecmp (already in the past) to the handler's first instruction
//   arm_msip   from the store that sets msip to the handler
//              (both include the store's trip through the L2 home and the device fabric to the CLINT)
//   wfi_timer  core in WFI: from the cycle mtime reaches mtimecmp to the handler. mtime counts core clocks, so
//              mcycle - mtime is constant; it is measured by bracketing an mtime read between two mcycle reads,
//              which bounds the result to +/- half the bracket (printed as wfi_timer_err)
// Results printed as "R key value" lines; run with tests/run_soc.sh sw/soc/irqlat.c 2 dram.
#include "mp.h"
#define MTIME 0x0200BFF8u
#define N 8
static volatile uint32_t entry_cycle, fired;
__attribute__((naked, aligned(4))) void lat_trap(void) {
  __asm__ volatile(
    "csrw mscratch, t0\n"
    "csrr t0, mcycle\n"                                 // second instruction: the time stamp
    "addi sp, sp, -16\n sw t1, 0(sp)\n"                // t1 belongs to the interrupted code: save it
    "sw t0, entry_cycle, t1\n"
    "li t0, -1\n"
    "li t1, 0x02004004\n sw t0, 0(t1)\n"                // mtimecmp high word = 0xFFFFFFFF: timer off
    "li t1, 0x02000000\n sw zero, 0(t1)\n"              // msip = 0
    "li t0, 1\n la t1, fired\n sw t0, 0(t1)\n"
    "lw t1, 0(sp)\n addi sp, sp, 16\n"
    "csrr t0, mscratch\n"
    "mret\n");
}
static void R(const char *k, uint32_t v) { puts_("R "); puts_(k); putch(' '); putu(v); putch('\n'); }
int test(uint32_t h) {
  if (h) return 0;                                   // hart 1 waits in the end barrier (spins in its own cache)
  uint32_t off, mn, mx, sum, l;
  __asm__ volatile("csrw mtvec, %0" :: "r"(lat_trap));
  uint32_t err;
  { uint32_t c0 = rdcycle(); uint32_t t = REG32(MTIME); uint32_t c1 = rdcycle(); off = (c0 + c1) / 2 - t; err = (c1 - c0) / 2; }
  __asm__ volatile("csrs mie, %0; csrsi mstatus, 8" :: "r"((1u << 7) | (1u << 3)));
  for (int mode = 0; mode < 3; mode++) {
    mn = ~0u; mx = 0; sum = 0;
    for (int i = 0; i < N; i++) {
      uint32_t when, start = 0;
      fired = 0;
      if (mode == 0) {
        REG32(CLINT_MTIMECMP(0)) = 0;                      // low word 0 first: compare value 0x0000_0000_0000_0000 + hi below
        start = rdcycle();
        REG32(CLINT_MTIMECMP(0) + 4) = 0;                 // high word 0: mtimecmp is now in the past
        while (!fired) ;
        l = entry_cycle - start;
      } else if (mode == 1) {
        when = REG32(MTIME) + 600;
        REG32(CLINT_MTIMECMP(0)) = when; REG32(CLINT_MTIMECMP(0) + 4) = 0;
        while (!fired) __asm__ volatile("wfi");
        l = entry_cycle - (when + off);
      } else {
        start = rdcycle();
        REG32(CLINT_MSIP(0)) = 1;
        while (!fired) ;
        l = entry_cycle - start;
      }
      if (i >= 2) { sum += l; if (l < mn) mn = l; if (l > mx) mx = l; }    // first two warm the caches
    }
    const char *nm[3] = {"arm_timer", "wfi_timer", "arm_msip"};
    puts_("R "); puts_(nm[mode]); puts_("_min "); putu(mn); putch('\n');
    puts_("R "); puts_(nm[mode]); puts_("_avg "); putu(sum / (N - 2)); putch('\n');
    puts_("R "); puts_(nm[mode]); puts_("_max "); putu(mx); putch('\n');
  }
  R("wfi_timer_err", err);
  return 0;
}
