#!/usr/bin/env python3
"""qm.py : two-level logic minimisation, Quine-McCluskey.
  1. prime implicants: merge minterms (and don't-cares) differing in one bit, repeatedly
  2. cover: essential primes first, then the remaining minterms by exact branch-and-bound (small cases)
     or greedy (largest cover first) when the table is big
A cube is (value, mask): mask bits are "don't care" positions."""
from itertools import combinations

def primes(n, on, dc=()):
    cur = {(m, 0) for m in set(on) | set(dc)}; pr = set()
    while cur:
        nxt = set(); used = set()
        groups = {}
        for v, m in cur: groups.setdefault((m, bin(v).count("1")), []).append((v, m))
        for (m, k), cubes in groups.items():
            for v, _ in cubes:
                for v2, _ in groups.get((m, k + 1), []):
                    d = v ^ v2
                    if d & (d - 1) == 0 and v & d == 0:
                        nxt.add((v, m | d)); used.add((v, m)); used.add((v2, m))
        pr |= cur - used; cur = nxt
    return pr

def covers(c, x): return (x & ~c[1]) == c[0]

def minimise(n, on, dc=(), exact_limit=24):
    on = sorted(set(on)); P = sorted(primes(n, on, dc))
    if not on: return []
    chosen = []; left = set(on)
    while True:                                           # essential primes
        ess = set()
        for x in left:
            cs = [p for p in P if covers(p, x)]
            if len(cs) == 1: ess.add(cs[0])
        if not ess: break
        for p in ess: chosen.append(p); left -= {x for x in left if covers(p, x)}
        P = [p for p in P if p not in ess]
    if left:
        cand = [p for p in P if any(covers(p, x) for x in left)]
        best = None
        if len(cand) <= exact_limit:                      # exact: smallest number of cubes, then fewest literals
            for k in range(1, len(cand) + 1):
                for combo in combinations(cand, k):
                    if all(any(covers(p, x) for p in combo) for x in left):
                        lit = sum(n - bin(p[1]).count("1") for p in combo)
                        if best is None or lit < best[0]: best = (lit, combo)
                if best: break
            chosen += list(best[1])
        else:                                             # greedy
            while left:
                p = max(cand, key=lambda c: sum(covers(c, x) for x in left))
                chosen.append(p); left -= {x for x in left if covers(p, x)}
    return chosen

def to_str(cubes, names):
    n = len(names); terms = []
    for v, m in cubes:
        lits = [(names[n - 1 - i] if (v >> i) & 1 else names[n - 1 - i] + "'") for i in reversed(range(n)) if not (m >> i) & 1]
        terms.append("".join(lits) or "1")
    return " + ".join(terms) or "0"
