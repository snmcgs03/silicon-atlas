#!/usr/bin/env python3
"""uarch_model.py : trace-driven timing models for Volume 4 (superscalar and out-of-order).

Input: an instruction trace "pc insn priv" per retired instruction, as printed by
tb/tb_mc.sv with +trace (16-bit compressed instructions appear as 0000xxxx).

Every model reads the same trace and predicts how many clocks a machine would need.
What is modelled: register dependencies, functional-unit latencies, issue width,
instruction-window (ROB) size, branch prediction (gshare + BTB + RAS, simulated on the
trace) and the refill penalty of a misprediction. What is not: caches (every load hits,
latency LOAD_LAT), memory dependencies, structural hazards beyond one divider and the
per-cycle limits stated. The scalar in-order model is checked against the RTL pipeline.

usage: uarch_model.py trace.txt
"""
import sys
from collections import deque

LAT = {"alu": 1, "mul": 3, "div": 20, "load": 2, "store": 1, "br": 1, "jal": 1, "jalr": 1, "sys": 1}

def decode(w):
    """-> (class, rd, rs1, rs2, length) ; registers None when absent or x0"""
    if w & 3 != 3:                                   # compressed: classify from the quadrant/funct3
        q, f3 = w & 3, (w >> 13) & 7
        rd = (w >> 7) & 31; rs2 = (w >> 2) & 31; p1 = 8 + ((w >> 7) & 7); p2 = 8 + ((w >> 2) & 7)
        n = lambda r: r or None
        if q == 0:
            if f3 == 0: return ("alu", p2, 2, None, 2)
            if f3 == 2: return ("load", p2, p1, None, 2)
            if f3 == 6: return ("store", None, p1, p2, 2)
            return ("sys", None, None, None, 2)
        if q == 1:
            if f3 in (0, 2, 3): return ("alu", n(rd), n(rd) if f3 != 2 else None, None, 2)
            if f3 == 1: return ("jal", 1, None, None, 2)
            if f3 == 5: return ("jal", None, None, None, 2)
            if f3 in (6, 7): return ("br", None, p1, None, 2)
            if (w >> 10) & 3 == 3: return ("alu", p1, p1, p2, 2)
            return ("alu", p1, p1, None, 2)
        if f3 == 0: return ("alu", n(rd), n(rd), None, 2)
        if f3 == 2: return ("load", n(rd), 2, None, 2)
        if f3 == 6: return ("store", None, 2, n(rs2), 2)
        if f3 == 4:
            b12 = (w >> 12) & 1
            if rs2 == 0 and rd: return ("jalr", 1 if b12 else None, rd, None, 2)
            if rs2: return ("alu", n(rd), n(rd) if b12 else None, rs2, 2)
        return ("sys", None, None, None, 2)
    op = w & 0x7F; rd = (w >> 7) & 31 or None; rs1 = (w >> 15) & 31 or None; rs2 = (w >> 20) & 31 or None
    f7 = w >> 25
    if op in (0x37, 0x17): return ("alu", rd, None, None, 4)
    if op == 0x6F: return ("jal", rd, None, None, 4)
    if op == 0x67: return ("jalr", rd, rs1, None, 4)
    if op == 0x63: return ("br", None, rs1, rs2, 4)
    if op == 0x03: return ("load", rd, rs1, None, 4)
    if op == 0x23: return ("store", None, rs1, rs2, 4)
    if op == 0x13: return ("alu", rd, rs1, None, 4)
    if op == 0x33:
        if f7 == 1: return ("div" if (w >> 14) & 1 else "mul", rd, rs1, rs2, 4)
        return ("alu", rd, rs1, rs2, 4)
    if op == 0x2F: return ("load", rd, rs1, rs2, 4)   # AMO: treat as a load
    return ("sys", rd, rs1, None, 4)

class Predictor:
    """gshare (2^12 two-bit counters) + 1024-entry BTB + 16-entry RAS, trained on the trace."""
    def __init__(self, bits=12):
        self.bits, self.bht, self.btb, self.ras, self.ghr = bits, [1] * (1 << bits), {}, [], 0
    def mispredicts(self, pc, cls, rd, rs1, taken, target, length):
        wrong = False
        if cls == "br":
            i = ((pc >> 1) ^ self.ghr) & ((1 << self.bits) - 1)
            pred = self.bht[i] >= 2
            wrong = pred != taken or (taken and self.btb.get(pc) != target)
            self.bht[i] = min(3, self.bht[i] + 1) if taken else max(0, self.bht[i] - 1)
            self.ghr = ((self.ghr << 1) | taken) & ((1 << self.bits) - 1)
        elif cls == "jal":
            wrong = self.btb.get(pc) != target
        elif cls == "jalr":
            if rd is None and rs1 in (1, 5) and self.ras: wrong = self.ras.pop() != target
            else: wrong = self.btb.get(pc) != target
        if cls in ("jal", "jalr") and rd in (1, 5): self.ras = (self.ras + [pc + length])[-16:]
        if taken: self.btb[pc] = target
        return wrong

