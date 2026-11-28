#!/usr/bin/env python3
"""v_random.py : random vector (Zve32f, VLEN = 128) programs for co-simulation with Spike (tools/cosim.py).

The co-simulator compares every x and f register write, so after every few vector instructions the
program stores all 32 vector registers with whole-register stores and loads them back, word by word,
into x registers; vl, vtype, vstart, vxsat and fflags are read too. A difference anywhere in the
vector state therefore shows up within a few instructions of where it started.

What is exercised, deliberately including what the riscv-vector-tests suite does not:
  * random vtype (also illegal ones), vl from vsetvli / vsetivli / vsetvl, including AVL > VLMAX
  * every OPI / OPM / OPF instruction, with random (often misaligned or overlapping) registers:
    illegal combinations trap, and the handler records mcause / mtval, so legality is compared too
  * the int16 <-> f32 conversions (vfwcvt.f.x[u].v, vfncvt.x[u].f.w, vfncvt.rtz.x[u].f.w) and the
    conversions that are illegal in Zve32f (vfwcvt.f.f.v, vfwadd.vv, ...)
  * unit-stride, strided (negative and zero strides), indexed and segment loads and stores, mask and
    whole-register loads and stores, fault-only-first loads that run off the end of memory (vl shrinks),
    and ordinary loads that fault part-way (the trap leaves vstart = element index)
  * vxrm / frm changes, FP special values (NaNs, infinities, subnormals, signed zeros) in the data

usage: v_random.py SEED COUNT [vm] > prog.S
  vm: build for the riscv-tests "v" environment instead of bare M mode: the program runs in U mode under
      Sv32 with pages mapped on demand (63 resident, the rest evicted), and touches a 128 KiB region with
      page-crossing strides, so vector accesses take page faults part-way through, the environment maps
      the page, and the instruction resumes at vstart. Illegal-instruction and misaligned traps are
      recorded and skipped by FILTER_TRAP, the environment's hook.
"""
import random, sys

seed, count = int(sys.argv[1]), int(sys.argv[2])
VM = len(sys.argv) > 3 and sys.argv[3] == "vm"
R = random.Random(seed)

S_SPECIAL = [0x00000000, 0x80000000, 0x7F800000, 0xFF800000, 0x7FC00000, 0x7F800001, 0xFFC00001,
             0x00000001, 0x80000001, 0x007FFFFF, 0x00800000, 0x7F7FFFFF, 0x3F800000, 0xBF800000,
             0x4B000000, 0x4F000000, 0xCF000000, 0x47000000, 0xC7000000, 0x46FFFE00, 0x3F000000]
def word():
    r = R.random()
    if r < 0.35: return R.choice(S_SPECIAL)
    if r < 0.5:  return (R.getrandbits(1) << 31) | (R.randint(110, 150) << 23) | R.getrandbits(23)
    if r < 0.6:  return R.choice([0, 1, 0x7F, 0x80, 0xFF, 0x7FFF, 0x8000, 0xFFFF, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF])
    return R.getrandbits(32)

XR = ["a0", "a1", "a2", "a3", "a4", "a5", "s2", "s3", "s4", "s5"]        # scalar operands
FOLD = ["a6", "a7", "s6", "s7", "s8", "s9"]                                # read-back registers
LMULS = ["mf8", "mf4", "mf2", "m1", "m2", "m4", "m8"]
cur = {"sew": 32, "lmul": 1.0}

def vr(scale=1):                       # a vector register, usually aligned to the current group size
    g = max(1, int(cur["lmul"] * scale))
    if R.random() < 0.85 and g <= 8: return f"v{R.randrange(0, 32, g)}"
    return f"v{R.randint(0, 31)}"
def m():  return ", v0.t" if R.random() < 0.35 else ""
def xr(): return R.choice(XR)
def fr(): return f"f{R.randint(0, 31)}"
def si(): return R.randint(-16, 15)
def ui(): return R.randint(0, 31)

if VM:
    # trapframe: gpr[0..31], sr, epc, badvaddr, cause (4 bytes each). For illegal-instruction and
    # misaligned traps record cause / tval / vstart in t3 / t4 / t5, clear vstart, skip the instruction.
    L = ['#include "riscv_test.h"', "#undef FILTER_TRAP", "#define FILTER_TRAP \\",
         "  lw t0, 4*35(a0); li t1, 2; beq t0, t1, 9f; li t1, 4; beq t0, t1, 9f; li t1, 6; bne t0, t1, 8f; \\",
         "9: sw t0, 4*28(a0); lw t1, 4*34(a0); sw t1, 4*29(a0); csrr t1, vstart; sw t1, 4*30(a0); \\",
         "  csrw vstart, x0; lw t1, 4*33(a0); addi t1, t1, 4; sw t1, 4*33(a0); li a0, 1; ret; 8:",
         ".option norvc", "RVTEST_RV32U", "RVTEST_CODE_BEGIN",
         "  la s0, data", "  la s1, buf", "  la s10, far"]
