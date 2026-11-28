/* user.c : the user-mode program of the mini kernel. It runs at virtual address
 * 0x0040_0000 with no access to the kernel, and talks to it only by ECALL. */
#include <stdint.h>

static long syscall3(long n, long a0, long a1, long a2) {
    register long r0 asm("a0") = a0, r1 asm("a1") = a1, r2 asm("a2") = a2, r7 asm("a7") = n;
    asm volatile("ecall" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
    return r0;
}
static unsigned len(const char *s) { unsigned n = 0; while (s[n]) n++; return n; }
static void print(const char *s) { syscall3(64, 1, (long)s, len(s)); }
static void print_u(unsigned v) {
    char b[12]; int i = 11; b[i] = 0;
    do { b[--i] = '0' + v % 10; v /= 10; } while (v);
    print(b + i);
}

__attribute__((section(".text.ustart"), noreturn)) void _ustart(void) {
    print("[user] hello from U mode\n");

    unsigned primes = 0;                                 /* some real work: primes below 2000 */
    for (unsigned n = 2; n < 2000; n++) {
        unsigned d = 2;
        while (d * d <= n && n % d) d++;
        if (d * d > n) primes++;
    }
    print("[user] primes below 2000: "); print_u(primes); print("\n");

    volatile uint32_t *heap = (volatile uint32_t *)0x00800000;   /* not mapped yet */
    uint32_t sum = 0;
    for (unsigned p = 0; p < 4; p++) heap[p * 1024] = p + 1;     /* 4 pages: 4 page faults */
    for (unsigned p = 0; p < 4; p++) sum += heap[p * 1024];
    print("[user] wrote 4 heap pages, sum = "); print_u(sum); print("\n");

    while (syscall3(1000, 0, 0, 0) < 3) ;                        /* wait for 3 timer interrupts */
    print("[user] saw 3 timer interrupts, exiting\n");
    syscall3(93, 0, 0, 0);
    for (;;) ;
}
