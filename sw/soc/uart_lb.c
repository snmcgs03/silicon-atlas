// uart_lb.c : 16550 register-level test in loopback (MCR[4]) (Volume 6). Checks, on hart 0:
//   1. reset values: IIR = C1 (FIFOs on, no interrupt), LSR = 60 (THRE, TEMT), LCR = 03 (8N1)
//   2. scratch register and the divisor latch (DLAB) read back
//   3. 16 bytes in the TX FIFO come back through the loopback into the RX FIFO, in order, for 8N1, 7E1 and 8O2
//   4. a 17th byte with the RX FIFO full sets LSR.OE (overrun), which clears when LSR is read
//   5. FCR clears the RX FIFO; IIR reports RX-data at the trigger level (FCR[7:6] = 01: 4 bytes) and the THRE
//      interrupt after the TX FIFO drains; reading IIR clears THRE
//   6. MSR in loopback mirrors MCR (RTS->CTS, DTR->DSR, OUT1->RI, OUT2->DCD)
// Interrupts are not enabled at the hart: IIR is polled.
#include "soc.h"
static int fails;
static const char *fwhat[16]; static uint32_t fgot[16];   // printed at the end: in loopback nothing reaches the pin
static void check(int ok, const char *what, uint32_t got) {
  if (!ok && fails < 16) { fwhat[fails] = what; fgot[fails] = got; fails++; }
}
static void wait_tx_empty(void) { while (!(REG8(UART_LSR) & 0x40)) ; }
static void roundtrip(uint8_t lcr, uint8_t mask, const char *name) {
  REG8(UART_LCR) = lcr; REG8(UART_FCR) = 0x07;            // FIFOs on, both cleared
  for (int i = 0; i < 16; i++) REG8(UART_THR) = (uint8_t)(0x41 + 3 * i);
  wait_tx_empty();
  int bad = 0;
  for (int i = 0; i < 16; i++) {
    if (!(REG8(UART_LSR) & 1)) { bad++; break; }
    uint8_t c = REG8(UART_RBR);
    if (c != (uint8_t)((0x41 + 3 * i) & mask)) bad++;
  }
  check(!bad && !(REG8(UART_LSR) & 0x9E), name, REG8(UART_LSR));
}
int test(uint32_t h) {
  if (h) return 0;
  check(REG8(UART_IIR) == 0xC1, "IIR reset value", REG8(UART_IIR));
  check(REG8(UART_LCR) == 0x03, "LCR reset value", REG8(UART_LCR));
  wait_tx_empty();
  check((REG8(UART_LSR) & 0x60) == 0x60, "LSR THRE/TEMT", REG8(UART_LSR));
  REG8(UART_SCR) = 0xA5; check(REG8(UART_SCR) == 0xA5, "scratch", REG8(UART_SCR));
  REG8(UART_LCR) = 0x83; REG8(UART_DLL) = 0x02; REG8(UART_DLM) = 0x00;
  check(REG8(UART_DLL) == 0x02, "DLL", REG8(UART_DLL));
  REG8(UART_DLL) = 0x01; REG8(UART_LCR) = 0x03;           // back to 16 clocks per bit
  REG8(UART_MCR) = 0x10;                                  // loopback
  roundtrip(0x03, 0xFF, "loopback 8N1");
  roundtrip(0x1A, 0x7F, "loopback 7E1");
  roundtrip(0x0F, 0xFF, "loopback 8O2");
  // overrun
  REG8(UART_LCR) = 0x03; REG8(UART_FCR) = 0x07;
  for (int i = 0; i < 16; i++) REG8(UART_THR) = (uint8_t)i;
  wait_tx_empty();
  REG8(UART_THR) = 0x99;                                  // no LSR polling now: reading LSR clears OE
  for (volatile int d = 0; d < 400; d++) ;
  uint8_t lsr = REG8(UART_LSR);
  check((lsr & 0x03) == 0x03, "overrun sets LSR.OE", lsr);
  check(!(REG8(UART_LSR) & 0x02), "reading LSR clears OE", REG8(UART_LSR));
  REG8(UART_FCR) = 0x03;                                  // clear RX
  check(!(REG8(UART_LSR) & 1), "FCR clears the RX FIFO", REG8(UART_LSR));
  // IIR: RX data at trigger level 4, then THRE
  REG8(UART_FCR) = 0x41;                                  // trigger 4
  REG8(UART_IER) = 0x03;                                  // RDI and THRI (IIR only: mie stays off)
  for (int i = 0; i < 3; i++) REG8(UART_THR) = (uint8_t)('a' + i);
  wait_tx_empty();
  uint8_t iir = REG8(UART_IIR);                           // 3 bytes < trigger: THRE reported, read clears it
  check((iir & 0x0F) == 0x02, "IIR = THRE after the TX FIFO drains", iir);
  check((REG8(UART_IIR) & 0x0F) == 0x01, "reading IIR clears THRE", REG8(UART_IIR));
  REG8(UART_THR) = 'd'; wait_tx_empty(); for (volatile int d = 0; d < 20; d++) ;
  check((REG8(UART_IIR) & 0x0F) == 0x04, "IIR = RX data at trigger level 4", REG8(UART_IIR));
  REG8(UART_FCR) = 0x07; REG8(UART_IER) = 0;
  // MSR mirrors MCR in loopback
  REG8(UART_MCR) = 0x10 | 0x0F;
  check((REG8(UART_MSR) & 0xF0) == 0xF0, "MSR mirrors MCR in loopback", REG8(UART_MSR));
  REG8(UART_MCR) = 0x00;
  for (int i = 0; i < fails; i++) { puts_("  FAIL "); puts_(fwhat[i]); puts_(" got "); putx(fgot[i]); puts_("\n"); }
  puts_("UART 16550 loopback: "); puts_(fails ? "FAILED" : "all checks passed"); puts_("\n");
  return fails;
}
