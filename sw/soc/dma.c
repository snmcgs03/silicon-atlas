// dma.c : DMA and I/O coherence on the SoC (Volume 6). Three transfers, each checked by both harts:
//   1. A -> B: hart 0 has just written A (dirty in its L1, maybe still in its store buffer before the
//      fence); hart 1 has read B, so it holds stale copies of B. The DMA engine must read hart 0's new
//      data and invalidate hart 1's copies of B.
//   2. D -> E: hart 1 writes D (dirty in hart 1's L1); the DMA must fetch it from hart 1's cache.
//   3. flash -> C: the program image in flash (after the 16-byte header) must equal the program in DRAM.
// The completion interrupt goes through the PLIC to hart 1 (context 2), which claims and completes it.
#include "soc.h"
#define W 64
static volatile uint32_t A[W] __attribute__((aligned(16))), B[W] __attribute__((aligned(16)));
static volatile uint32_t C[W] __attribute__((aligned(16))), D[W] __attribute__((aligned(16))), E[W] __attribute__((aligned(16)));
static volatile uint32_t irqs, errors, sink;
static barrier_t bar;
extern char _start[];

void handle_trap(uint32_t cause, uint32_t epc) {
  (void)epc;
  if (cause == 0x8000000Bu) {                               // machine external interrupt
    uint32_t id = REG32(PLIC_CLAIM(CTX_M(hartid())));
    if (id == IRQ_DMA) { REG32(DMA_STATUS) = 2; irqs++; }   // clear DONE: the source falls
    REG32(PLIC_CLAIM(CTX_M(hartid()))) = id;                // complete
    return;
  }
  exit_(80);
}
static void dma_copy(uint32_t src, uint32_t dst, uint32_t bytes) {
  uint32_t before = irqs;
  fence();                                                  // our stores visible before the engine reads
  REG32(DMA_SRC) = src; REG32(DMA_DST) = dst; REG32(DMA_LEN) = bytes;
  REG32(DMA_CTRL) = 3;                                      // START | IRQ_EN
  while (irqs == before) ;                                  // hart 1's handler counts completions
  if (REG32(DMA_STATUS) & 4) errors += 1000;
}
#define NXFER (2 + HAS_SPI)                                // memory->memory twice; flash->memory if there is a flash
int test(uint32_t h) {
  uint32_t s = 0;
  if (h == 1) {                                             // hart 1 takes the DMA interrupt
    REG32(PLIC_PRIO(IRQ_DMA)) = 1; REG32(PLIC_THRESHOLD(CTX_M(1))) = 0; REG32(PLIC_ENABLE(CTX_M(1))) = 1u << IRQ_DMA;
    irq_on(MEIE);
    for (int i = 0; i < W; i++) sink += B[i];               // stale copies of B
    for (int i = 0; i < W; i++) D[i] = 0xD0000000u | i;     // dirty D in hart 1's L1
  } else {
    for (int i = 0; i < W; i++) A[i] = 0xA0000000u | (i * 7);
  }
  barrier(&bar, &s);
  if (h == 0) {
    dma_copy((uint32_t)A, (uint32_t)B, 4 * W);
    dma_copy((uint32_t)D, (uint32_t)E, 4 * W);
#if HAS_SPI
    dma_copy(FLASH + 16, (uint32_t)C, 4 * W);              // device source: the flash's XIP window
#endif
  }
  barrier(&bar, &s);
  uint32_t bad = 0;
  for (int i = 0; i < W; i++) {
    if (B[i] != (0xA0000000u | (i * 7))) bad++;
    if (E[i] != (0xD0000000u | i)) bad++;
    if (HAS_SPI && C[i] != ((volatile uint32_t *)_start)[i]) bad++;
  }
  amoadd(&errors, bad);
  barrier(&bar, &s);
  if (h) { irq_off(); return 0; }
  puts_("DMA: "); putu(NXFER); puts_(" transfers of "); putu(4 * W); puts_(" bytes, completion interrupts taken by hart 1: "); putu(irqs);
  puts_(", wrong words seen by "); putu(NHARTS); puts_(" harts: "); putu(errors); puts_("\n");
  return errors != 0 || irqs != NXFER;
}
