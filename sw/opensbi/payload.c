// payload.c : an S-mode program running on OpenSBI on the Silicon Atlas SoC (Volume 6). It uses only the SBI:
//   BASE   spec version, implementation id, probe of the extensions it needs
//   DBCN   console output (debug console extension; legacy putchar as fallback)
//   TIME   a timer interrupt in S-mode (sbi_set_timer, sstatus.SIE, sie.STIE): OpenSBI programs the CLINT
//          mtimecmp and forwards the machine timer interrupt as STIP
//   HSM    start every other hart (they print, then stop themselves with hart_stop)
//   IPI    hart 0 sends a supervisor software interrupt to the other harts' S-mode
//   SRST   system shutdown: OpenSBI writes 0x5555 to the test device (syscon-poweroff) and the run ends
#include <stdint.h>
#ifndef NHARTS
#define NHARTS 1
#endif
struct sbiret { long error, value; };
static struct sbiret ecall(long ext, long fid, long a0, long a1, long a2) {
  register long r0 __asm__("a0") = a0, r1 __asm__("a1") = a1, r2 __asm__("a2") = a2;
  register long r6 __asm__("a6") = fid, r7 __asm__("a7") = ext;
  __asm__ volatile("ecall" : "+r"(r0), "+r"(r1) : "r"(r2), "r"(r6), "r"(r7) : "memory");
  return (struct sbiret){r0, r1};
}
#define EXT_BASE 0x10
#define EXT_TIME 0x54494D45
#define EXT_IPI  0x735049
#define EXT_HSM  0x48534D
#define EXT_SRST 0x53525354
#define EXT_DBCN 0x4442434E
static int have_dbcn;
static volatile uint32_t lock;
static void putc_(char c) { if (have_dbcn) ecall(EXT_DBCN, 2, (uint8_t)c, 0, 0); else ecall(0x01, 0, c, 0, 0); }
static void puts_(const char *s) { while (*s) putc_(*s++); }
static void putx(uint32_t v) { puts_("0x"); for (int i = 28; i >= 0; i -= 4) putc_("0123456789abcdef"[(v >> i) & 15]); }
static void acquire(void) { while (__atomic_exchange_n(&lock, 1, __ATOMIC_ACQUIRE)) ; }
static void release(void) { __atomic_store_n(&lock, 0, __ATOMIC_RELEASE); }
static inline uint32_t rdtime(void) { uint32_t t; __asm__ volatile("rdtime %0" : "=r"(t)); return t; }

static volatile uint32_t ticks, ipis[8], started[8];
static volatile uint32_t boot_plus1;                     // hartid + 1 of the hart OpenSBI booted (its lottery winner)
void strap_c(uint32_t cause) {
  if (cause == 0x80000005u) { ticks++; ecall(EXT_TIME, 0, -1, -1, 0); }            // STIP: disarm (far future)
  else if (cause == 0x80000001u) {                                                  // SSIP from an SBI IPI
    uint32_t h; __asm__ volatile("mv %0, tp" : "=r"(h));
    ipis[h]++; __asm__ volatile("csrc sip, %0" :: "r"(2));
  } else { puts_("unexpected S-mode trap, scause "); putx(cause); puts_("\n"); ecall(EXT_SRST, 0, 0, 1, 0); }
}
void smain(uint32_t hartid, uint32_t a1) {
  __asm__ volatile("mv tp, %0" :: "r"(hartid));
  // OpenSBI enters the payload on the hart that won its boot lottery (any hart); the others arrive later
  // through HSM hart_start. The first one here is the boot hart.
  uint32_t zero = 0;
  int first = __atomic_compare_exchange_n(&boot_plus1, &zero, hartid + 1, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE);
  if (!first) {                                         // started by the boot hart through HSM
    __asm__ volatile("csrs sie, %0" :: "r"(2)); __asm__ volatile("csrs sstatus, %0" :: "r"(2));
    acquire(); puts_("[payload] hart "); putc_('0' + hartid); puts_(" started through SBI HSM in S-mode\n"); release();
    started[hartid] = 1;
    while (ipis[hartid] == 0) ;
    acquire(); puts_("[payload] hart "); putc_('0' + hartid); puts_(" took a supervisor software interrupt (SBI IPI)\n"); release();
    started[hartid] = 2;
    ecall(EXT_HSM, 1, 0, 0, 0);                         // hart_stop
    while (1) ;
  }
  have_dbcn = ecall(EXT_BASE, 3, EXT_DBCN, 0, 0).value != 0;
  uint32_t ver = ecall(EXT_BASE, 0, 0, 0, 0).value, impl = ecall(EXT_BASE, 1, 0, 0, 0).value;
  puts_("\n[payload] S-mode on OpenSBI, boot hart "); putc_('0' + hartid); puts_(", device tree at "); putx(a1);
  puts_("\n[payload] SBI spec "); putc_('0' + (ver >> 24)); putc_('.'); putc_('0' + (ver & 0xff));
  puts_(", implementation id "); putx(impl); puts_(impl == 1 ? " (OpenSBI)\n" : "\n");
  const char *names[] = {"TIME", "IPI", "HSM", "SRST", "DBCN"};
  long exts[] = {EXT_TIME, EXT_IPI, EXT_HSM, EXT_SRST, EXT_DBCN}; int missing = 0;
  for (int i = 0; i < 5; i++) { long p = ecall(EXT_BASE, 3, exts[i], 0, 0).value; puts_(p ? "[payload]   + " : "[payload]   - "); puts_(names[i]); puts_("\n"); missing += !p; }
  // timer interrupt
  __asm__ volatile("csrs sie, %0" :: "r"(1u << 5)); __asm__ volatile("csrs sstatus, %0" :: "r"(2));
  uint32_t t0 = rdtime();
  ecall(EXT_TIME, 0, t0 + 2000, 0, 0);
  while (ticks == 0 && rdtime() - t0 < 2000000) ;
  puts_(ticks == 1 ? "[payload] timer interrupt in S-mode through sbi_set_timer: ok\n" : "[payload] timer interrupt: MISSING\n");
  // other harts
  int bad = missing || ticks != 1;
  for (uint32_t h = 0; h < NHARTS; h++) {
    if (h == hartid) continue;
    struct sbiret r = ecall(EXT_HSM, 0, h, 0x80060000u, 0);            // hart_start(h, the payload entry)
    if (r.error) { puts_("[payload] hart_start failed\n"); bad = 1; continue; }
    while (!started[h]) ;
    ecall(EXT_IPI, 0, 1u << h, 0, 0);                                    // send_ipi(mask, base 0)
    while (started[h] != 2) ;
  }
  acquire(); puts_(bad ? "[payload] FAILED, shutting down through SBI SRST\n" : "[payload] all SBI checks passed, shutting down through SBI SRST\n"); release();
  ecall(EXT_SRST, 0, 0, bad ? 1 : 0, 0);                                 // system_reset(shutdown, reason)
  while (1) ;
}
