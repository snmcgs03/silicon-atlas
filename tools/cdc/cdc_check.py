#!/usr/bin/env python3
"""cdc_check.py : structural clock-domain-crossing check on a Yosys netlist.

  python3 tools/cdc/cdc_check.py TOP "clk_port=DOMAIN,..." file.sv ...

Steps
  1 Yosys: proc, flatten, memory to flops, opt_dff (flops get explicit enables), JSON netlist.
  2 Each flop's domain: walk back from its clock pin through combinational cells (clock gates, muxes) to a
    top-level clock port named on the command line.
  3 For every flop, collect the flops in the combinational cone of its D and EN inputs. A source flop in
    another domain is a crossing.
  4 Classify each crossing:
      SYNC       D is the foreign flop's output with no logic, and this flop drives a second flop of its own
                 domain directly: a 2-flop synchroniser
      QUALIFIED  the foreign data is captured only when an enable (or mux select) derived from a synchroniser
                 output of the destination domain allows it: held data with a handshake
      LOGIC      a synchroniser whose input has combinational logic: glitches can be captured   (violation)
      UNSYNC     anything else: a bus or signal sampled with no synchroniser or qualifier   (violation)
This is the core of what SpyGlass CDC, Questa CDC or Conformal CDC do structurally; they add many more
schemes (FIFOs, pulse synchronisers, Gray codes), reconvergence analysis and formal checks."""
import json, subprocess, sys, tempfile, pathlib, collections
FF = {"$dff", "$adff", "$dffe", "$adffe", "$sdff", "$sdffe", "$sdffce", "$aldff", "$aldffe", "$dffsr", "$dffsre"}

def netlist(top, files):
    j = tempfile.mktemp(suffix=".json")
    script = f"read_verilog -sv {' '.join(files)}; hierarchy -top {top}; proc; flatten; memory; opt_clean; opt_dff; opt_clean; write_json {j}"
    r = subprocess.run(["yosys", "-q", "-p", script], capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr[-2000:])
    return json.loads(pathlib.Path(j).read_text())["modules"][top]

def check(top, clocks, files):
    m = netlist(top, files); cells = m["cells"]
    drv = {}                                                  # bit -> cell name
    for n, c in cells.items():
        for p, d in c["port_directions"].items():
            if d == "output":
                for b in c["connections"][p]: drv[b] = n
    port_bit = {}
    for pn, p in m["ports"].items():
        for b in p["bits"]: port_bit[b] = pn
    def clock_domain(bit, seen=None):
        seen = seen or set()
        if bit in port_bit: return clocks.get(port_bit[bit])
        n = drv.get(bit)
        if n is None or n in seen: return None
        seen.add(n); c = cells[n]
        for p, d in c["port_directions"].items():
            if d == "input":
                for b in c["connections"][p]:
                    if isinstance(b, int):
                        dom = clock_domain(b, seen)
                        if dom: return dom
        return None
    # one node per flop bit: (cell, bit index)
    ffc = {n: c for n, c in cells.items() if c["type"] in FF}
    ffs = {(n, k): c for n, c in ffc.items() for k in range(len(c["connections"]["Q"]))}
    dom = {f: clock_domain(c["connections"]["CLK"][0]) for f, c in ffs.items()}
    q_of = {c["connections"]["Q"][k]: (n, k) for (n, k), c in ffs.items()}
    def cone(bits):
        """flop bits reached through combinational logic, and whether any combinational cell was crossed"""
        src, seen, logic = set(), set(), False; st = [b for b in bits if isinstance(b, int)]
        while st:
            b = st.pop()
            if b in seen: continue
            seen.add(b)
            if b in q_of: src.add(q_of[b]); continue
            n = drv.get(b)
            if n is None or cells[n]["type"] in FF: continue
            logic = True
            for p, d in cells[n]["port_directions"].items():
                if d == "input": st += [x for x in cells[n]["connections"][p] if isinstance(x, int)]
        return src, logic
    d_cone = {(n, k): cone([c["connections"]["D"][k]]) for (n, k), c in ffs.items()}
    en_cone = {f: cone(c["connections"].get("EN", []))[0] for f, c in ffs.items()}
    readers = collections.defaultdict(set)
    for f in ffs:
        for s in d_cone[f][0]: readers[s].add(f)
    def direct_from(f):
        b = ffs[f]["connections"]["D"][f[1]]
        return q_of.get(b)
    # synchroniser first stages: all sources foreign, read directly by a flop of its own domain
    sync1 = set()
    for f in ffs:
        srcs, logic = d_cone[f]
        if srcs and all(dom[s] != dom[f] for s in srcs) and any(dom[r] == dom[f] and direct_from(r) == f for r in readers[f]):
            sync1.add(f)
    sync_out = {r for f in sync1 for r in readers[f] if dom[r] == dom[f] and direct_from(r) == f}
    derived = set(sync_out); changed = True
    while changed:
        changed = False
        for f in ffs:
            if f not in derived and any(s in derived and dom[s] == dom[f] for s in d_cone[f][0] | en_cone[f]):
                derived.add(f); changed = True
    out = collections.Counter(); rows = []
    names = {}
    for nn, info in m["netnames"].items():
        for k, b in enumerate(info["bits"]):
            if b in q_of and (b not in names or nn.count("$") < names[b].count("$")): names[b] = nn + (f"[{k}]" if len(info["bits"]) > 1 else "")
    agg = collections.Counter()
    for f in ffs:
        srcs, logic = d_cone[f]
        foreign = {s for s in srcs | en_cone[f] if dom[s] != dom[f]}
        if not foreign: continue
        if f in sync1: kind = "LOGIC" if logic else "SYNC"
        elif any(s in derived and dom[s] == dom[f] for s in en_cone[f] | srcs): kind = "QUALIFIED"
        else: kind = "UNSYNC"
        out[kind] += 1
        nm = names.get(ffs[f]["connections"]["Q"][f[1]], f[0]).split("[")[0]
        agg[(kind, sorted({dom[s] for s in foreign})[0], dom[f], nm)] += 1
    rows = [(k, n, w, a, b) for (k, a, b, n), w in agg.items()]
    return out, rows, len(ffc), len(ffs)

if __name__ == "__main__":
    top, clk = sys.argv[1], dict(x.split("=") for x in sys.argv[2].split(","))
    out, rows, ncell, nbits = check(top, clk, sys.argv[3:])
    for kind, n, w, a, b in sorted(rows): print(f"  {kind:9s} {a}->{b}  {w:3d} bit(s)  {n[:70]}")
    v = out["LOGIC"] + out["UNSYNC"]
    print(f"CDC {top}: {nbits} flop bits in {ncell} cells; crossings: SYNC {out['SYNC']}, QUALIFIED {out['QUALIFIED']}, LOGIC {out['LOGIC']}, UNSYNC {out['UNSYNC']}; "
          f"{'PASS' if v == 0 else 'FAIL'} ({v} violation bit(s))")
