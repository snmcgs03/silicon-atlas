// uart.c : UART receive by interrupt (Volume 6). The testbench types "hello_atlas" (+uart_rx=hello_atlas);
// each byte raises the UART interrupt (IER.ERBFI), the PLIC routes source 10 to hart 0, the handler claims
// it, drains the receive FIFO (RBR while LSR.DR) and completes. Hart 0 then echoes the line.
#include "soc.h"
static volatile char line[32];
static volatile uint32_t n, irqs;
void handle_trap(uint32_t cause, uint32_t epc) {
  (void)epc;
  if (cause == 0x8000000Bu) {
    uint32_t id = REG32(PLIC_CLAIM(CTX_M(0)));
    if (id == IRQ_UART) { irqs++; while (REG8(UART_LSR) & 1) { char c = REG8(UART_RBR); if (n < 31) line[n++] = c; } }
    REG32(PLIC_CLAIM(CTX_M(0))) = id;
    return;
  }
  exit_(81);
}
int test(uint32_t h) {
  if (h) return 0;
  REG8(UART_IER) = 1;                                     // receive-data interrupt
  REG32(PLIC_PRIO(IRQ_UART)) = 2; REG32(PLIC_THRESHOLD(CTX_M(0))) = 0; REG32(PLIC_ENABLE(CTX_M(0))) = 1u << IRQ_UART;
  irq_on(MEIE);
  puts_("ready> ");                                       // the terminal starts typing after the prompt
  while (n < 11) ;
  irq_off();
  line[n] = 0;
  puts_("UART received by interrupt ("); putu(irqs); puts_(" interrupts): "); puts_((const char *)line); puts_("\n");
  const char *want = "hello_atlas";
  for (int i = 0; i < 11; i++) if (line[i] != want[i]) return 1;
  return 0;
}