else:
  L = [".option norvc", ".section .text.init", ".globl _start", "_start:",
     "  la t0, trap", "  csrw mtvec, t0",
     "  li t0, 0x6600", "  csrs mstatus, t0",                 # FS and VS on
     "  la s0, data", "  la s1, buf"]
for i in range(32): L.append(f"  flw f{i}, {4 * i}(s0)")
L += ["  vsetvli t0, x0, e8, m8, ta, ma"] + [f"  vl8re8.v v{8 * i}, (s0)" if i == 0 else f"  addi t1, s0, {128 * i}\n  vl8re8.v v{8 * i}, (t1)" for i in range(4)]
for x in XR: L.append(f"  li {x}, {R.choice([0, 1, 2, 3, 5, 7, 8, 16, 31, 64, 127, 128, 255, -1, -128, 2**31 - 1, -2**31, R.getrandbits(32) - 2**31])}")
L.append("  vsetivli x0, 4, e32, m1, tu, mu")

def fold():
    L.append("  li t1, 12288"); L.append("  add t1, t1, s1")  # fold area: buf + 12288 .. + 12800
    for g in range(4):
        L.append(f"  vs8r.v v{8 * g}, (t1)"); L.append("  addi t1, t1, 128")
    L.append("  li t1, 12288"); L.append("  add t1, t1, s1")
    for w in range(128):
        L.append(f"  lw {FOLD[w % len(FOLD)]}, {4 * w}(t1)")
    for c in ["vl", "vtype", "vstart", "vxsat", "fflags"]:
        L.append(f"  csrr t2, {c}")

OPI_VV = "add sub minu min maxu max and or xor rgather saddu sadd ssubu ssub sll smul srl sra ssrl ssra rgatherei16".split()
OPI_VX = "add sub rsub minu min maxu max and or xor rgather slideup slidedown saddu sadd ssubu ssub sll smul srl sra ssrl ssra".split()
OPI_VI = "add rsub and or xor rgather slideup slidedown saddu sadd sll srl sra ssrl ssra".split()
CMP_VV = "mseq msne msltu mslt msleu msle".split()
CMP_VX = CMP_VV + ["msgtu", "msgt"]
CMP_VI = "mseq msne msleu msle msgtu msgt".split()
UIMM_OPS = {"slideup", "slidedown", "rgather", "sll", "srl", "sra", "ssrl", "ssra"}
OPM_VVX = "aaddu aadd asubu asub divu div remu rem mulhu mul mulhsu mulh".split()
FMA = "madd nmsub macc nmsac".split()
WID = "waddu wadd wsubu wsub wmulu wmulsu wmul".split()
WACC = "wmaccu wmacc wmaccsu".split()
RED = "redsum redand redor redxor redminu redmin redmaxu redmax".split()
MLOG = "and nand andn xor or nor orn xnor".split()
F_VVF = "fadd fsub fmin fmax fsgnj fsgnjn fsgnjx fdiv fmul".split()
F_FMA = "fmadd fnmadd fmsub fnmsub fmacc fnmacc fmsac fnmsac".split()
F_CMP_VV = "mfeq mfle mflt mfne".split()
F_UN = ["vfsqrt.v", "vfrsqrt7.v", "vfrec7.v", "vfclass.v", "vfcvt.xu.f.v", "vfcvt.x.f.v", "vfcvt.f.xu.v",
        "vfcvt.f.x.v", "vfcvt.rtz.xu.f.v", "vfcvt.rtz.x.f.v",
        "vfwcvt.f.xu.v", "vfwcvt.f.x.v", "vfwcvt.xu.f.v", "vfwcvt.x.f.v", "vfwcvt.f.f.v", "vfwcvt.rtz.x.f.v",
        "vfncvt.xu.f.w", "vfncvt.x.f.w", "vfncvt.rtz.xu.f.w", "vfncvt.rtz.x.f.w", "vfncvt.f.x.w", "vfncvt.f.f.w"]

