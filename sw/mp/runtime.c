// runtime.c : hart_main and the default trap handler of the SMP runtime (Volume 5).
#include "mp.h"
static barrier_t done_barrier;
void hart_main(uint32_t h) {
#ifdef UART_DIV
  // a board: program the 16550's divisor (clock / (16 x baud), e.g. 27 for 115200 baud at 50 MHz) and 8N1
  if (h == 0) { *(volatile uint8_t *)(UART_BASE + 3) = 0x83; *(volatile uint8_t *)(UART_BASE + 0) = (UART_DIV) & 0xff;
                *(volatile uint8_t *)(UART_BASE + 1) = (UART_DIV) >> 8; *(volatile uint8_t *)(UART_BASE + 3) = 0x03; }
#endif
  uint32_t sense = 0;
  int r = test(h);
  barrier(&done_barrier, &sense);                    // everyone finished
  if (h == 0) exit_(r);
  for (;;) __asm__ volatile("wfi");
}
void __attribute__((weak)) handle_trap(uint32_t cause, uint32_t epc) {
  if (hartid() == 0) { puts_("unexpected trap, mcause "); putx(cause); puts_(" mepc "); putx(epc); puts_("\n"); }
  exit_(99);
}
