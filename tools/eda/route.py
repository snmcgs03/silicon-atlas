#!/usr/bin/env python3
"""route.py : global routing on a grid of tiles (gcells), negotiated congestion (PathFinder).
Every multi-pin net is split into two-pin connections by a minimum spanning tree over its pins; each
connection is routed by A* on the tile grid. Edge cost = 1 + history + present overuse penalty; after each
iteration, overflowing edges raise their history cost, and every net is ripped up and re-routed, so nets
negotiate for scarce edges until no edge carries more wires than its capacity."""
import heapq, math

def mst(pins):
    pins = list(dict.fromkeys(pins)); inT = [pins[0]]; out = pins[1:]; edges = []
    while out:
        a, b = min(((p, q) for p in inT for q in out), key=lambda e: abs(e[0][0] - e[1][0]) + abs(e[0][1] - e[1][1]))
        edges.append((a, b)); inT.append(b); out.remove(b)
    return edges

def route(nets, nx, ny, cap, iters=8):
    """nets: list of pin lists [(tx, ty), ...]. Returns (paths per net, stats per iteration)"""
    hist = {}; use = {}; stats = []
    def ekey(a, b): return (a, b) if a < b else (b, a)
    def cost(e, pres):
        u = use.get(e, 0)
        return (1 + hist.get(e, 0)) * (1 + pres * max(0, u + 1 - cap))
    paths = [[] for _ in nets]
    for it in range(iters):
        pres = 0.5 * (2 ** it)
        for k, pins in enumerate(nets):
            for e in paths[k]: use[e] -= 1
            paths[k] = []
            for a, b in mst(pins):
                # A*
                dist = {a: 0.0}; prev = {}; pq = [(abs(a[0] - b[0]) + abs(a[1] - b[1]), 0.0, a)]
                while pq:
                    f, g, p = heapq.heappop(pq)
                    if p == b: break
                    if g > dist.get(p, 1e18): continue
                    for q in ((p[0] + 1, p[1]), (p[0] - 1, p[1]), (p[0], p[1] + 1), (p[0], p[1] - 1)):
                        if not (0 <= q[0] < nx and 0 <= q[1] < ny): continue
                        ng = g + cost(ekey(p, q), pres)
                        if ng < dist.get(q, 1e18):
                            dist[q] = ng; prev[q] = p
                            heapq.heappush(pq, (ng + abs(q[0] - b[0]) + abs(q[1] - b[1]), ng, q))
                p = b
                while p != a:
                    e = ekey(prev[p], p)
                    if e not in paths[k]: paths[k].append(e); use[e] = use.get(e, 0) + 1
                    p = prev[p]
        over = {e: u - cap for e, u in use.items() if u > cap}
        for e, o in over.items(): hist[e] = hist.get(e, 0) + o
        stats.append(dict(iter=it + 1, wirelength=sum(len(p) for p in paths), overflow_edges=len(over), overflow=sum(over.values())))
        if not over: break
    return paths, stats, use