def ldst():
    eew = R.choice([8, 16, 32]); k = R.random()
    if VM and R.random() < 0.5: k = 0.6 + 0.16 * R.random()      # paging: mostly accesses into the far pages
    L.append("  li t0, 4096"); L.append("  add t0, t0, s1")              # bases: buf + 4096 .. + 5120
    L.append(f"  addi t0, t0, {R.choice([0, 256, 512, 1024]) + (R.choice([1, 2, 3]) if R.random() < 0.04 else 0)}")
    seg = R.choice([1, 1, 1, 2, 3, 4, 8]) if R.random() < 0.3 else 1
    sg = f"seg{seg}" if seg > 1 else ""
    ld = R.random() < 0.6
    if k < 0.3:   L.append(f"  v{'l' if ld else 's'}{sg}e{eew}.v {vr()}, (t0){m()}")
    elif k < 0.45:
        L.append(f"  li t2, {R.choice([0, eew // 8, 2 * eew // 8, -eew // 8, 3 * eew // 8, 16, -24])}")
        L.append(f"  v{'l' if ld else 's'}s{sg}e{eew}.v {vr()}, (t0), t2{m()}")
    elif k < 0.6:
        iv = vr()
        L.append(f"  vid.v {iv}")                               # indices: (i ^ k) * element size, in the buffer
        L.append(f"  vxor.vi {iv}, {iv}, {R.randint(0, 7)}")
        L.append(f"  vsll.vi {iv}, {iv}, {R.choice([0, 1, 2])}")
        ei = cur["sew"] if ld and not VM else 8          # 8-bit indices keep every address inside the buffer
        L.append(f"  v{'l' if ld else 's'}{R.choice('uo')}xseg{seg}ei{ei}.v {vr()}, (t0), {iv}{m()}"
                 .replace("seg1", ""))
    elif k < 0.7:                                               # fault-only-first where a fault is likely
        if VM: L.append(f"  li t0, {4096 * R.randint(1, 28) - R.choice([0, 4, 8, 16, 32, 60])}"); L.append("  add t0, t0, s10")
        else:  L.append(f"  li t0, {0x80100000 - R.choice([0, 4, 8, 16, 32, 60])}")
        L.append(f"  vle{eew}ff.v {vr()}, (t0){m()}")
        L.append("  csrr t2, vl")
    elif k < 0.76:                                              # an ordinary access that faults part-way
        if VM:
            L.append(f"  li t0, {4096 * R.randint(1, 28) - R.choice([4, 8, 12, 20])}"); L.append("  add t0, t0, s10")
            L.append(R.choice([f"  vle{eew}.v {vr()}, (t0)", f"  vse{eew}.v {vr()}, (t0)"]))
            L.append(f"  li t2, {R.choice([512, -512, 260, -260])}")      # page-crossing strides (span <= 64 KiB)
            L.append(f"  li t0, 65536"); L.append("  add t0, t0, s10")
            L.append(f"  v{R.choice(['l', 's'])}se{eew}.v {vr()}, (t0), t2{m()}")
        else:
            L.append(f"  li t0, {0x80100000 - R.choice([4, 8, 12, 20])}")
            L.append(f"  vle{eew}.v {vr()}, (t0)")
    elif k < 0.84: L.append(f"  v{'lm' if ld else 'sm'}.v {vr()}, (t0)")
    elif k < 0.92:
        n = R.choice([1, 2, 4, 8])
        L.append(f"  vl{n}re{eew}.v v{R.randrange(0, 32, n)}, (t0)" if ld else f"  vs{n}r.v v{R.randrange(0, 32, n)}, (t0)")
    else: L.append(f"  vlseg{R.choice([2, 3, 4])}e{eew}ff.v {vr()}, (t0)")

