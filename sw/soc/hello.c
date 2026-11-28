// hello.c : first program on the SoC (Volume 6). Booted from flash by the boot ROM (DMA copy, checksum),
// every hart checks in with an AMO; hart 0 prints the result through the UART.
#include "soc.h"
static volatile uint32_t arrived, mask;
int test(uint32_t h) {
  amoadd(&arrived, 1);
  __atomic_fetch_or(&mask, 1u << h, __ATOMIC_SEQ_CST);
  while (arrived != NHARTS) ;
  if (h) return 0;
  // the boot ROM's path: no flash -> RAM; with flash, the GPIO strap pin (input 0) selects RAM
  const char *from = !HAS_SPI ? "RAM" : (HAS_GPIO && (REG32(GPIO_IN) & 1)) ? "RAM (strap)" : "flash";
  puts_("Silicon Atlas SoC: booted from "); puts_(from); puts_(", "); putu(arrived); puts_(" harts checked in (mask "); putx(mask); puts_(")\n");
  return mask != (1u << NHARTS) - 1;
}
