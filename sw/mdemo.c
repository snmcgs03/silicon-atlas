/* mdemo.c : integer arithmetic workload for the M-extension chapter.
   Built twice: with -march=rv32im (hardware mul/div) and with -march=rv32i, where the
   compiler calls the helper routines in soft_muldiv.c instead. */
#define UART (*(volatile unsigned char *)0x10000000)
static void put(const char *s) { while (*s) UART = *s++; }
static void put_dec(unsigned v) {                 /* needs divide: exactly what M is for */
    char b[11]; int i = 10; b[i] = 0;
    do { b[--i] = '0' + v % 10; v /= 10; } while (v);
    put(b + i);
}
int main(void) {
    unsigned acc = 0, h = 2166136261u;            /* FNV-1a hash: a multiply per byte */
    for (unsigned i = 1; i <= 300; i++) {
        acc += (i * i * i) % 1009;                /* two multiplies and a remainder */
        h = (h ^ (i & 0xff)) * 16777619u;
    }
    put("sum = "); put_dec(acc); put(", hash = "); put_dec(h); put("\n");
    return (acc == 145745u && h == 2901620789u) ? 0 : 1;   // checked against Python
}