for n in range(count):
    k = R.random()
    if k < 0.08:                                                # new vtype / vl
        sew = R.choice([8, 16, 32, 32, 64] if R.random() < 0.97 else [8]); lm = R.choice(LMULS)
        tail = f"{R.choice(['ta', 'tu'])}, {R.choice(['ma', 'mu'])}"
        if sew <= 32 and not (lm.startswith("mf") and sew > 32 // int(lm[2:])):
            cur["sew"] = sew; cur["lmul"] = 1 / int(lm[2:]) if lm.startswith("mf") else int(lm[1:])
        f = R.random()
        if f < 0.5:   L.append(f"  vsetvli t2, {R.choice(XR + ['x0'])}, e{sew}, {lm}, {tail}")
        elif f < 0.85: L.append(f"  vsetivli t2, {R.randint(0, 31)}, e{sew}, {lm}, {tail}")
        else:
            L.append(f"  li t1, {R.choice([R.getrandbits(8), R.getrandbits(32)])}"); L.append(f"  vsetvl t2, {xr()}, t1")
    elif k < 0.10: L.append(f"  csrwi vxrm, {R.randint(0, 3)}")
    elif k < 0.11: L.append(f"  fsrmi {R.randint(0, 4)}")
    elif k < 0.13: L.append(f"  csrwi vstart, {R.randint(0, 3)}")   # makes the next arithmetic instruction illegal
    elif k < 0.30:
        f = R.random()
        if f < 0.4:   L.append(f"  v{R.choice(OPI_VV)}.vv {vr()}, {vr()}, {vr()}{m()}")
        elif f < 0.7:
            op = R.choice(OPI_VX); L.append(f"  v{op}.vx {vr()}, {vr()}, {xr()}{m()}")
        else:
            op = R.choice(OPI_VI); L.append(f"  v{op}.vi {vr()}, {vr()}, {ui() if op in UIMM_OPS else si()}{m()}")
    elif k < 0.36:
        f = R.random()
        if f < 0.4:   L.append(f"  v{R.choice(CMP_VV)}.vv {vr()}, {vr()}, {vr()}{m()}")
        elif f < 0.7: L.append(f"  v{R.choice(CMP_VX)}.vx {vr()}, {vr()}, {xr()}{m()}")
        else:         L.append(f"  v{R.choice(CMP_VI)}.vi {vr()}, {vr()}, {si()}{m()}")
    elif k < 0.40:
        L.append(R.choice([f"  vadc.vvm {vr()}, {vr()}, {vr()}, v0", f"  vadc.vxm {vr()}, {vr()}, {xr()}, v0",
                           f"  vadc.vim {vr()}, {vr()}, {si()}, v0", f"  vsbc.vvm {vr()}, {vr()}, {vr()}, v0",
                           f"  vsbc.vxm {vr()}, {vr()}, {xr()}, v0", f"  vmadc.vvm {vr()}, {vr()}, {vr()}, v0",
                           f"  vmadc.vv {vr()}, {vr()}, {vr()}", f"  vmadc.vi {vr()}, {vr()}, {si()}",
                           f"  vmsbc.vxm {vr()}, {vr()}, {xr()}, v0", f"  vmsbc.vv {vr()}, {vr()}, {vr()}",
                           f"  vmerge.vvm {vr()}, {vr()}, {vr()}, v0", f"  vmerge.vxm {vr()}, {vr()}, {xr()}, v0",
                           f"  vmerge.vim {vr()}, {vr()}, {si()}, v0", f"  vmv.v.v {vr()}, {vr()}",
                           f"  vmv.v.x {vr()}, {xr()}", f"  vmv.v.i {vr()}, {si()}"]))
    elif k < 0.44:
        op = R.choice(["nsrl", "nsra", "nclipu", "nclip"]); f = R.random()
        L.append(f"  v{op}.w{'v' if f < 0.4 else 'x' if f < 0.7 else 'i'} {vr()}, {vr(2)}, "
                 f"{vr() if f < 0.4 else xr() if f < 0.7 else ui()}{m()}")
    elif k < 0.54:
        f = R.random()
        if f < 0.5:   L.append(f"  v{R.choice(OPM_VVX)}.vv {vr()}, {vr()}, {vr()}{m()}")
        elif f < 0.8: L.append(f"  v{R.choice(OPM_VVX)}.vx {vr()}, {vr()}, {xr()}{m()}")
        else:         L.append(R.choice([f"  v{R.choice(FMA)}.vv {vr()}, {vr()}, {vr()}{m()}",
                                         f"  v{R.choice(FMA)}.vx {vr()}, {xr()}, {vr()}{m()}"]))
    elif k < 0.60:
        f = R.random(); op = R.choice(WID)
        if f < 0.35:  L.append(f"  v{op}.vv {vr(2)}, {vr()}, {vr()}{m()}")
        elif f < 0.6: L.append(f"  v{op}.vx {vr(2)}, {vr()}, {xr()}{m()}")
        elif f < 0.8 and op[1:] in ("addu", "add", "subu", "sub"):
            L.append(R.choice([f"  v{op}.wv {vr(2)}, {vr(2)}, {vr()}{m()}", f"  v{op}.wx {vr(2)}, {vr(2)}, {xr()}{m()}"]))
        else: L.append(R.choice([f"  v{R.choice(WACC)}.vv {vr(2)}, {vr()}, {vr()}{m()}",
                                 f"  v{R.choice(WACC + ['wmaccus'])}.vx {vr(2)}, {xr()}, {vr()}{m()}"]))
    elif k < 0.64:
        L.append(R.choice([f"  v{R.choice(RED)}.vs {vr()}, {vr()}, {vr()}{m()}",
                           f"  vwredsum{R.choice(['', 'u'])}.vs {vr()}, {vr()}, {vr()}{m()}"]))
    elif k < 0.72:
        L.append(R.choice([f"  vm{R.choice(MLOG)}.mm {vr()}, {vr()}, {vr()}", f"  vcpop.m t2, {vr()}{m()}",
                           f"  vfirst.m t2, {vr()}{m()}", f"  vms{R.choice(['bf', 'if', 'of'])}.m {vr()}, {vr()}{m()}",
                           f"  viota.m {vr()}, {vr()}{m()}", f"  vid.v {vr()}{m()}", f"  vmv.x.s t2, {vr()}",
                           f"  vmv.s.x {vr()}, {xr()}", f"  v{R.choice(['z', 's'])}ext.vf{R.choice([2, 4, 8])} {vr()}, {vr()}{m()}",
                           f"  vcompress.vm {vr()}, {vr()}, {vr()}", f"  vmv{R.choice([1, 2, 4, 8])}r.v {vr()}, {vr()}",
                           f"  vslide1{R.choice(['up', 'down'])}.vx {vr()}, {vr()}, {xr()}{m()}"]))
    elif k < 0.86:
        f = R.random()
        if f < 0.3:    L.append(R.choice([f"  v{R.choice(F_VVF)}.vv {vr()}, {vr()}, {vr()}{m()}",
                                          f"  v{R.choice(F_VVF)}.vf {vr()}, {vr()}, {fr()}{m()}"]))
        elif f < 0.45: L.append(R.choice([f"  v{R.choice(F_FMA)}.vv {vr()}, {vr()}, {vr()}{m()}",
                                          f"  v{R.choice(F_FMA)}.vf {vr()}, {fr()}, {vr()}{m()}"]))
        elif f < 0.6:  L.append(f"  {R.choice(F_UN)} {vr()}, {vr()}{m()}")
        elif f < 0.72: L.append(R.choice([f"  v{R.choice(F_CMP_VV)}.vv {vr()}, {vr()}, {vr()}{m()}",
                                          f"  v{R.choice(F_CMP_VV + ['mfgt', 'mfge'])}.vf {vr()}, {vr()}, {fr()}{m()}"]))
        elif f < 0.82: L.append(f"  vf{R.choice(['redusum', 'redosum', 'redmin', 'redmax'])}.vs {vr()}, {vr()}, {vr()}{m()}")
        else: L.append(R.choice([f"  vfmv.f.s {fr()}, {vr()}", f"  vfmv.s.f {vr()}, {fr()}", f"  vfmv.v.f {vr()}, {fr()}",
                                 f"  vfmerge.vfm {vr()}, {vr()}, {fr()}, v0", f"  vfrsub.vf {vr()}, {vr()}, {fr()}{m()}",
                                 f"  vfrdiv.vf {vr()}, {vr()}, {fr()}{m()}", f"  vfslide1{R.choice(['up', 'down'])}.vf {vr()}, {vr()}, {fr()}{m()}",
                                 f"  vfwadd.vv {vr(2)}, {vr()}, {vr()}", f"  vfwredusum.vs {vr()}, {vr()}, {vr()}"]))
        if R.random() < 0.3: L.append("  frflags t2")
    else: ldst()
    if VM and R.random() < 0.1: ldst()
    if n % 3 == 2: fold()
fold()
if VM:
    L += ["  RVTEST_PASS", "RVTEST_CODE_END", ".data", "RVTEST_DATA_BEGIN", ".balign 64", "data:"] + \
         [f"  .word 0x{word():08x}" for _ in range(256)] + [".balign 64", "buf:"] + \
         [f"  .word 0x{word():08x}" for _ in range(3328)] + ["RVTEST_DATA_END", ".bss", ".balign 4096", "far: .space 131072"]
    print("\n".join(L)); sys.exit(0)
L += ["  li t0, 1", "  la t1, tohost", "  sw t0, 0(t1)", "1: j 1b",
      "trap:", "  csrr t3, mcause", "  csrr t4, mtval", "  csrr t5, vstart", "  csrw vstart, x0",
      "  csrr t6, mepc", "  addi t6, t6, 4", "  csrw mepc, t6", "  mret",
      ".section .tohost, \"aw\", @progbits", ".balign 64", ".globl tohost", "tohost: .dword 0",
      ".balign 64", ".globl fromhost", "fromhost: .dword 0",
      ".data", ".balign 64", "data:"] + [f"  .word 0x{word():08x}" for _ in range(256)] + \
     [".balign 64", "buf:"] + [f"  .word 0x{word():08x}" for _ in range(3328)]
print("\n".join(L))
