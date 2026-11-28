/* payload.c : an S-mode program booted by OpenSBI (Volume 3, "Booting").
 * OpenSBI runs in M mode, initialises the platform and jumps here in S mode with
 * a0 = hart id and a1 = address of the device tree. Everything else goes through SBI calls.
 * Build: see Makefile. Run: qemu-system-riscv64 -M virt -nographic -bios default -kernel payload.elf */
#include <stdint.h>
struct sbiret { long error, value; };
static struct sbiret sbi(long ext, long fid, long a0, long a1, long a2) {
    register long r0 asm("a0") = a0, r1 asm("a1") = a1, r2 asm("a2") = a2, r6 asm("a6") = fid, r7 asm("a7") = ext;
    asm volatile("ecall" : "+r"(r0), "+r"(r1) : "r"(r2), "r"(r6), "r"(r7) : "memory");
    return (struct sbiret){ r0, r1 };
}
#define EXT_BASE 0x10
#define EXT_DBCN 0x4442434E   /* "DBCN": debug console */
#define EXT_TIME 0x54494D45   /* "TIME" */
#define EXT_SRST 0x53525354   /* "SRST": system reset */
static unsigned long slen(const char *s) { unsigned long n = 0; while (s[n]) n++; return n; }
static void puts_(const char *s) { sbi(EXT_DBCN, 0, slen(s), (long)s, 0); }   /* console write */
static void putx(unsigned long v) { char b[19] = "0x"; for (int i = 0; i < 16; i++) b[2+i] = "0123456789abcdef"[(v >> (60 - 4*i)) & 15]; b[18] = 0; puts_(b); }

void smain(long hartid, long dtb) {
    puts_("payload: running in S mode on hart "); putx(hartid); puts_("\n");
    puts_("payload: device tree at "); putx(dtb); puts_("\n");
    struct sbiret v = sbi(EXT_BASE, 0, 0, 0, 0);            /* get_spec_version */
    puts_("payload: SBI spec version "); putx(v.value); puts_("\n");
    struct sbiret id = sbi(EXT_BASE, 1, 0, 0, 0);           /* get_impl_id: 1 = OpenSBI */
    puts_("payload: SBI implementation id "); putx(id.value); puts_(id.value == 1 ? " (OpenSBI)\n" : "\n");
    long exts[] = { EXT_TIME, 0x735049 /* IPI */, 0x52464E43 /* RFNC */, 0x48534D /* HSM */, EXT_SRST, EXT_DBCN };
    const char *names[] = { "TIME", "IPI", "RFENCE", "HSM", "SRST", "DBCN" };
    for (int i = 0; i < 6; i++) {
        struct sbiret p = sbi(EXT_BASE, 3, exts[i], 0, 0);  /* probe_extension */
        puts_("payload: extension "); puts_(names[i]); puts_(p.value ? " present\n" : " missing\n");
    }
    puts_("payload: shutting down through SRST\n");
    sbi(EXT_SRST, 0, 0 /* shutdown */, 0 /* no reason */, 0);
    for (;;) ;
}
