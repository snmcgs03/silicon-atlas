# fpv_bench.S : cycles per FP and vector instruction on the multi-cycle core, and SAXPY scalar vs vector.
# Each region is timed with rdcycle; the difference lands in a0 (read it from the retirement trace).
.option norvc
.section .text.init
.globl _start
_start:
  li t0, 0x6600
  csrs mstatus, t0
  la s2, xs
  la s3, ys
  li s6, 32
  li s7, 128
  li s8, 8
  la t0, consts
  fld ft1, 0(t0)
  fld ft2, 8(t0)
  fld ft3, 16(t0)
  flw ft6, 24(t0)
  flw ft7, 28(t0)
  li t4, 1234
  li t5, 77
  vsetvli x0, s7, e8, m8, ta, ma
  vle8.v v16, (s2)
  vle8.v v24, (s3)
  vsetvli x0, s6, e32, m8, ta, ma
  vmv.v.i v24, 3
  # ---- fadd.s : 64 instructions
  rdcycle t1
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  fadd.s ft0, ft6, ft7
  rdcycle t2
  sub a0, t2, t1
  # ---- fmul.d : 64 instructions
  rdcycle t1
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  fmul.d ft0, ft1, ft2
  rdcycle t2
  sub a0, t2, t1
  # ---- fmadd.d : 64 instructions
  rdcycle t1
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  fmadd.d ft0, ft1, ft2, ft3
  rdcycle t2
  sub a0, t2, t1
  # ---- fdiv.s : 16 instructions
  rdcycle t1
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  fdiv.s ft0, ft6, ft7
  rdcycle t2
  sub a0, t2, t1
  # ---- fdiv.d : 16 instructions
  rdcycle t1
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  fdiv.d ft0, ft1, ft2
  rdcycle t2
  sub a0, t2, t1
  # ---- fsqrt.d : 16 instructions
  rdcycle t1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  fsqrt.d ft0, ft1
  rdcycle t2
  sub a0, t2, t1
  # ---- fcvt.w.d : 64 instructions
  rdcycle t1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  fcvt.w.d t3, ft1
  rdcycle t2
  sub a0, t2, t1
  # ---- add : 64 instructions
  rdcycle t1
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  add t3, t4, t5
  rdcycle t2
  sub a0, t2, t1
  # ---- vadd.vv  e32 m1 vl=4 : 16 instructions
  vsetivli x0, 4, e32, m1, ta, ma
  rdcycle t1
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  rdcycle t2
  sub a0, t2, t1
  # ---- vadd.vv  e32 m8 vl=32 : 16 instructions
  vsetvli x0, s6, e32, m8, ta, ma
  rdcycle t1
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  rdcycle t2
  sub a0, t2, t1
  # ---- vadd.vv  e8 m8 vl=128 : 16 instructions
  vsetvli x0, s7, e8, m8, ta, ma
  rdcycle t1
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  vadd.vv v8, v16, v24
  rdcycle t2
  sub a0, t2, t1
  # ---- vmul.vv  e32 m8 vl=32 : 16 instructions
  vsetvli x0, s6, e32, m8, ta, ma
  rdcycle t1
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  vmul.vv v8, v16, v24
  rdcycle t2
  sub a0, t2, t1
  # ---- vdiv.vv  e32 m1 vl=4 : 16 instructions
  vsetivli x0, 4, e32, m1, ta, ma
  rdcycle t1
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  vdiv.vv v8, v16, v24
  rdcycle t2
  sub a0, t2, t1
  # ---- vredsum  e32 m8 vl=32 : 16 instructions
  vsetvli x0, s6, e32, m8, ta, ma
  rdcycle t1
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  vredsum.vs v8, v16, v24
  rdcycle t2
  sub a0, t2, t1
  # ---- vfadd.vv e32 m8 vl=32 : 16 instructions
  vsetvli x0, s6, e32, m8, ta, ma
  rdcycle t1
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  vfadd.vv v8, v16, v24
  rdcycle t2
  sub a0, t2, t1
  # ---- vfmacc.vf e32 m8 vl=32 : 16 instructions
  vsetvli x0, s6, e32, m8, ta, ma
  rdcycle t1
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  vfmacc.vf v8, ft1, v16
  rdcycle t2
  sub a0, t2, t1
  # ---- vfdiv.vv e32 m1 vl=4 : 16 instructions
  vsetivli x0, 4, e32, m1, ta, ma
  rdcycle t1
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  vfdiv.vv v8, v16, v24
  rdcycle t2
  sub a0, t2, t1
  # ---- vle32.v  e32 m8 vl=32 : 16 instructions
  vsetvli x0, s6, e32, m8, ta, ma
  rdcycle t1
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  vle32.v v8, (s2)
  rdcycle t2
  sub a0, t2, t1
  # ---- vse32.v  e32 m8 vl=32 : 16 instructions
  vsetvli x0, s6, e32, m8, ta, ma
  rdcycle t1
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  vse32.v v8, (s3)
  rdcycle t2
  sub a0, t2, t1
  # ---- vlse32.v e32 m8 vl=32 : 16 instructions
  vsetvli x0, s6, e32, m8, ta, ma
  rdcycle t1
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  vlse32.v v8, (s2), s8
  rdcycle t2
  sub a0, t2, t1
  # ---- saxpy scalar, n = 256
  la a1, xs
  la a2, ys
  li a3, 256
  la t0, consts
  flw fa0, 24(t0)
  rdcycle t1
