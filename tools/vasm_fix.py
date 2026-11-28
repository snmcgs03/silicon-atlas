#!/usr/bin/env python3
"""vasm_fix.py : assemble vector code that the assembler refuses, as raw words.

LLVM refuses some vector instructions whose register choices are illegal (a widening destination that
overlaps its source, vd = v0 under a mask, a misaligned vmv<nr>r.v ...). Those are exactly the cases a
legality check in hardware must catch, so random tests want them. For each refused line this tool
assembles a stand-in with legal registers (v8, v16, v24), then writes the original register numbers into
the encoding's register fields and emits the result as `.word`.

usage: vasm_fix.py in.S out.S CLANG_ARGS...      (CLANG_ARGS: the target/march flags, without -o)
"""
import re, subprocess, sys, tempfile, os

src, dst, cargs = sys.argv[1], sys.argv[2], sys.argv[3:]
FMA = {"vmacc", "vnmsac", "vmadd", "vnmsub", "vwmaccu", "vwmacc", "vwmaccsu", "vwmaccus", "vfmacc", "vfnmacc",
       "vfmsac", "vfnmsac", "vfmadd", "vfnmadd", "vfmsub", "vfnmsub", "vfwmacc", "vfwnmacc", "vfwmsac", "vfwnmsac"}

def field(mnem, ops, i):
    """bit position of operand i's register field"""
    if i == 0: return 7
    base = mnem.split(".")[0]
    if len(ops) > 1 and ops[1].startswith("("): return 20                  # indexed load/store: vd, (rs1), vs2
    if mnem == "vmv.v.v": return 15
    if base in FMA: return 15 if i == 1 else 20
    return 20 if i == 1 else 15

def errors(path):
    r = subprocess.run(["clang"] + cargs + ["-c", path, "-o", os.devnull], capture_output=True, text=True)
    return sorted({int(m.group(1)) for m in re.finditer(r":(\d+):\d+: error", r.stderr)})

lines = open(src).read().split("\n")
for _ in range(4):
    tmp = tempfile.mktemp(suffix=".S"); open(tmp, "w").write("\n".join(lines)); bad = errors(tmp); os.remove(tmp)
    if not bad: break
    subs, info = [], []
    for ln in bad:
        text = lines[ln - 1].strip()
        mnem, _, rest = text.partition(" ")
        ops = [o.strip() for o in rest.split(",")] if rest else []
        new, patch, k = [], [], 0
        for i, o in enumerate(ops):
            implicit_v0 = o == "v0" and i == len(ops) - 1 and re.search(r"\.v[vxif]m$", mnem)
            if re.fullmatch(r"v\d+", o) and not implicit_v0:
                new.append(["v8", "v16", "v24"][k]); patch.append((field(mnem, ops, i), int(o[1:]))); k += 1
            else: new.append(o)
        subs.append(f"  {mnem} {', '.join(new)}"); info.append((ln, patch))
    tmp = tempfile.mktemp(suffix=".S"); obj = tmp + ".o"
    open(tmp, "w").write(".option norvc\n.text\n" + "\n".join(subs) + "\n")
    r = subprocess.run(["clang"] + cargs + ["-c", tmp, "-o", obj], capture_output=True, text=True)
    if r.returncode:                                        # a stand-in still fails: drop those lines
        for b in {int(m.group(1)) - 2 for m in re.finditer(r":(\d+):\d+: error", r.stderr)}:
            lines[info[b - 1][0] - 1] = "  nop  # (dropped: not encodable)"
        os.remove(tmp); continue
    subprocess.run(["llvm-objcopy", "-O", "binary", "-j", ".text", obj, tmp + ".bin"], check=True)
    raw = open(tmp + ".bin", "rb").read()
    for f in (tmp, obj, tmp + ".bin"): os.remove(f)
    words = [int.from_bytes(raw[4 * j:4 * j + 4], "little") for j in range(len(raw) // 4)]
    for (ln, patch), w in zip(info, words):
        for pos, reg in patch: w = (w & ~(0x1F << pos)) | (reg << pos)
        lines[ln - 1] = f"  .word 0x{w:08x}  # {lines[ln - 1].strip()}"
open(dst, "w").write("\n".join(lines))
