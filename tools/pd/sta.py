#!/usr/bin/env python3
"""sta.py : static timing analysis of a gate-level netlist (Yosys JSON) against a Liberty library.

Model (pre-layout, ideal clock):
  - net load      = sum of fanout pin capacitances + WIRE_CAP per fanout (wire estimate) + PORT_CAP at outputs
  - startpoints   primary inputs (arrival 0, slew IN_SLEW) and flip-flop Q pins (clock-to-Q from the table)
  - endpoints     flip-flop D pins (setup from the table) and primary outputs
  - propagation   rise and fall arrival and slew kept separately; unateness decides which input edge
                  causes which output edge; worst (latest) arrival and its slew win at each pin
  - result        minimum clock period = worst (arrival + setup), and the critical path traced back
Asynchronous set/reset arcs (timing_type clear/preset, recovery/removal) are not analysed.

    python3 tools/pd/sta.py build/pd/v0_atlas8.json build/pdk/sky130_fd_sc_hd__tt_025C_1v80.lib
"""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from liberty import load, lookup

WIRE_CAP, PORT_CAP, IN_SLEW, CLK_SLEW = 0.0015, 0.005, 0.05, 0.10   # pF, pF, ns, ns

MAX_FANOUT, BUF = 10, "sky130_fd_sc_hd__buf_4"

def repair_fanout(m, lib):
    """Buffer every net with more than MAX_FANOUT loads: split the loads into groups of MAX_FANOUT, drive each
    group from a new buffer, and repeat on the driver net until it obeys the limit (a balanced buffer tree).
    This is the job of a "repair design" step in place-and-route. Returns the number of buffers inserted."""
    cells = lib["cells"]; loads = {}
    for iname, c in m["cells"].items():
        for pin, bits in c["connections"].items():
            b = bits[0]
            if not isinstance(b, str) and cells[c["type"]]["pins"][pin]["dir"] != "output":
                loads.setdefault(b, []).append((iname, pin))
    nxt = 1 + max([b for c in m["cells"].values() for bits in c["connections"].values() for b in bits if not isinstance(b, str)] +
                  [b for p in m["ports"].values() for b in p["bits"] if not isinstance(b, str)])
    nbuf = 0; work = [n for n, l in loads.items() if len(l) > MAX_FANOUT]
    while work:
        n = work.pop(); ls = loads[n]
        if len(ls) <= MAX_FANOUT: continue
        groups = [ls[k:k + MAX_FANOUT] for k in range(0, len(ls), MAX_FANOUT)]
        new = []
        for g in groups:
            nb = nxt; nxt += 1; bname = f"fanout_buf_{nbuf}"; nbuf += 1
            m["cells"][bname] = {"type": BUF, "connections": {"A": [n], "X": [nb]}}
            for i, p in g: m["cells"][i]["connections"][p] = [nb]
            loads[nb] = g; new.append((bname, "A"))
        loads[n] = new
        if len(new) > MAX_FANOUT: work.append(n)
    return nbuf