1: flw ft4, 0(a1)
  flw ft5, 0(a2)
  fmadd.s ft5, fa0, ft4, ft5
  fsw ft5, 0(a2)
  addi a1, a1, 4
  addi a2, a2, 4
  addi a3, a3, -1
  bnez a3, 1b
  rdcycle t2
  sub a0, t2, t1
  # ---- saxpy vector (strip-mined, e32 m8), n = 256
  la a1, xs
  la a2, ys
  li a3, 256
  rdcycle t1
2: vsetvli t3, a3, e32, m8, ta, ma
  vle32.v v8, (a1)
  vle32.v v16, (a2)
  vfmacc.vf v16, fa0, v8
  vse32.v v16, (a2)
  slli t4, t3, 2
  add a1, a1, t4
  add a2, a2, t4
  sub a3, a3, t3
  bnez a3, 2b
  rdcycle t2
  sub a0, t2, t1
  li t0, 1
  la t1, tohost
  sw t0, 0(t1)
3: j 3b
.section .tohost, "aw", @progbits
.balign 64
.globl tohost
tohost: .dword 0
.balign 64
.globl fromhost
fromhost: .dword 0
.data
.balign 8
consts: .double 1.25, 3.5, 0.75
  .float 2.5, 7.0
.balign 64
xs:
  .float 0.0
  .float 0.5
  .float 1.0
  .float 1.5
  .float 2.0
  .float 2.5
  .float 3.0
  .float 3.5
  .float 4.0
  .float 4.5
  .float 5.0
  .float 5.5
  .float 6.0
  .float 6.5
  .float 7.0
  .float 7.5
  .float 8.0
  .float 8.5
  .float 9.0
  .float 9.5
  .float 10.0
  .float 10.5
  .float 11.0
  .float 11.5
  .float 12.0
  .float 12.5
  .float 13.0
  .float 13.5
  .float 14.0
  .float 14.5
  .float 15.0
  .float 15.5
  .float 16.0
  .float 16.5
  .float 17.0
  .float 17.5
  .float 18.0
  .float 18.5
  .float 19.0
  .float 19.5
  .float 20.0
  .float 20.5
  .float 21.0
  .float 21.5
  .float 22.0
  .float 22.5
  .float 23.0
  .float 23.5
  .float 24.0
  .float 24.5
  .float 25.0
  .float 25.5
  .float 26.0
  .float 26.5
  .float 27.0
  .float 27.5
  .float 28.0
  .float 28.5
  .float 29.0
  .float 29.5
  .float 30.0
  .float 30.5
  .float 31.0
  .float 31.5
  .float 32.0
  .float 32.5
  .float 33.0
  .float 33.5
  .float 34.0
  .float 34.5
  .float 35.0
  .float 35.5
  .float 36.0
  .float 36.5
  .float 37.0
  .float 37.5
  .float 38.0
  .float 38.5
  .float 39.0
  .float 39.5
  .float 40.0
  .float 40.5
  .float 41.0
  .float 41.5
  .float 42.0
  .float 42.5
  .float 43.0
  .float 43.5
  .float 44.0
  .float 44.5
  .float 45.0
  .float 45.5
  .float 46.0
  .float 46.5
  .float 47.0
  .float 47.5
  .float 48.0
  .float 48.5
  .float 49.0
  .float 49.5
  .float 50.0
  .float 50.5
  .float 51.0
  .float 51.5
  .float 52.0
  .float 52.5
  .float 53.0
  .float 53.5
  .float 54.0
  .float 54.5
  .float 55.0
  .float 55.5
  .float 56.0
  .float 56.5
  .float 57.0
  .float 57.5
  .float 58.0
  .float 58.5
  .float 59.0
  .float 59.5
  .float 60.0
  .float 60.5
  .float 61.0
  .float 61.5
  .float 62.0
  .float 62.5
  .float 63.0
  .float 63.5
  .float 64.0
  .float 64.5
  .float 65.0
  .float 65.5
  .float 66.0
  .float 66.5
  .float 67.0
  .float 67.5
  .float 68.0
  .float 68.5
  .float 69.0
  .float 69.5
  .float 70.0
  .float 70.5
  .float 71.0
  .float 71.5
  .float 72.0
  .float 72.5
  .float 73.0
  .float 73.5
  .float 74.0
  .float 74.5
  .float 75.0
  .float 75.5
  .float 76.0
  .float 76.5
  .float 77.0
  .float 77.5
  .float 78.0
  .float 78.5
  .float 79.0
  .float 79.5
  .float 80.0
  .float 80.5
  .float 81.0
  .float 81.5
  .float 82.0
  .float 82.5
  .float 83.0
  .float 83.5
  .float 84.0
  .float 84.5
  .float 85.0
  .float 85.5
  .float 86.0
  .float 86.5
  .float 87.0
  .float 87.5
  .float 88.0
  .float 88.5
  .float 89.0
  .float 89.5
  .float 90.0
  .float 90.5
  .float 91.0
  .float 91.5
  .float 92.0
  .float 92.5
  .float 93.0
  .float 93.5
  .float 94.0
  .float 94.5
  .float 95.0
  .float 95.5
  .float 96.0
  .float 96.5
  .float 97.0
  .float 97.5
  .float 98.0
  .float 98.5
  .float 99.0
  .float 99.5
  .float 100.0
  .float 100.5
  .float 101.0
  .float 101.5
  .float 102.0
  .float 102.5
  .float 103.0
  .float 103.5
  .float 104.0
  .float 104.5
  .float 105.0
  .float 105.5
  .float 106.0
  .float 106.5
  .float 107.0
  .float 107.5
  .float 108.0
  .float 108.5
  .float 109.0
  .float 109.5
  .float 110.0
  .float 110.5
  .float 111.0
  .float 111.5
  .float 112.0
  .float 112.5
  .float 113.0
  .float 113.5
  .float 114.0
  .float 114.5
  .float 115.0
  .float 115.5
  .float 116.0
  .float 116.5
  .float 117.0
  .float 117.5
  .float 118.0
  .float 118.5
  .float 119.0
  .float 119.5
  .float 120.0
  .float 120.5
  .float 121.0
  .float 121.5
  .float 122.0
  .float 122.5
  .float 123.0
  .float 123.5
  .float 124.0
  .float 124.5
  .float 125.0
  .float 125.5
  .float 126.0
  .float 126.5
  .float 127.0
  .float 127.5
