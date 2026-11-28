// spi.c : SPI NOR flash controller test (Volume 6), hart 0. The flash model is a W25Q-style 1 MiB part.
//   1. JEDEC ID in command mode (9F -> EF 40 14)
//   2. sector erase (20) and page program (02) with WREN and status polling (05, BUSY)
//   3. the programmed page read back through the XIP window: READ (03) at clk/2, FAST READ (0B) at clk/6 in
//      SPI mode 3, and with random (non-sequential) word order (the stream closes and reopens)
//   4. NOR semantics: programming can only clear bits; erase sets them back to 1
//   5. a store to the XIP window is an access fault (SLVERR -> store access fault, mcause 7)
//   6. the controller's interrupt: IE/IP after a command-mode byte
//   7. quad output fast read (6B) after setting QE (status register 2): the page through XIP on 4 lines, and the
//      cost of reading it, single line versus quad
#include "soc.h"
#define SECTOR 0x000F0000u
static int fails; static volatile int faults;
static void check(int ok, const char *what, uint32_t got) {
  if (!ok) { fails++; puts_("  FAIL "); puts_(what); puts_(" got "); putx(got); puts_("\n"); }
}
void handle_trap(uint32_t cause, uint32_t epc) {
  if (cause == 7) { faults++; uint32_t e = epc + 4; __asm__ volatile("csrw mepc, %0" :: "r"(e)); return; }
  exit_(70);
}
static void cs(int on) { REG32(SPI_CS) = on; }
static void wait_ready(void) { do { cs(1); spi_xfer(0x05); uint8_t s = spi_xfer(0); cs(0); if (!(s & 1)) break; } while (1); }
static void wren(void) { cs(1); spi_xfer(0x06); cs(0); }
static void cmd_addr(uint8_t c, uint32_t a) { spi_xfer(c); spi_xfer(a >> 16); spi_xfer(a >> 8); spi_xfer(a); }
static void erase(uint32_t a) { wren(); cs(1); cmd_addr(0x20, a); cs(0); wait_ready(); }
static void program(uint32_t a, const uint8_t *d, int n) { wren(); cs(1); cmd_addr(0x02, a); for (int i = 0; i < n; i++) spi_xfer(d[i]); cs(0); wait_ready(); }
static uint8_t page[256];
static int xip_check(const char *name) {
  int bad = 0;
  for (int i = 0; i < 64; i++) {
    uint32_t w = REG32(FLASH + SECTOR + 4u * i);
    uint32_t want = page[4*i] | page[4*i+1] << 8 | page[4*i+2] << 16 | (uint32_t)page[4*i+3] << 24;
    if (w != want) bad++;
  }
  check(!bad, name, bad);
  return bad;
}
int test(uint32_t h) {
  if (h) return 0;
  cs(1); spi_xfer(0x9F); uint32_t id = spi_xfer(0) << 16; id |= spi_xfer(0) << 8; id |= spi_xfer(0); cs(0);
  check(id == 0xEF4014, "JEDEC ID", id);
  erase(SECTOR);
  check(REG32(FLASH + SECTOR) == 0xFFFFFFFFu, "erased sector reads FF", REG32(FLASH + SECTOR));
  for (int i = 0; i < 256; i++) page[i] = (uint8_t)(i * 7 + 3);
  program(SECTOR, page, 256);
  xip_check("XIP READ (03) at clk/2, mode 0");
  REG32(SPI_CTRL) = SPI_CTRL_XIP | SPI_CTRL_FAST | SPI_CTRL_CPOL | 2;
  xip_check("XIP FAST READ (0B) at clk/6, mode 3");
  uint32_t idx[8] = {17, 3, 40, 41, 0, 63, 62, 9}, bad = 0;
  for (int k = 0; k < 8; k++) {
    uint32_t i = idx[k], w = REG32(FLASH + SECTOR + 4u * i);
    if (w != (page[4*i] | page[4*i+1] << 8 | page[4*i+2] << 16 | (uint32_t)page[4*i+3] << 24)) bad++;
  }
  check(!bad, "XIP random order", bad);
  REG32(SPI_CTRL) = SPI_CTRL_XIP;
  uint8_t z[4] = {0x0F, 0xF0, 0x00, 0xFF};
  program(SECTOR, z, 4);
  uint32_t w0 = REG32(FLASH + SECTOR);
  uint32_t want = (page[0] & 0x0F) | (page[1] & 0xF0) << 8 | 0u << 16 | (uint32_t)page[3] << 24;
  check(w0 == want, "NOR program only clears bits", w0);
  erase(SECTOR);
  check(REG32(FLASH + SECTOR + 8) == 0xFFFFFFFFu, "erase sets bits", REG32(FLASH + SECTOR + 8));
  REG32(FLASH + SECTOR) = 0x12345678u;                    // a store to XIP: SLVERR -> store access fault
  check(faults == 1, "store to XIP window faults", faults);
  REG32(SPI_IE) = 1; cs(1); spi_xfer(0x05); spi_xfer(0); cs(0);
  check(REG32(SPI_IP) == 1, "interrupt pending after a byte", REG32(SPI_IP));
  REG32(SPI_IP) = 1; check(REG32(SPI_IP) == 0, "IP clears on write 1", REG32(SPI_IP));
  REG32(SPI_IE) = 0;
  // quad: program the page again, set QE, read it through XIP on 4 data lines
  erase(SECTOR); program(SECTOR, page, 256);
  uint32_t c0, c1, c2;
  __asm__ volatile("csrr %0, mcycle" : "=r"(c0));
  xip_check("XIP READ (03), single line, clk/2 (timing reference)");
  __asm__ volatile("csrr %0, mcycle" : "=r"(c1));
  wren(); cs(1); spi_xfer(0x31); spi_xfer(0x02); cs(0); wait_ready();     // status-2: QE = 1
  cs(1); spi_xfer(0x35); uint8_t sr2 = spi_xfer(0); cs(0);
  check(sr2 & 2, "QE set in status register 2", sr2);
  REG32(SPI_CTRL) = SPI_CTRL_XIP | SPI_CTRL_QUAD;
  __asm__ volatile("csrr %0, mcycle" : "=r"(c1));
  xip_check("XIP QUAD OUTPUT FAST READ (6B), 4 lines, clk/2");
  __asm__ volatile("csrr %0, mcycle" : "=r"(c2));
  uint32_t quad_c = c2 - c1;
  REG32(SPI_CTRL) = SPI_CTRL_XIP;
  __asm__ volatile("csrr %0, mcycle" : "=r"(c1));
  xip_check("XIP READ (03) again after quad");
  __asm__ volatile("csrr %0, mcycle" : "=r"(c2));
  puts_("SPI flash: 256-byte page through XIP: single line "); putx(c2 - c1); puts_(" clocks, quad "); putx(quad_c); puts_(" clocks\n");
  (void)c0;
  puts_("SPI flash: "); puts_(fails ? "FAILED" : "JEDEC ID, erase, program, XIP (READ, FAST READ, QUAD READ, mode 0/3), NOR rules, faults, interrupt: all checks passed"); puts_("\n");
  return fails;
}
