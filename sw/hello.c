/* hello.c : bare-metal C on the cores in rtl/. No library, no OS. */
#define UART (*(volatile unsigned char *)0x10000000)

static void put(const char *s) { while (*s) UART = *s++; }

static void put_hex(unsigned v) {     /* RV32I has no divide, so print in hex: shifts only */
    put("0x");
    for (int sh = 28; sh >= 0; sh -= 4) UART = "0123456789abcdef"[(v >> sh) & 15];
}

static void sort(int *a, int n) {      /* insertion sort */
    for (int i = 1; i < n; i++) {
        int key = a[i], j = i - 1;
        while (j >= 0 && a[j] > key) { a[j + 1] = a[j]; j--; }
        a[j + 1] = key;
    }
}

static unsigned fib(unsigned n) { return n < 2 ? n : fib(n - 1) + fib(n - 2); }

int v[8] = {42, -7, 19, 3, 88, 0, -31, 5};

int main(void) {
    put("hello from RV32I\n");
    sort(v, 8);
    for (int i = 0; i < 7; i++) if (v[i] > v[i + 1]) return 1;
    put("sorted ok, fib(15) = "); put_hex(fib(15)); put("\n");
    return fib(15) == 610 ? 0 : 2;
}
