#!/usr/bin/env python3
"""fp_random.py : generate a random floating-point test program for co-simulation (tools/cosim.py).

Operands are drawn from a mix of interesting bit patterns (zeros, infinities, quiet and
signalling NaNs, subnormals, the largest and smallest normals, values near 1, values that
round at the boundary) and random bits; singles are sometimes left without a valid NaN box.
Every F and D instruction is used, with static and dynamic rounding modes. The exception
flags are read into integer registers often, so flag differences show up as register
differences.

usage: fp_random.py SEED COUNT > prog.S ; then build it with tests/link.ld-compatible flags.
"""
import random, sys

seed, count = int(sys.argv[1]), int(sys.argv[2])
R = random.Random(seed)

S_SPECIAL = [0x00000000, 0x80000000, 0x7F800000, 0xFF800000, 0x7FC00000, 0x7F800001, 0xFFC00001,
             0x00000001, 0x80000001, 0x007FFFFF, 0x00800000, 0x7F7FFFFF, 0xFF7FFFFF, 0x3F800000,
             0xBF800000, 0x3F800001, 0x3F7FFFFF, 0x4B000000, 0x4AFFFFFF, 0x4F000000, 0xCF000000,
             0x4F800000, 0x5F000000, 0x3F000000, 0x3FC00000, 0x40490FDB, 0x33800000]
D_SPECIAL = [0x0, 0x8000000000000000, 0x7FF0000000000000, 0xFFF0000000000000, 0x7FF8000000000000,
             0x7FF0000000000001, 0xFFF8000000000001, 0x1, 0x800FFFFFFFFFFFFF, 0x0010000000000000,
             0x7FEFFFFFFFFFFFFF, 0x3FF0000000000000, 0xBFF0000000000000, 0x3FF0000000000001,
             0x3FEFFFFFFFFFFFFF, 0x41E0000000000000, 0xC1E0000000000000, 0x41DFFFFFFFC00000,
             0x41EFFFFFFFE00000, 0x4330000000000000, 0x3FE0000000000000, 0x400921FB54442D18,
             0x36A0000000000000, 0x47EFFFFFE0000000, 0x3810000000000000]

def single():
    r = R.random()
    if r < 0.4: v = R.choice(S_SPECIAL)
    elif r < 0.55: v = R.choice(S_SPECIAL) ^ R.getrandbits(3)           # near a special value
    elif r < 0.7: v = (R.getrandbits(1) << 31) | (R.randint(100, 154) << 23) | R.getrandbits(23)
    else: v = R.getrandbits(32)
    box = 0xFFFFFFFF if R.random() > 0.03 else R.getrandbits(32)        # sometimes a broken box
    return (box << 32) | v

def double():
    r = R.random()
    if r < 0.4: v = R.choice(D_SPECIAL)
    elif r < 0.55: v = R.choice(D_SPECIAL) ^ R.getrandbits(3)
    elif r < 0.7: v = (R.getrandbits(1) << 63) | (R.randint(990, 1060) << 52) | R.getrandbits(52)
    else: v = R.getrandbits(64)
    return v

RM = ["rne", "rtz", "rdn", "rup", "rmm", "dyn"]
def rm(): return R.choice(RM)
def fr(): return f"f{R.randint(0, 31)}"
def xr(): return R.choice(["a0", "a1", "a2", "a3", "a4", "a5", "s2", "s3", "s4", "s5"])

lines = [".option norvc", ".section .text.init", ".globl _start", "_start:",
         "  li t0, 0x6000", "  csrs mstatus, t0",               # FS = dirty: FPU on
         "  la s0, data"]
N = 32
data = []
for i in range(N):                                               # initial registers
    data.append(single() if R.random() < 0.5 else double())
    lines.append(f"  fld f{i}, {8 * i}(s0)")
for k, x in enumerate(["a0", "a1", "a2", "a3", "a4", "a5", "s2", "s3", "s4", "s5"]):
    lines.append(f"  li {x}, {R.choice([0, 1, -1, 2**31 - 1, -2**31, R.getrandbits(32) - 2**31, R.randint(-100, 100)])}")

ops3 = ["fadd", "fsub", "fmul", "fdiv"]
for n in range(count):
    t = R.choice("SD"); s = t.lower()
    k = R.random()
    if k < 0.04:                                                  # reload a register with a fresh pattern
        data.append(single() if t == "S" else double()); lines.append(f"  fld {fr()}, {8 * (len(data) - 1)}(s0)")
    elif k < 0.08: lines.append(f"  fsrmi {R.randint(0, 4)}")
    elif k < 0.16: lines.append(f"  frflags {xr()}"); lines.append("  fsflags x0") if R.random() < 0.5 else None
    elif k < 0.42: lines.append(f"  {R.choice(ops3)}.{s} {fr()}, {fr()}, {fr()}, {rm()}")
    elif k < 0.52: lines.append(f"  {R.choice(['fmadd', 'fmsub', 'fnmadd', 'fnmsub'])}.{s} {fr()}, {fr()}, {fr()}, {fr()}, {rm()}")
    elif k < 0.56: lines.append(f"  fsqrt.{s} {fr()}, {fr()}, {rm()}")
    elif k < 0.62: lines.append(f"  {R.choice(['fmin', 'fmax', 'fsgnj', 'fsgnjn', 'fsgnjx'])}.{s} {fr()}, {fr()}, {fr()}")
    elif k < 0.70: lines.append(f"  {R.choice(['feq', 'flt', 'fle'])}.{s} {xr()}, {fr()}, {fr()}")
    elif k < 0.73: lines.append(f"  fclass.{s} {xr()}, {fr()}")
    elif k < 0.80: lines.append(f"  {R.choice(['fcvt.w', 'fcvt.wu'])}.{s} {xr()}, {fr()}, {rm()}")
    elif k < 0.86: lines.append(f"  fcvt.{s}.{R.choice(['w', 'wu'])} {fr()}, {xr()}, {rm()}")
    elif k < 0.91: lines.append(f"  fcvt.{'s.d' if t == 'S' else 'd.s'} {fr()}, {fr()}" + (f", {rm()}" if t == "S" else ""))
    elif k < 0.95: lines.append(R.choice([f"  fmv.x.w {xr()}, {fr()}", f"  fmv.w.x {fr()}, {xr()}"]))
    else:                                                          # store and load back
        o = 8 * R.randint(0, N - 1)
        lines.append(f"  fs{'w' if t == 'S' else 'd'} {fr()}, {o}(s0)"); lines.append(f"  fl{'w' if t == 'S' else 'd'} {fr()}, {o}(s0)")
lines += ["  frflags a0", "  li t0, 1", "  la t1, tohost", "  sw t0, 0(t1)", "1: j 1b",
          ".section .tohost, \"aw\", @progbits", ".balign 64", ".globl tohost", "tohost: .dword 0",
          ".balign 64", ".globl fromhost", "fromhost: .dword 0",
          ".data", ".balign 8", "data:"] + [f"  .dword 0x{v:016x}" for v in data]
print("\n".join(l for l in lines if l))
