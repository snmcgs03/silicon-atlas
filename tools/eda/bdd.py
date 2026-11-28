#!/usr/bin/env python3
"""bdd.py : reduced ordered binary decision diagrams (ROBDDs).
Nodes are (var, low, high) in a unique table, so every Boolean function has exactly one node for a given
variable order: two circuits are equivalent iff their output nodes are the same integer. Operations go
through ITE (if-then-else) with a computed table."""
class BDD:
    def __init__(self, nvars):
        self.n = nvars; self.nodes = [(nvars, 0, 0), (nvars, 1, 1)]; self.uniq = {}; self.memo = {}
    def mk(self, v, lo, hi):
        if lo == hi: return lo
        k = (v, lo, hi)
        if k not in self.uniq: self.uniq[k] = len(self.nodes); self.nodes.append(k)
        return self.uniq[k]
    def var(self, i): return self.mk(i, 0, 1)
    def ite(self, f, g, h):
        if f == 1: return g
        if f == 0: return h
        if g == h: return g
        if g == 1 and h == 0: return f
        k = (f, g, h)
        if k in self.memo: return self.memo[k]
        v = min(self.nodes[f][0], self.nodes[g][0], self.nodes[h][0])
        def cof(x, b):
            nv, lo, hi = self.nodes[x]
            return (hi if b else lo) if nv == v else x
        r = self.mk(v, self.ite(cof(f, 0), cof(g, 0), cof(h, 0)), self.ite(cof(f, 1), cof(g, 1), cof(h, 1)))
        self.memo[k] = r; return r
    def NOT(self, a): return self.ite(a, 0, 1)
    def AND(self, a, b): return self.ite(a, b, 0)
    def OR(self, a, b): return self.ite(a, 1, b)
    def XOR(self, a, b): return self.ite(a, self.NOT(b), b)
    def size(self, roots):
        seen = set(); st = list(roots)
        while st:
            x = st.pop()
            if x < 2 or x in seen: continue
            seen.add(x); st += [self.nodes[x][1], self.nodes[x][2]]
        return len(seen)
    def witness(self, f):
        """an assignment that makes f true (path to the 1 terminal), as {var: bit}"""
        a = {}
        while f > 1:
            v, lo, hi = self.nodes[f]
            if hi != 0: a[v] = 1; f = hi
            else: a[v] = 0; f = lo
        return a if f == 1 else None

def from_liberty_expr(bdd, expr, env):
    """evaluate a Liberty function string over BDD nodes; env maps pin name -> node"""
    import re
    toks = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|[!()&|^]|[01]", expr); pos = 0
    def peek(): return toks[pos] if pos < len(toks) else None
    def eat(): nonlocal pos; t = toks[pos]; pos += 1; return t
    def prim():
        t = eat()
        if t == "!": return bdd.NOT(prim())
        if t == "(": r = orx(); eat(); return r
        if t in ("0", "1"): return int(t)
        return env[t]
    def andx():
        r = prim()
        while peek() == "&": eat(); r = bdd.AND(r, prim())
        return r
    def xorx():
        r = andx()
        while peek() == "^": eat(); r = bdd.XOR(r, andx())
        return r
    def orx():
        r = xorx()
        while peek() == "|": eat(); r = bdd.OR(r, xorx())
        return r
    return orx()
