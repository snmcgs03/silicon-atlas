#!/usr/bin/env python3
"""atpg.py : stuck-at fault simulation and test-pattern selection for a full-scan netlist.

Fault model   single stuck-at-0 and stuck-at-1 on every net of the combinational core (scan cuts the flops,
              so flop outputs are controllable inputs and flop inputs are observable outputs).
Patterns      random, applied 64 at a time (bit-parallel: each Python int carries 64 patterns).
Fault drop    a fault is detected when any observable output differs from the good machine; it is then dropped.
Compaction    only pattern words that detect at least one new fault are kept.
Untested      faults left after the random phase are then checked for redundancy by exhaustive simulation of
              their input cone when the cone has at most 20 inputs; the rest are reported as random-resistant
              (a deterministic ATPG such as PODEM or a SAT-based generator would target them).
"""
import random

def run(comb, words=200, seed=1, W=64):
    M = (1 << W) - 1; rng = random.Random(seed)
    faults = [(n, sv) for n in range(2, comb.n) for sv in (0, 1)]
    pos = comb.pos; first = {}                                  # first gate index that writes net n
    for k, (o, ins, c, nm) in enumerate(comb.code): first.setdefault(o, k)
    readers = {}
    for k, (o, ins, c, nm) in enumerate(comb.code):
        for i in ins: readers.setdefault(i, []).append(k)
    def start_of(n):                                            # earliest gate whose result can change
        if n in comb.pis_set: return min(readers.get(n, [len(comb.code)]))
        return first.get(n, len(comb.code))
    live = set(faults); curve = []; kept = 0; g_tmpl = {"M": M}
    for w in range(words):
        pis = [rng.getrandbits(W) for _ in comb.pis]
        good = comb.sim(pis, M)
        newly = []
        for (n, sv) in list(live):
            gv = good[n]; fv = M if sv else 0
            if gv == fv: continue                               # this word never excites the fault
            v = good[:]; v[n] = fv; g = {"v": v, "M": M}
            for o, ins, c, nm in comb.code[start_of(n):]:
                if o == n: continue
                v[o] = M if c == "M" else 0 if c == "0" else eval(c, g)
            if any(v[p] != good[p] for p in pos): newly.append((n, sv))
        for f in newly: live.discard(f)
        if newly: kept += 1
        curve.append(((w + 1) * W, len(faults) - len(live)))
        if not live: break
    # redundancy check on the survivors: exhaustive over the fault's input cone
    drv = {o: (ins, k) for k, (o, ins, c, nm) in enumerate(comb.code)}
    def cone(n, seen):
        if n in seen: return
        seen.add(n)
        if n in drv:
            for i in drv[n][0]: cone(i, seen)
    redundant, resistant = 0, 0
    for (n, sv) in live:
        # observability needs the fanout cone too; check exhaustively over all inputs feeding any output the fault reaches
        reach = {n}; changed = True
        for o, ins, c, nm in comb.code:
            if any(i in reach for i in ins): reach.add(o)
        outs = [p for p in pos if p in reach]
        sup = set()
        for p in outs: cone(p, sup)
        sup_in = [p for p in comb.pis if p in sup]
        if len(sup_in) > 20 or not outs:
            if not outs: redundant += 1
            else: resistant += 1
            continue
        N = 1 << len(sup_in); Wd = N; MM = (1 << Wd) - 1
        pis = []
        for p in comb.pis:
            if p in sup_in:
                k = sup_in.index(p); pis.append(sum(1 << j for j in range(N) if (j >> k) & 1))
            else: pis.append(0)
        good = comb.sim(pis, MM); bad = comb.sim(pis, MM, fault=(n, sv))
        if any(good[p] != bad[p] for p in outs): resistant += 1
        else: redundant += 1
    det = len(faults) - len(live)
    return dict(faults=len(faults), detected=det, redundant=redundant, resistant=resistant,
                coverage=round(100 * det / len(faults), 2), test_coverage=round(100 * det / (len(faults) - redundant), 2),
                patterns=kept * W, curve=curve, scan_inputs=len(comb.pis), scan_outputs=len(pos))
