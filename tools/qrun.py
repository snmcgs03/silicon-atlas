#!/usr/bin/env python3
"""qrun.py : run an assembly snippet on QEMU user mode and print its final registers as JSON.

The snippet runs from _start with a normal Linux user stack. When it falls off its end,
a small epilogue stores x1..x31 (and f0..f31 if the ISA has F or D) to the stack and
writes them to stdout, so the book's build can check results such as a0=55 or fa0=0x40490fdb.

usage: qrun.py [--xlen 32|64] [--march rv32imafdcv] [--vlen 128] file.S
"""
import argparse, json, os, struct, subprocess, sys, tempfile

def run(src, xlen=32, march=None, vlen=128):
    march = march or ("rv32imafdcv_zicsr_zifencei" if xlen == 32 else "rv64imafdcv_zicsr_zifencei")
    hasf = "f" in march.split("_")[0][4:] or "d" in march.split("_")[0][4:] or "g" in march.split("_")[0][4:]
    hasd = "d" in march.split("_")[0][4:] or "g" in march.split("_")[0][4:]
    st, ld = ("sw", 4) if xlen == 32 else ("sd", 8)
    fst, fw = ("fsd", 8) if hasd else ("fsw", 4)
    epi = ["", ".text", ".Lqrun_end:", f"  addi sp, sp, -{32*ld + 32*fw}"]
    epi += [f"  {st} x{i}, {i*ld}(sp)" for i in range(1, 32)]
    if hasf:
        epi += [f"  {fst} f{i}, {32*ld + i*fw}(sp)" for i in range(32)]
    epi += ["  li a0, 1", "  mv a1, sp", f"  li a2, {32*ld + (32*fw if hasf else 0)}", "  li a7, 64", "  ecall",
            "  li a0, 0", "  li a7, 93", "  ecall"]
    text = ".option norelax\n.text\n.globl _start\n_start:\n" + src + "\n" + "\n".join(epi) + "\n"
    with tempfile.TemporaryDirectory() as d:
        s, e = os.path.join(d, "p.S"), os.path.join(d, "p.elf")
        open(s, "w").write(text)
        tgt = "riscv32" if xlen == 32 else "riscv64"
        abi = ("ilp32d" if hasd else "ilp32f" if hasf else "ilp32") if xlen == 32 else ("lp64d" if hasd else "lp64f" if hasf else "lp64")
        r = subprocess.run(["clang", f"--target={tgt}", f"-march={march}", f"-mabi={abi}", "-nostdlib", "-static",
                            "-fuse-ld=lld", "-Wl,--no-relax", s, "-o", e], capture_output=True, text=True)
        if r.returncode:
            return {"error": "build: " + r.stderr.strip()[:600]}
        cpu = f"rv{xlen},v=true,vlen={vlen},zba=true,zbb=true,zbc=true,zbs=true,zicond=true,zfh=true,zfa=true,zcb=true,zkn=true,zks=true"
        q = "qemu-riscv32" if xlen == 32 else "qemu-riscv64"
        r = subprocess.run([q, "-cpu", cpu, e], capture_output=True, timeout=20)
        if r.returncode:
            return {"error": f"qemu exit {r.returncode}: " + r.stderr.decode(errors='replace')[:300]}
        out = r.stdout
        fmt = "<" + ("I" if xlen == 32 else "Q") * 32
        xs = struct.unpack(fmt, out[:32*ld])
        names = ["zero","ra","sp","gp","tp","t0","t1","t2","s0","s1","a0","a1","a2","a3","a4","a5","a6","a7",
                 "s2","s3","s4","s5","s6","s7","s8","s9","s10","s11","t3","t4","t5","t6"]
        res = {n: xs[i] for i, n in enumerate(names)}
        res.update({f"x{i}": xs[i] for i in range(32)})
        if hasf:
            fs = struct.unpack("<" + ("Q" if hasd else "I") * 32, out[32*ld:32*ld+32*fw])
            fn = ["ft0","ft1","ft2","ft3","ft4","ft5","ft6","ft7","fs0","fs1","fa0","fa1","fa2","fa3","fa4","fa5","fa6","fa7",
                  "fs2","fs3","fs4","fs5","fs6","fs7","fs8","fs9","fs10","fs11","ft8","ft9","ft10","ft11"]
            res.update({n: fs[i] for i, n in enumerate(fn)})
            res.update({f"f{i}": fs[i] for i in range(32)})
        return res

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlen", type=int, default=32); ap.add_argument("--march"); ap.add_argument("--vlen", type=int, default=128)
    ap.add_argument("file")
    a = ap.parse_args()
    print(json.dumps(run(open(a.file).read(), a.xlen, a.march, a.vlen)))
