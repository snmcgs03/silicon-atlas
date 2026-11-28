/* soft_muldiv.c : what the compiler calls when the target has no M extension.
   (These are the libgcc / compiler-rt routine names; written out here so the
   book's programs build with nothing but clang.) Shift-and-add multiply,
   shift-and-subtract divide: one loop iteration per bit. */
unsigned __mulsi3(unsigned a, unsigned b) {
    unsigned r = 0;
    while (b) { if (b & 1) r += a; a <<= 1; b >>= 1; }
    return r;
}
static unsigned udivmod(unsigned n, unsigned d, unsigned *rem) {
    unsigned q = 0, r = 0;
    if (d == 0) { *rem = n; return ~0u; }
    for (int i = 31; i >= 0; i--) {
        r = (r << 1) | ((n >> i) & 1);
        if (r >= d) { r -= d; q |= 1u << i; }
    }
    *rem = r; return q;
}
unsigned __udivsi3(unsigned n, unsigned d) { unsigned r; return udivmod(n, d, &r); }
unsigned __umodsi3(unsigned n, unsigned d) { unsigned r; udivmod(n, d, &r); return r; }
