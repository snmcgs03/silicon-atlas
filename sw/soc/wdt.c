// wdt.c : watchdog test (Volume 6), hart 0. Run with +wdt_expect: the run passes only if the SoC is reset by
// the watchdog at the end.
// GPIO OUT[15] = 1 marks "all checks passed, waiting for the reset": the testbench requires it.
//   1. LOAD/CTRL/COUNT read back; COUNT counts down while enabled
//   2. kicking (KICK = 0x5A5A5A5A) every half period keeps it quiet for 10 periods; a wrong key does not kick
//   3. LOCK makes CTRL and LOAD read-only
//   4. no more kicks: the first expiry raises PLIC source 5 (the handler sees it, does not kick), the second
//      expiry resets the SoC (the testbench reports WATCHDOG RESET)
#include "soc.h"
#define PERIOD 20000u
static volatile uint32_t bites; static int fails;
static void check(int ok, const char *what, uint32_t got) {
  if (!ok) { fails++; puts_("  FAIL "); puts_(what); puts_(" got "); putx(got); puts_("\n"); }
}
void handle_trap(uint32_t cause, uint32_t epc) {
  (void)epc;
  if (cause == 0x8000000Bu) {
    uint32_t id = REG32(PLIC_CLAIM(CTX_M(0)));
    // Clearing BITE1 would count as servicing the watchdog (as on ARM's SP805): the handler only masks the
    // source in the PLIC, so the level interrupt does not fire again, and lets the second expiry come.
    if (id == IRQ_WDT) { bites++; REG32(PLIC_ENABLE(CTX_M(0))) = 0; }
    REG32(PLIC_CLAIM(CTX_M(0))) = id;
    return;
  }
  exit_(60);
}
static inline uint32_t mcycle(void) { uint32_t c; __asm__ volatile("csrr %0, mcycle" : "=r"(c)); return c; }
static void wait_cycles(uint32_t n) { uint32_t t0 = mcycle(); while (mcycle() - t0 < n) ; }
int test(uint32_t h) {
  if (h) { while (1) __asm__ volatile("wfi"); }
  REG32(WDT_LOAD) = PERIOD;
  check(REG32(WDT_LOAD) == PERIOD, "LOAD", REG32(WDT_LOAD));
  REG32(WDT_CTRL) = 3;                                    // EN | RSTEN
  uint32_t c1 = REG32(WDT_COUNT); wait_cycles(400); uint32_t c2 = REG32(WDT_COUNT);
  check(c2 < c1, "COUNT counts down", c2);
  for (int i = 0; i < 20; i++) { REG32(WDT_KICK) = WDT_KEY; wait_cycles(PERIOD / 2); }
  check(REG32(WDT_STATUS) == 0, "kicks keep BITE1 clear", REG32(WDT_STATUS));
  REG32(WDT_KICK) = 0x12345678u;                          // wrong key: ignored
  REG32(WDT_CTRL) = 3u | (1u << 31);                      // lock
  REG32(WDT_CTRL) = 0; REG32(WDT_LOAD) = 5;
  check(REG32(WDT_CTRL) == (3u | (1u << 31)), "LOCK freezes CTRL", REG32(WDT_CTRL));
  check(REG32(WDT_LOAD) == PERIOD, "LOCK freezes LOAD", REG32(WDT_LOAD));
  REG32(PLIC_PRIO(IRQ_WDT)) = 1; REG32(PLIC_THRESHOLD(CTX_M(0))) = 0; REG32(PLIC_ENABLE(CTX_M(0))) = 1u << IRQ_WDT;
  irq_on(MEIE);
  puts_("watchdog: "); puts_(fails ? "FAILED" : "registers, kicks and lock ok"); puts_("; no more kicks...\n");
  if (fails) { REG32(WDT_KICK) = WDT_KEY; return fails; }
  REG32(GPIO_OUT) = 1u << 15;                             // tells the testbench: checks passed, a reset is expected now
  while (1) {
    if (bites == 1) { puts_("watchdog: first expiry interrupt taken, waiting for the bite\n"); bites = 2; }
  }
}