def load(path):
    import re
    pat = re.compile(r"([0-9a-f]{8}) ([0-9a-f]{8}) p\d")      # console text may share a line
    return [(int(m.group(1), 16), int(m.group(2), 16)) for line in open(path) for m in pat.finditer(line)]

def annotate(tr, perfect=False):
    bp = Predictor(); out = []
    for k, (pc, w) in enumerate(tr):
        cls, rd, rs1, rs2, ln = decode(w)
        nxt = tr[k + 1][0] if k + 1 < len(tr) else pc + ln
        taken = nxt != pc + ln
        mis = False if perfect or cls not in ("br", "jal", "jalr") else bp.mispredicts(pc, cls, rd, rs1, taken, nxt, ln)
        out.append((cls, rd, rs1, rs2, mis))
    return out

def inorder(ins, width=1, penalty=2):
    """In-order: up to 'width' instructions issue per clock if their operands are ready;
    at most one memory access and one branch per clock; a misprediction stalls fetch."""
    ready = [0] * 32; cycle = 0; k = 0; n = len(ins); div_free = 0
    while k < n:
        issued = mem = br = 0; stop = False
        while issued < width and k < n and not stop:
            cls, rd, rs1, rs2, mis = ins[k]
            t = max(ready[r] for r in (rs1, rs2) if r) if (rs1 or rs2) else 0
            if t > cycle or (cls in ("load", "store") and mem) or (cls in ("br", "jal", "jalr") and br) \
               or (cls == "div" and div_free > cycle): break
            if cls == "div": div_free = cycle + LAT["div"]
            if rd: ready[rd] = cycle + LAT[cls]
            mem += cls in ("load", "store"); br += cls in ("br", "jal", "jalr"); issued += 1; k += 1
            if mis: cycle += penalty; stop = True
        cycle += 1
    return cycle

def ooo(ins, width=4, rob=64, penalty=8, mem_ports=2):
    """Out-of-order: fetch/dispatch 'width' per clock in order; an instruction issues when its
    operands are ready and an issue slot is free ('width' per clock, 'mem_ports' of them for
    loads and stores, one unpipelined divider); it can only
    enter the window when the instruction 'rob' places older has committed; commit is in order,
    'width' per clock. A mispredicted branch blocks fetch until it executes, plus 'penalty'."""
    n = len(ins); ready = [0] * 32
    dispatch = [0] * n; done = [0] * n; commit = [0] * n
    fetch_t = 0; slot = 0; div_free = 0
    used, memused = {}, {}
    for k, (cls, rd, rs1, rs2, mis) in enumerate(ins):
        if slot == width: fetch_t += 1; slot = 0
        d = fetch_t
        if k >= rob: d = max(d, commit[k - rob] + 1)                 # window full
        if d > fetch_t: fetch_t = d; slot = 0
        slot += 1
        dispatch[k] = d
        start = max([d + 1] + [ready[r] for r in (rs1, rs2) if r])
        if cls == "div": start = max(start, div_free)
        ismem = cls in ("load", "store")
        while used.get(start, 0) >= width or (ismem and memused.get(start, 0) >= mem_ports): start += 1
        used[start] = used.get(start, 0) + 1
        if ismem: memused[start] = memused.get(start, 0) + 1
        if cls == "div": div_free = start + LAT["div"]
        done[k] = start + LAT[cls]
        if rd: ready[rd] = done[k]
        c = max(done[k], commit[k - 1] if k else 0)
        if k >= width and commit[k - width] >= c: c = commit[k - width] + 1   # commit width
        commit[k] = c
        if mis: fetch_t = done[k] + penalty; slot = 0
    return commit[-1] + 1 if n else 0

def main():
    tr = load(sys.argv[1]); ins = annotate(tr); perf = annotate(tr, perfect=True)
    n = len(ins); mis = sum(1 for x in ins if x[4]); cti = sum(1 for x in ins if x[0] in ("br", "jal", "jalr"))
    print(f"{n} instructions, {cti} branches/jumps, {mis} mispredicted by gshare+BTB+RAS ({100*mis/max(cti,1):.1f}%)")
    rows = [("in-order scalar, 2-cycle mispredict (the p5 pipeline)", inorder(ins, 1, 2)),
            ("in-order dual issue, 3-cycle mispredict", inorder(ins, 2, 3)),
            ("out-of-order 2-wide, 32-entry window, 8-cycle mispredict", ooo(ins, 2, 32, 8)),
            ("out-of-order 4-wide, 64-entry window", ooo(ins, 4, 64, 8)),
            ("out-of-order 4-wide, 192-entry window", ooo(ins, 4, 192, 8)),
            ("out-of-order 8-wide, 512-entry window", ooo(ins, 8, 512, 8)),
            ("out-of-order 8-wide, 512-entry window, perfect prediction", ooo(perf, 8, 512, 8))]
    for name, cyc in rows:
        print(f"  {name:62s} {cyc:9d} clocks  IPC {n / cyc:5.2f}")

if __name__ == "__main__":
    main()
