// mp.h : the small SMP runtime of Volume 5 (bare metal, machine mode). Works on the RTL cluster
// (tb/tb_mp.sv) and on qemu-system-riscv32 -M virt -smp N -bios none: same devices, same addresses.
#pragma once
#include <stdint.h>
#ifndef NHARTS
#define NHARTS 2
#endif
#define LINE 16                                   // cache-line size of the cluster's L1 (bytes)
#define REG32(a) (*(volatile uint32_t *)(a))
#ifndef UART_BASE
#define UART_BASE  0x10000000u                    // a generated SoC sets its own (tools/socgen: soc_map.h)
#endif
#define CLINT_MSIP(h)     (0x02000000u + 4u * (h))
#define CLINT_MTIMECMP(h) (0x02004000u + 8u * (h))
#define UART_THR (UART_BASE + 0u)
#define UART_LSR (UART_BASE + 5u)
#define TEST_DEV 0x00100000u                      // QEMU 'virt' sifive_test: 0x5555 pass, code<<16|0x3333 fail

static inline uint32_t hartid(void) { uint32_t h; __asm__ volatile("csrr %0, mhartid" : "=r"(h)); return h; }
static inline uint32_t rdcycle(void) { uint32_t c; __asm__ volatile("csrr %0, mcycle" : "=r"(c)); return c; }
static inline void fence(void) { __asm__ volatile("fence rw, rw" ::: "memory"); }

// ---- atomics: the A extension, written out so the instructions are visible ----
static inline uint32_t amoadd(volatile uint32_t *p, uint32_t v) {
  uint32_t old; __asm__ volatile("amoadd.w.aqrl %0, %2, (%1)" : "=r"(old) : "r"(p), "r"(v) : "memory"); return old;
}
static inline uint32_t amoswap_aq(volatile uint32_t *p, uint32_t v) {
  uint32_t old; __asm__ volatile("amoswap.w.aq %0, %2, (%1)" : "=r"(old) : "r"(p), "r"(v) : "memory"); return old;
}
static inline uint32_t lr(volatile uint32_t *p) {
  uint32_t v; __asm__ volatile("lr.w %0, (%1)" : "=r"(v) : "r"(p) : "memory"); return v;
}
static inline uint32_t sc(volatile uint32_t *p, uint32_t v) {     // 0 = success
  uint32_t r; __asm__ volatile("sc.w %0, %2, (%1)" : "=r"(r) : "r"(p), "r"(v) : "memory"); return r;
}
static inline void store_release(volatile uint32_t *p, uint32_t v) {
  __asm__ volatile("fence rw, w\n\tsw %1, 0(%0)" :: "r"(p), "r"(v) : "memory");
}

// ---- output and exit (hart 0 prints; other harts' output would interleave) ----
static inline void putch(char c) { while (!(*(volatile uint8_t *)UART_LSR & 0x20)) ; *(volatile uint8_t *)UART_THR = c; }
static inline void puts_(const char *s) { while (*s) putch(*s++); }
static inline void putu(uint32_t v) { char b[11]; int i = 10; b[i] = 0; do { b[--i] = '0' + v % 10; v /= 10; } while (v); puts_(&b[i]); }
static inline void putx(uint32_t v) { puts_("0x"); for (int i = 28; i >= 0; i -= 4) putch("0123456789abcdef"[(v >> i) & 15]); }
static inline void exit_(int code) {                  // 0 = pass
  fence();
  REG32(TEST_DEV) = code ? ((uint32_t)code << 16) | 0x3333u : 0x5555u;
  for (;;) __asm__ volatile("wfi");
}

// ---- sense-reversing barrier: every hart waits until all NHARTS have arrived ----
typedef struct { volatile uint32_t count; volatile uint32_t sense; } barrier_t;
static inline void barrier(barrier_t *b, uint32_t *local_sense) {
  *local_sense = !*local_sense;
  if (amoadd(&b->count, 1) == NHARTS - 1) {          // the last to arrive resets the count and releases
    b->count = 0;
    store_release(&b->sense, *local_sense);
  } else {
    while (b->sense != *local_sense) ;
    fence();
  }
}

// Each program defines test(h): run by every hart; hart 0's return value is the exit code.
int test(uint32_t h);
void handle_trap(uint32_t cause, uint32_t epc);     // runtime.c has a default; a program may define its own
