#!/usr/bin/env python3
"""eda.py : Volume 13 measurements. The algorithms inside EDA tools, run on netlists from this repository.
  1. Quine-McCluskey two-level minimisation: 300 random functions, each result checked exhaustively
  2. BDD equivalence checking: ripple-carry vs Kogge-Stone adder netlists (SKY130), good and bad variable
     orders, and a mutant caught with a counterexample
  3. STA scaling: adder delay against width, ripple vs prefix
  4. placement (random, quadratic, legalised, annealed) and global routing (A*, negotiated congestion)
     of the SECDED netlist from Volume 12
Writes book/data/vol13.json and build/eda_tests.txt."""
import json, pathlib, random, sys, time
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(ROOT / "tools/pd"))
import qm, place, route
from bdd import BDD, from_liberty_expr
from liberty import load
from sta import analyse
import asic

LIB = load(asic.LIB); res = {}; ok = True; t0 = time.time()

# ---------------- 1. Quine-McCluskey
rng = random.Random(13); rows = []; bad = 0
for n in (4, 5, 6, 7, 8):
    cubes = lits = mins = 0; trials = 60
    for _ in range(trials):
        ms = list(range(1 << n)); rng.shuffle(ms)
        k_on = rng.randrange(1, (1 << n) // 2); k_dc = rng.randrange(0, (1 << n) // 8)
        on, dc = ms[:k_on], ms[k_on:k_on + k_dc]
        cov = qm.minimise(n, on, dc)
        f = {x for x in range(1 << n) if any(qm.covers(c, x) for c in cov)}
        if not (set(on) <= f and f <= set(on) | set(dc)): bad += 1
        cubes += len(cov); lits += sum(n - bin(c[1]).count("1") for c in cov); mins += len(on)
    rows.append(dict(n=n, minterms=round(mins / trials, 1), cubes=round(cubes / trials, 1), literals=round(lits / trials, 1),
                     sop_literals=round(mins * n / trials, 1)))
# the classic: seven-segment segment "a" for BCD digits 0-9, codes 10-15 don't care
seg_a = qm.minimise(4, [0, 2, 3, 5, 6, 7, 8, 9], [10, 11, 12, 13, 14, 15])
res["qm"] = dict(rows=rows, wrong=bad, seg_a=qm.to_str(seg_a, ["A", "B", "C", "D"]))
ok &= bad == 0
print("QM", rows, "wrong", bad, "| seg a =", res["qm"]["seg_a"])

# ---------------- 2. BDD equivalence of adder netlists
def netlist_bdd(jpath, order):
    nl = json.loads(pathlib.Path(jpath).read_text()); m = next(v for v in nl["modules"].values() if v.get("attributes", {}).get("top"))
    bdd = BDD(len(order)); val = {"0": 0, "1": 1}
    for pn, p in m["ports"].items():
        if p["direction"] == "input":
            for i, b in enumerate(p["bits"]): val[b] = bdd.var(order.index((pn, i)))
    cells = list(m["cells"].values()); done = set(); pending = cells
    while pending:
        rest = []
        for c in pending:
            lc = LIB["cells"][c["type"]]; ins = {p: bits[0] for p, bits in c["connections"].items() if lc["pins"][p]["dir"] == "input"}
            if all(b in val for b in ins.values()):
                env = {p: val[b] for p, b in ins.items()}
                for p, bits in c["connections"].items():
                    if lc["pins"][p]["dir"] == "output": val[bits[0]] = from_liberty_expr(bdd, lc["pins"][p]["func"], env)
            else: rest.append(c)
        assert len(rest) < len(pending); pending = rest
    outs = [val[b] for pn in ("s", "cout") for b in m["ports"][pn]["bits"]]
    return bdd, outs, m
eq = []
for W in (8, 16):
    jr = asic.synth_adder("v0_rca", W); jk = asic.synth_adder("v0_ks", W)
    inter = [("cin", 0)] + [x for i in range(W) for x in (("a", i), ("b", i))]
    sep = [("cin", 0)] + [("a", i) for i in range(W)] + [("b", i) for i in range(W)]
    row = dict(W=W)
    for name, order in (("interleaved", inter), ("separated", sep)):
        if name == "separated" and W > 12: row[name] = None; continue
        t = time.time()
        # one manager for both circuits, so equal functions are the same node
        bdd = BDD(len(order));
        b1, o1, _ = netlist_bdd(jr, order)
        b2, o2, _ = netlist_bdd(jk, order)
        # rebuild in a shared manager: simplest is to compare canonical truth via a shared build
        shared = BDD(len(order))
        def rebuild(src, root, memo):
            if root < 2: return root
            if root in memo: return memo[root]
            v, lo, hi = src.nodes[root]
            r = shared.mk(v, rebuild(src, lo, memo), rebuild(src, hi, memo)); memo[root] = r; return r
        m1, m2 = {}, {}
        s1 = [rebuild(b1, r, m1) for r in o1]; s2 = [rebuild(b2, r, m2) for r in o2]
        row[name] = dict(equal=s1 == s2, nodes=shared.size(s1), sec=round(time.time() - t, 2))
    eq.append(row); ok &= row["interleaved"]["equal"]
# mutant: change one cell of the 8-bit Kogge-Stone netlist and find a counterexample
jk = ROOT / "build/pd/v0_ks_8.json"; nl = json.loads(jk.read_text()); m = next(v for v in nl["modules"].values() if v.get("attributes", {}).get("top"))
victim = next(n for n, c in m["cells"].items() if c["type"].endswith("nand2_1"))
m["cells"][victim]["type"] = "sky130_fd_sc_hd__nor2_1"
(ROOT / "build/pd/ks8_mutant.json").write_text(json.dumps(nl))
W = 8; inter = [("cin", 0)] + [x for i in range(W) for x in (("a", i), ("b", i))]
b1, o1, _ = netlist_bdd(ROOT / "build/pd/v0_rca_8.json", inter); b2, o2, _ = netlist_bdd(ROOT / "build/pd/ks8_mutant.json", inter)
shared = BDD(len(inter))
def rb(src, r, memo):
    if r < 2: return r
    if r in memo: return memo[r]
    v, lo, hi = src.nodes[r]; x = shared.mk(v, rb(src, lo, memo), rb(src, hi, memo)); memo[r] = x; return x
m1, m2 = {}, {}; s1 = [rb(b1, r, m1) for r in o1]; s2 = [rb(b2, r, m2) for r in o2]
diff_bit = next(i for i in range(len(s1)) if s1[i] != s2[i])
wit = shared.witness(shared.XOR(s1[diff_bit], s2[diff_bit]))
asg = {inter[v]: wit.get(v, 0) for v in range(len(inter))}
a = sum(asg[("a", i)] << i for i in range(W)); b = sum(asg[("b", i)] << i for i in range(W)); cin = asg[("cin", 0)]
def simulate(mod, a, b, cin):
    val = {"0": 0, "1": 1}
    for i in range(W): val[mod["ports"]["a"]["bits"][i]] = (a >> i) & 1; val[mod["ports"]["b"]["bits"][i]] = (b >> i) & 1
    val[mod["ports"]["cin"]["bits"][0]] = cin
    pend = list(mod["cells"].values())
    while pend:
        rest = []
        for c in pend:
            lc = LIB["cells"][c["type"]]; ins = {p: bits[0] for p, bits in c["connections"].items() if lc["pins"][p]["dir"] == "input"}
            if all(x in val for x in ins.values()):
                bb = BDD(0)
                for p, bits in c["connections"].items():
                    if lc["pins"][p]["dir"] == "output": val[bits[0]] = from_liberty_expr(bb, lc["pins"][p]["func"], {k: val[x] for k, x in ins.items()})
            else: rest.append(c)
        pend = rest
    return sum(val[x] << i for i, x in enumerate(mod["ports"]["s"]["bits"] + mod["ports"]["cout"]["bits"]))
mut_out = simulate(m, a, b, cin)
res["bdd"] = dict(rows=eq, mutant=dict(cell=m["cells"][victim]["type"], bit=diff_bit, a=a, b=b, cin=cin, correct=(a + b + cin) & 0x1FF, mutant=mut_out))
ok &= mut_out != (a + b + cin)
print("BDD", eq, res["bdd"]["mutant"])

# ---------------- 3. STA scaling
sc = []
for W in (4, 8, 16, 32, 64):
    r = {}
    for top in ("v0_rca", "v0_ks"):
        j = asic.synth_adder(top, W)
        a = analyse(j, LIB); r[top] = (a["period"], a["area"])
    sc.append(dict(W=W, rca=r["v0_rca"][0], ks=r["v0_ks"][0], rca_area=r["v0_rca"][1], ks_area=r["v0_ks"][1]))
res["sta"] = sc
print("STA", sc)

# ---------------- 4. placement and routing of the SECDED netlist
D = place.Design(ROOT / "build/pd/sec_secded.json", LIB, util=0.5)
xr, yr = D.random(); qx, qy = D.quadratic(); lx, ly = D.legalise(qx, qy); ax, ay = D.anneal(lx, ly, moves=120000)
pl = dict(cells=D.n, nets=len(D.nets), rows=D.rows, core_um=round(D.W, 1),
          hpwl_random=round(D.hpwl(xr, yr)), hpwl_quadratic=round(D.hpwl(qx, qy)), hpwl_legal=round(D.hpwl(lx, ly)), hpwl_anneal=round(D.hpwl(ax, ay)))
pl["pts_quadratic"] = [[round(float(a), 1), round(float(b), 1)] for a, b in zip(qx, qy)]
pl["pts_final"] = [[round(float(a), 1), round(float(b), 1)] for a, b in zip(ax, ay)]
pl["pads"] = [[round(p[0], 1), round(p[1], 1)] for p in D.pads.values()]
print("PLACE", {k: v for k, v in pl.items() if not k.startswith("pts") and k != "pads"})
G = 8.0; nx = ny = max(2, int(D.W / G) + 1)
nets = []
for cs, pad in D.nets:
    pins = [(int(ax[c] / G), int(ay[c] / G)) for c in cs]
    if pad: pins.append((min(nx - 1, int(pad[0] / G)), min(ny - 1, int(pad[1] / G))))
    if len(set(pins)) > 1: nets.append(pins)
rt = {}
for cap in (24, 10):
    paths, st, use = route.route(nets, nx, ny, cap, iters=12)
    rt[f"cap{cap}"] = st
    if cap == 10: rt["use"] = [[use.get(((i, j), (i + 1, j)), 0) + use.get(((i, j), (i, j + 1)), 0) for i in range(nx)] for j in range(ny)]
rt.update(grid=nx, gcell_um=G, nets2=sum(len(n) - 1 for n in nets))
res["place"] = pl; res["route"] = rt
print("ROUTE", rt["cap24"][-1], rt["cap10"])
ok &= pl["hpwl_anneal"] < pl["hpwl_legal"] < pl["hpwl_random"] and rt["cap24"][-1]["overflow"] == 0
(ROOT / "book/data/vol13.json").write_text(json.dumps(res, indent=1))
line = (f"eda              {1 if ok else 0} passed {0 if ok else 1} failed   (Quine-McCluskey 300 functions exact, 0 wrong; "
        f"BDD: ripple = Kogge-Stone at 8 and 16 bits, mutant caught; placement HPWL {pl['hpwl_random']} -> {pl['hpwl_anneal']} um; "
        f"routing {rt['cap24'][-1]['wirelength']} gcell edges, 0 overflow)")
(ROOT / "build/eda_tests.txt").write_text(line + "\n"); print(line, f"[{time.time() - t0:.0f} s]")
