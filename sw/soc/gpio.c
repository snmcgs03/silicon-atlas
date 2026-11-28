// gpio.c : GPIO outputs, inputs and edge interrupts (Volume 6). The testbench loops OUT[15:0] back to
// IN[31:16]. Hart 0 enables rising-edge interrupts on IN[19:16], then raises OUT[3:0] one bit at a time;
// each rising edge interrupts through the PLIC (source 3); the handler clears the pending bit (W1C).
#include "soc.h"
static volatile uint32_t irqs, seen;
void handle_trap(uint32_t cause, uint32_t epc) {
  (void)epc;
  if (cause == 0x8000000Bu) {
    uint32_t id = REG32(PLIC_CLAIM(CTX_M(0)));
    if (id == IRQ_GPIO) { uint32_t p = REG32(GPIO_IP); seen |= p; REG32(GPIO_IP) = p; irqs++; }
    REG32(PLIC_CLAIM(CTX_M(0))) = id;
    return;
  }
  exit_(82);
}
int test(uint32_t h) {
  if (h) return 0;
  REG32(GPIO_OE) = 0xF; REG32(GPIO_IE) = 0xFu << 16;
  REG32(PLIC_PRIO(IRQ_GPIO)) = 1; REG32(PLIC_THRESHOLD(CTX_M(0))) = 0; REG32(PLIC_ENABLE(CTX_M(0))) = 1u << IRQ_GPIO;
  irq_on(MEIE);
  for (uint32_t b = 0; b < 4; b++) {
    uint32_t before = irqs;
    REG32(GPIO_OUT) = REG32(GPIO_OUT) | (1u << b);
    while (irqs == before) ;
  }
  irq_off();
  uint32_t in = REG32(GPIO_IN);
  puts_("GPIO: OUT "); putx(REG32(GPIO_OUT)); puts_(", IN "); putx(in); puts_(", edge interrupts "); putu(irqs);
  puts_(", pins seen "); putx(seen); puts_("\n");
  return irqs != 4 || seen != (0xFu << 16) || ((in >> 16) & 0xF) != 0xF;
}
