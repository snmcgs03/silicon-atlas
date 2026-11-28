# bootrom.S : the SoC's zero-stage boot loader, in the 4 KiB boot ROM at 0x0000_1000 (Volume 6).
# Every hart starts here. Hart 0 boots, the others wait for an IPI.
#
#   hart 0                                               harts 1..N-1
#   1. read the boot strap (GPIO input 0)                1. enable MSIE, poll mip.MSIP
#   2. strap = 1: skip to 7 (image already in DRAM)      2. clear own msip
#   3. check the flash header: magic "ATLS"              3. fence.i, jump to 0x8000_0000, a0 = hartid
#   4. program the DMA engine: flash+16 -> DRAM, length
#   5. enable the DMA interrupt in the PLIC (source 4, context 0), wait for it, claim, complete
#   6. checksum the copy in DRAM against the header
#   7. send an IPI to harts 1..7 (absent harts ignore it), jump to 0x8000_0000, a0 = 0
# Flash header (tools/mkflash.py): +0 magic 0x534C5441 ("ATLS"), +4 length in bytes, +8 sum of the words, +12 0.
# Failures write (code << 16) | 0x3333 to the test device: 1 bad magic, 2 wrong PLIC claim, 3 bad checksum, 4 DMA error.
# Configuration (tools/socgen passes its soc_map.h with -include; the defaults are the reference SoC):
#   HAS_GPIO 0: no boot strap pin (always the flash path, or DRAM if there is no flash)
#   HAS_SPI  0: no flash, the image is already in DRAM (loaded by the debugger or the testbench)
#   HAS_DMA  0: the CPU copies flash -> DRAM (slower: one uncached XIP read per word)
#ifndef HAS_GPIO
#define HAS_GPIO 1
#endif
#ifndef HAS_SPI
#define HAS_SPI 1
#endif
#ifndef HAS_DMA
#define HAS_DMA 1
#endif
#ifndef IRQ_DMA
#define IRQ_DMA 4
#endif
#ifdef GPIO_BASE
#define GPIO   GPIO_BASE
#else
#define GPIO   0x10060000
#endif
#ifdef DMA_BASE
#define DMA    DMA_BASE
#else
#define DMA    0x10080000
#endif
#define PLIC   0x0C000000
#define CLINT  0x02000000
#ifdef FLASH_BASE
#define FLASH  FLASH_BASE
#else
#define FLASH  0x20000000
#endif
#ifdef RAM_BASE
#define DRAM   RAM_BASE
#else
#define DRAM   0x80000000
#endif
#define TEST   0x00100000
#define MAGIC  0x534C5441

  .section .text.init
  .globl _start
_start:
  csrr  a0, mhartid
  bnez  a0, secondary

#if !HAS_SPI
  j     release                   # no flash: the image is already in DRAM
#endif
#if HAS_GPIO
  li    t0, GPIO                  # 1. boot strap
  lw    t1, 0(t0)
  andi  t1, t1, 1
  bnez  t1, release
#endif

  li    s0, FLASH                 # 3. header
  lw    t1, 0(s0)
  li    t2, MAGIC
  li    a1, 1
  bne   t1, t2, fail
  lw    s1, 4(s0)                 # s1 = length

#if HAS_DMA
  li    t0, PLIC                  # 5a. PLIC: source IRQ_DMA priority 1, enabled for context 0, threshold 0
  li    t1, 1
  sw    t1, 4 * IRQ_DMA(t0)
  li    t0, PLIC + 0x2000
  li    t1, 1 << IRQ_DMA
  sw    t1, 0(t0)
  li    t0, PLIC + 0x200000
  sw    zero, 0(t0)

  li    s2, DMA                   # 4. DMA: flash + 16 -> DRAM
  addi  t1, s0, 16
  sw    t1, 0(s2)
  li    t1, DRAM
  sw    t1, 4(s2)
  sw    s1, 8(s2)
  li    t1, 3                     # START | IRQ_EN
  sw    t1, 12(s2)

  li    t0, 1 << 11               # 5b. mie.MEIE (mstatus.MIE stays 0: no trap, just mip.MEIP)
  csrw  mie, t0
wait_dma:
  wfi                             # a NOP on this core: the loop polls
  csrr  t1, mip
  srli  t1, t1, 11                # MEIP
  andi  t1, t1, 1
  beqz  t1, wait_dma
  lw    t1, 16(s2)                # STATUS
  andi  t2, t1, 4
  li    a1, 4
  bnez  t2, fail
  li    t0, PLIC + 0x200004       # 5c. claim: must be source IRQ_DMA
  lw    t1, 0(t0)
  li    t2, IRQ_DMA
  li    a1, 2
  bne   t1, t2, fail
  li    t3, 2                     # clear DONE (the interrupt source falls), then complete
  sw    t3, 16(s2)
  sw    t1, 0(t0)
  csrw  mie, zero
#else
  addi  t0, s0, 16                # 4'. no DMA engine: copy flash + 16 -> DRAM word by word
  li    t1, DRAM
  add   t2, t1, s1
copy:
  bgeu  t1, t2, copy_done
  lw    t3, 0(t0)
  sw    t3, 0(t1)
  addi  t0, t0, 4
  addi  t1, t1, 4
  j     copy
copy_done:
#endif

  li    t0, DRAM                  # 6. checksum
  add   t3, t0, s1
  li    t4, 0
sum:
  bgeu  t0, t3, sum_done
  lw    t5, 0(t0)
  add   t4, t4, t5
  addi  t0, t0, 4
  j     sum
sum_done:
  lw    t5, 8(s0)
  li    a1, 3
  bne   t4, t5, fail

release:                          # 7. wake the other harts, go
  fence rw, rw
  li    t0, CLINT + 4
  li    t1, 1
  li    t2, 7
ipi:
  sw    t1, 0(t0)
  addi  t0, t0, 4
  addi  t2, t2, -1
  bnez  t2, ipi
  fence.i
  li    a0, 0
  li    t0, DRAM
  jr    t0

secondary:
  li    t0, 1 << 3                # mie.MSIE
  csrw  mie, t0
wait_ipi:
  wfi
  csrr  t1, mip
  andi  t1, t1, 1 << 3
  beqz  t1, wait_ipi
  li    t0, CLINT                 # clear own msip
  slli  t1, a0, 2
  add   t0, t0, t1
  sw    zero, 0(t0)
  csrw  mie, zero
  fence.i
  li    t0, DRAM
  jr    t0

fail:
  slli  a1, a1, 16
  li    t1, 0x3333
  or    a1, a1, t1
  li    t0, TEST
  sw    a1, 0(t0)
1: j 1b
