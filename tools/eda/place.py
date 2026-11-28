#!/usr/bin/env python3
"""place.py : standard-cell placement of a Yosys JSON netlist (mapped to a Liberty library).
  random      cells at random legal sites                        (the baseline)
  quadratic   minimise sum of squared wire lengths, clique net model (weight 1/(k-1) per pin pair),
              IO pins fixed on the boundary: two linear systems  L x = b_x,  L y = b_y
  legalise    rows by y, then pack each row by x (Tetris-like), so no cells overlap
  anneal      simulated annealing on the legal placement: swap two cells, accept worse moves with
              probability exp(-delta / T), T falling geometrically
Cost: half-perimeter wirelength (HPWL), the standard estimate of routed length."""
import json, math, random
import numpy as np
ROW_H = 2.72; SITE = 0.46

class Design:
    def __init__(self, netlist_json, lib, util=0.5):
        nl = json.loads(open(netlist_json).read())
        m = next(v for v in nl["modules"].values() if v.get("attributes", {}).get("top"))
        cells = lib["cells"]; self.names = list(m["cells"]); idx = {n: i for i, n in enumerate(self.names)}
        self.w = np.array([max(SITE, math.ceil(cells[m["cells"][n]["type"]]["area"] / ROW_H / SITE) * SITE) for n in self.names])
        area = float((self.w * ROW_H).sum()); side = math.sqrt(area / util)
        self.rows = max(1, int(side / ROW_H)); self.W = side; self.H = self.rows * ROW_H
        nets = {}
        for n, c in m["cells"].items():
            for p, bits in c["connections"].items():
                b = bits[0]
                if not isinstance(b, str): nets.setdefault(b, []).append(idx[n])
        ports = [(pn, b) for pn, p in m["ports"].items() for b in p["bits"] if not isinstance(b, str)]
        self.pads = {}                                         # net -> pad position on the boundary
        for k, (pn, b) in enumerate(ports):
            t = (k + 0.5) / len(ports) * 4; s = t % 1
            pos = [(s * self.W, 0), (self.W, s * self.H), ((1 - s) * self.W, self.H), (0, (1 - s) * self.H)][int(t)]
            self.pads[b] = pos
        self.nets = [(sorted(set(v)), self.pads.get(b)) for b, v in nets.items() if len(set(v)) + (b in self.pads) >= 2]
        self.n = len(self.names)
    def hpwl(self, x, y):
        t = 0.0
        for cs, pad in self.nets:
            xs = list(x[cs]); ys = list(y[cs])
            if pad: xs.append(pad[0]); ys.append(pad[1])
            t += max(xs) - min(xs) + max(ys) - min(ys)
        return t
    def random(self, seed=1):
        rng = np.random.default_rng(seed); return self.legalise(rng.uniform(0, self.W, self.n), rng.uniform(0, self.H, self.n))
    def quadratic(self):
        L = np.zeros((self.n, self.n)); bx = np.zeros(self.n); by = np.zeros(self.n)
        for cs, pad in self.nets:
            k = len(cs) + (pad is not None); wgt = 1.0 / (k - 1)
            for i in range(len(cs)):
                for j in range(i + 1, len(cs)):
                    a, b = cs[i], cs[j]; L[a, a] += wgt; L[b, b] += wgt; L[a, b] -= wgt; L[b, a] -= wgt
                if pad: L[cs[i], cs[i]] += wgt; bx[cs[i]] += wgt * pad[0]; by[cs[i]] += wgt * pad[1]
        L += np.eye(self.n) * 1e-6
        x = np.linalg.solve(L, bx); y = np.linalg.solve(L, by)
        return x, y
    def legalise(self, x, y):
        """assign cells to rows in order of y (each row filled to its share of the width), then pack each
        row in order of x, spreading the free space evenly"""
        order = np.argsort(y); cap = self.W; rows = [[] for _ in range(self.rows)]; r = 0; used = 0.0
        total = self.w.sum(); per_row = total / self.rows
        for i in order:
            if used + self.w[i] > per_row * 1.02 and r < self.rows - 1: r += 1; used = 0.0
            rows[r].append(i); used += self.w[i]
        lx = np.zeros(self.n); ly = np.zeros(self.n)
        for r, cs in enumerate(rows):
            cs.sort(key=lambda i: x[i]); free = max(0.0, cap - sum(self.w[i] for i in cs)); gap = free / (len(cs) + 1) if cs else 0
            pos = gap
            for i in cs: lx[i] = pos + self.w[i] / 2; ly[i] = (r + 0.5) * ROW_H; pos += self.w[i] + gap
        return lx, ly
    def anneal(self, x, y, moves=40000, seed=2):
        """swap pairs of similar-width cells (keeps the placement legal); incremental HPWL over affected nets"""
        rng = random.Random(seed); x = x.copy(); y = y.copy()
        nets_of = [[] for _ in range(self.n)]
        for k, (cs, pad) in enumerate(self.nets):
            for c in cs: nets_of[c].append(k)
        def net_len(k):
            cs, pad = self.nets[k]; xs = list(x[cs]); ys = list(y[cs])
            if pad: xs.append(pad[0]); ys.append(pad[1])
            return max(xs) - min(xs) + max(ys) - min(ys)
        by_w = {}
        for i in range(self.n): by_w.setdefault(round(self.w[i], 2), []).append(i)
        groups = [g for g in by_w.values() if len(g) > 1]
        T = self.W / 4; cost = self.hpwl(x, y); acc = 0
        for t in range(moves):
            g = rng.choice(groups); a, b = rng.sample(g, 2)
            ks = set(nets_of[a]) | set(nets_of[b]); before = sum(net_len(k) for k in ks)
            x[a], x[b] = x[b], x[a]; y[a], y[b] = y[b], y[a]
            d = sum(net_len(k) for k in ks) - before
            if d <= 0 or rng.random() < math.exp(-d / T): cost += d; acc += 1
            else: x[a], x[b] = x[b], x[a]; y[a], y[b] = y[b], y[a]
            T *= 0.9997
        return x, y