ys:
  .float 256.0
  .float 255.0
  .float 254.0
  .float 253.0
  .float 252.0
  .float 251.0
  .float 250.0
  .float 249.0
  .float 248.0
  .float 247.0
  .float 246.0
  .float 245.0
  .float 244.0
  .float 243.0
  .float 242.0
  .float 241.0
  .float 240.0
  .float 239.0
  .float 238.0
  .float 237.0
  .float 236.0
  .float 235.0
  .float 234.0
  .float 233.0
  .float 232.0
  .float 231.0
  .float 230.0
  .float 229.0
  .float 228.0
  .float 227.0
  .float 226.0
  .float 225.0
  .float 224.0
  .float 223.0
  .float 222.0
  .float 221.0
  .float 220.0
  .float 219.0
  .float 218.0
  .float 217.0
  .float 216.0
  .float 215.0
  .float 214.0
  .float 213.0
  .float 212.0
  .float 211.0
  .float 210.0
  .float 209.0
  .float 208.0
  .float 207.0
  .float 206.0
  .float 205.0
  .float 204.0
  .float 203.0
  .float 202.0
  .float 201.0
  .float 200.0
  .float 199.0
  .float 198.0
  .float 197.0
  .float 196.0
  .float 195.0
  .float 194.0
  .float 193.0
  .float 192.0
  .float 191.0
  .float 190.0
  .float 189.0
  .float 188.0
  .float 187.0
  .float 186.0
  .float 185.0
  .float 184.0
  .float 183.0
  .float 182.0
  .float 181.0
  .float 180.0
  .float 179.0
  .float 178.0
  .float 177.0
  .float 176.0
  .float 175.0
  .float 174.0
  .float 173.0
  .float 172.0
  .float 171.0
  .float 170.0
  .float 169.0
  .float 168.0
  .float 167.0
  .float 166.0
  .float 165.0
  .float 164.0
  .float 163.0
  .float 162.0
  .float 161.0
  .float 160.0
  .float 159.0
  .float 158.0
  .float 157.0
  .float 156.0
  .float 155.0
  .float 154.0
  .float 153.0
  .float 152.0
  .float 151.0
  .float 150.0
  .float 149.0
  .float 148.0
  .float 147.0
  .float 146.0
  .float 145.0
  .float 144.0
  .float 143.0
  .float 142.0
  .float 141.0
  .float 140.0
  .float 139.0
  .float 138.0
  .float 137.0
  .float 136.0
  .float 135.0
  .float 134.0
  .float 133.0
  .float 132.0
  .float 131.0
  .float 130.0
  .float 129.0
  .float 128.0
  .float 127.0
  .float 126.0
  .float 125.0
  .float 124.0
  .float 123.0
  .float 122.0
  .float 121.0
  .float 120.0
  .float 119.0
  .float 118.0
  .float 117.0
  .float 116.0
  .float 115.0
  .float 114.0
  .float 113.0
  .float 112.0
  .float 111.0
  .float 110.0
  .float 109.0
  .float 108.0
  .float 107.0
  .float 106.0
  .float 105.0
  .float 104.0
  .float 103.0
  .float 102.0
  .float 101.0
  .float 100.0
  .float 99.0
  .float 98.0
  .float 97.0
  .float 96.0
  .float 95.0
  .float 94.0
  .float 93.0
  .float 92.0
  .float 91.0
  .float 90.0
  .float 89.0
  .float 88.0
  .float 87.0
  .float 86.0
  .float 85.0
  .float 84.0
  .float 83.0
  .float 82.0
  .float 81.0
  .float 80.0
  .float 79.0
  .float 78.0
  .float 77.0
  .float 76.0
  .float 75.0
  .float 74.0
  .float 73.0
  .float 72.0
  .float 71.0
  .float 70.0
  .float 69.0
  .float 68.0
  .float 67.0
  .float 66.0
  .float 65.0
  .float 64.0
  .float 63.0
  .float 62.0
  .float 61.0
  .float 60.0
  .float 59.0
  .float 58.0
  .float 57.0
  .float 56.0
  .float 55.0
  .float 54.0
  .float 53.0
  .float 52.0
  .float 51.0
  .float 50.0
  .float 49.0
  .float 48.0
  .float 47.0
  .float 46.0
  .float 45.0
  .float 44.0
  .float 43.0
  .float 42.0
  .float 41.0
  .float 40.0
  .float 39.0
  .float 38.0
  .float 37.0
  .float 36.0
  .float 35.0
  .float 34.0
  .float 33.0
  .float 32.0
  .float 31.0
  .float 30.0
  .float 29.0
  .float 28.0
  .float 27.0
  .float 26.0
  .float 25.0
  .float 24.0
  .float 23.0
  .float 22.0
  .float 21.0
  .float 20.0
  .float 19.0
  .float 18.0
  .float 17.0
  .float 16.0
  .float 15.0
  .float 14.0
  .float 13.0
  .float 12.0
  .float 11.0
  .float 10.0
  .float 9.0
  .float 8.0
  .float 7.0
  .float 6.0
  .float 5.0
  .float 4.0
  .float 3.0
  .float 2.0
  .float 1.0