def analyse(netlist_json, lib, top=None, repair=True):
    nl = json.loads(pathlib.Path(netlist_json).read_text())
    mods = nl["modules"]; top = top or next(m for m, v in mods.items() if v.get("attributes", {}).get("top"))
    m = mods[top]; cells = lib["cells"]
    nbuf = repair_fanout(m, lib) if repair else 0
    drv, loads = {}, {}                                   # net -> (inst, pin) ; net -> [(inst, pin)]
    for pn, p in m["ports"].items():
        for b in p["bits"]:
            if isinstance(b, str): continue
            if p["direction"] == "input": drv[b] = ("<in>", pn)
            else: loads.setdefault(b, []).append(("<out>", pn))
    insts = {}
    for iname, c in m["cells"].items():
        lc = cells[c["type"]]; insts[iname] = c
        for pin, bits in c["connections"].items():
            b = bits[0]
            if isinstance(b, str): continue
            if lc["pins"][pin]["dir"] == "output": drv[b] = (iname, pin)
            else: loads.setdefault(b, []).append((iname, pin))
    def cap(net):
        c = 0.0
        for i, p in loads.get(net, []):
            c += PORT_CAP if i == "<out>" else cells[insts[i]["type"]]["pins"][p]["cap"] + WIRE_CAP
        return c
    def net_of(i, p):
        if p not in insts[i]["connections"]: return None
        b = insts[i]["connections"][p][0]; return None if isinstance(b, str) else b
    # arrival[net] = {"r": (t, slew, prev), "f": (...)}; prev = (net, edge, inst) for path tracing
    arr = {}
    for b, (i, p) in drv.items():
        if i == "<in>": arr[b] = {"r": (0.0, IN_SLEW, None), "f": (0.0, IN_SLEW, None)}
        else:
            lc = cells[insts[i]["type"]]
            if lc["ff"]:
                for a in lc["pins"][p]["arcs"]:
                    if a["type"] == "rising_edge":
                        L = cap(b)
                        arr[b] = {"r": (lookup(a["cell_rise"], CLK_SLEW, L), lookup(a["rise_transition"], CLK_SLEW, L), ("clk", "r", i)),
                                  "f": (lookup(a["cell_fall"], CLK_SLEW, L), lookup(a["fall_transition"], CLK_SLEW, L), ("clk", "f", i))}
    # topological order over combinational cells
    comb = [i for i, c in insts.items() if not cells[c["type"]]["ff"]]
    indeg, users = {}, {}
    for i in comb:
        lc = cells[insts[i]["type"]]; ins = [net_of(i, p) for p, v in lc["pins"].items() if v["dir"] == "input"]
        pend = [n for n in ins if n is not None and n not in arr]
        indeg[i] = len(set(pend))
        for n in set(pend): users.setdefault(n, []).append(i)
    ready = [i for i in comb if indeg[i] == 0]; done = 0
    while ready:
        i = ready.pop(); done += 1
        lc = cells[insts[i]["type"]]
        for op, pv in lc["pins"].items():
            if pv["dir"] != "output": continue
            o = net_of(i, op)
            if o is None: continue
            L = cap(o); best = {"r": (-1, 0, None), "f": (-1, 0, None)}
            for a in pv["arcs"]:
                n = net_of(i, a["from"]) if a["from"] in insts[i]["connections"] else None
                if n is None or n not in arr: continue
                for oe, d_key, s_key in (("r", "cell_rise", "rise_transition"), ("f", "cell_fall", "fall_transition")):
                    if d_key not in a: continue
                    ies = {"positive_unate": [oe], "negative_unate": ["f" if oe == "r" else "r"]}.get(a["sense"], ["r", "f"])
                    for ie in ies:
                        t0, s0, _ = arr[n][ie]
                        t = t0 + lookup(a[d_key], s0, L)
                        if t > best[oe][0]: best[oe] = (t, lookup(a[s_key], s0, L), (n, ie, i))
            arr[o] = best
            for u in users.get(o, []):
                indeg[u] -= 1
                if indeg[u] == 0: ready.append(u)
    assert done == len(comb), f"combinational loop or unconnected input: {len(comb) - done} cells not timed"
    # endpoints
    worst = (-1, None, None, 0.0)
    for i, c in insts.items():
        lc = cells[c["type"]]
        if not lc["ff"] or "D" not in lc["pins"]: continue
        n = net_of(i, "D")
        if n is None or n not in arr: continue
        for a in lc["pins"]["D"]["arcs"]:
            if a["type"] != "setup_rising": continue
            for e, k in (("r", "rise_constraint"), ("f", "fall_constraint")):
                t, s, _ = arr[n][e]; su = lookup(a[k], CLK_SLEW, s)
                if t + su > worst[0]: worst = (t + su, (n, e), i, su)
    for b, ls in loads.items():
        for i, p in ls:
            if i == "<out>" and b in arr:
                for e in "rf":
                    if arr[b][e][0] > worst[0]: worst = (arr[b][e][0], (b, e), "<out>:" + p, 0.0)
    # trace the critical path back
    path, (n, e) = [], worst[1]
    while True:
        t, s, prev = arr[n][e]
        if prev is None: path.append(("input", n, e, t)); break
        if prev[0] == "clk": path.append((insts[prev[2]]["type"].split("__")[-1] + " clk->Q", n, e, t)); break
        path.append((insts[prev[2]]["type"].split("__")[-1], n, e, t)); n, e = prev[0], prev[1]
    path.reverse()
    area = sum(cells[c["type"]]["area"] for c in insts.values())
    leak = sum(cells[c["type"]]["leak"] for c in insts.values())
    nff = sum(1 for c in insts.values() if cells[c["type"]]["ff"])
    return dict(top=top, period=round(worst[0], 3), fmax=round(1000 / worst[0], 1), endpoint=worst[2], setup=round(worst[3], 3),
                depth=len(path) - 1, path=[(g, round(t, 3)) for g, n, e, t in path],
                cells=len(insts), flops=nff, buffers=nbuf, area=round(area, 1), leak_nw=round(leak, 1))

if __name__ == "__main__":
    r = analyse(sys.argv[1], load(sys.argv[2]), repair="--no-repair" not in sys.argv)
    print(json.dumps({k: v for k, v in r.items() if k != "path"}))
    for g, t in r["path"]: print(f"  {t:7.3f}  {g}")
