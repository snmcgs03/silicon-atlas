#!/usr/bin/env python3
"""netlist.py : gate-level netlist utilities over a Yosys JSON netlist mapped to a Liberty library.
  cell_models(lib, types)   Verilog models of the used cells, generated from the Liberty functions
  write_verilog(m, name)    a structural Verilog netlist (for gate-level simulation)
  insert_scan(m, lib)       full-scan insertion: every flip-flop replaced by its scan twin, one chain
  Comb                      the combinational core with flip-flops cut (pseudo inputs / outputs), with a
                            bit-parallel evaluator used by the fault simulator (atpg.py)
"""
import re

def _vexpr(f):                                    # Liberty function -> Verilog expression
    return f.replace("!", "~").replace("+", "|").replace("*", "&")

def cell_models(lib, types):
    out = ["// SKY130 HD cell models generated from the Liberty functions by tools/pd/netlist.py", "`timescale 1ns/1ps"]
    for t in sorted(types):
        c = lib["cells"][t]; pins = c["pins"]
        ins = [p for p, v in pins.items() if v["dir"] == "input"]; outs = [p for p, v in pins.items() if v["dir"] == "output"]
        out.append(f"module {t} (" + ", ".join([f"input wire {p}" for p in ins] + [f"output wire {p}" for p in outs]) + ");")
        if "dlclkp" in t:                                # integrated clock gate: latch on the low phase + AND
            out.append("  reg en_l = 1'b0;")
            out.append("  always @(*) if (!CLK) en_l = GATE;")
            out.append("  assign GCLK = CLK & en_l;")
        elif c["ff"]:
            fi = c["ffinfo"]; clk = fi["clocked_on"]; edge = "negedge " + clk[1:] if clk.startswith("!") else "posedge " + clk
            sens = [edge]; body = []
            if "clear" in fi:
                cl = fi["clear"]; sens.append(("negedge " + cl[1:]) if cl.startswith("!") else ("posedge " + cl))
                body.append(f"if ({_vexpr(cl)}) IQ <= 1'b0; else ")
            if "preset" in fi:
                pr = fi["preset"]; sens.append(("negedge " + pr[1:]) if pr.startswith("!") else ("posedge " + pr))
                body.append(f"if ({_vexpr(pr)}) IQ <= 1'b1; else ")
            out.append("  reg IQ = 1'b0;")
            out.append(f"  always @({' or '.join(sens)}) {''.join(body)}IQ <= {_vexpr(fi['next_state'])};")
            for p in outs:
                f = pins[p]["func"] or "IQ"
                out.append(f"  assign {p} = {_vexpr(f).replace('IQ_N', '~IQ')};")
        else:
            for p in outs:
                f = pins[p]["func"]
                out.append(f"  assign {p} = {_vexpr(f) if f not in ('0', '1') else chr(49) + chr(39) + 'b' + f};")
        out.append("endmodule")
    return "\n".join(out) + "\n"

def _bitname(b, names):
    if isinstance(b, str): return "1'b" + ("1" if b == "1" else "0")
    return names.get(b, f"n{b}")

def write_verilog(m, name):
    names = {}
    for pn, p in m["ports"].items():
        for k, b in enumerate(p["bits"]):
            if not isinstance(b, str): names.setdefault(b, f"{pn}[{k}]" if len(p["bits"]) > 1 else pn)
    nets = set()
    for c in m["cells"].values():
        for bits in c["connections"].values():
            for b in bits:
                if not isinstance(b, str) and b not in names: nets.add(b)
    L = [f"module {name} ("]
    L.append(",\n".join(f"  {p['direction']} wire " + (f"[{len(p['bits'])-1}:0] " if len(p["bits"]) > 1 else "") + pn for pn, p in m["ports"].items()))
    L.append(");")
    L += [f"  wire n{b};" for b in sorted(nets)]
    # output bits driven by constants or by other ports
    for pn, p in m["ports"].items():
        if p["direction"] == "output":
            for k, b in enumerate(p["bits"]):
                if isinstance(b, str): L.append(f"  assign {pn}[{k}] = 1'b{1 if b == '1' else 0};" if len(p["bits"]) > 1 else f"  assign {pn} = 1'b{b};")
                elif names[b] != (f"{pn}[{k}]" if len(p["bits"]) > 1 else pn):
                    L.append(f"  assign {pn}[{k}] = {names[b]};" if len(p["bits"]) > 1 else f"  assign {pn} = {names[b]};")
    for k, (iname, c) in enumerate(m["cells"].items()):
        conns = ", ".join(f".{p}({_bitname(bits[0], names)})" for p, bits in c["connections"].items())
        L.append(f"  {c['type']} u{k} ({conns});")
    L.append("endmodule")
    return "\n".join(L) + "\n"

SCAN_TWIN = {"dfrtp": "sdfrtp", "dfxtp": "sdfxtp", "dfstp": "sdfstp", "dfbbp": "sdfbbp"}

def insert_scan(m, lib):
    """Replace each flip-flop by the scan flip-flop with the same reset behaviour (SCE selects SCD) and stitch
    one chain in netlist order: scan_in -> SCD of flop 0, Q of flop k -> SCD of flop k+1, Q of the last -> scan_out."""
    cells = lib["cells"]; nxt = 1 + max(b for c in m["cells"].values() for bits in c["connections"].values() for b in bits if not isinstance(b, str))
    nxt = max(nxt, 1 + max(b for p in m["ports"].values() for b in p["bits"] if not isinstance(b, str)))
    se, si, so = nxt, nxt + 1, nxt + 2
    m["ports"]["scan_en"] = {"direction": "input", "bits": [se]}
    m["ports"]["scan_in"] = {"direction": "input", "bits": [si]}
    prev = si; n = 0; area0 = sum(cells[c["type"]]["area"] for c in m["cells"].values())
    for iname, c in m["cells"].items():
        if not cells[c["type"]]["ff"]: continue
        base = c["type"].split("__")[1]; kind = re.match(r"[a-z]+", base).group(0)
        twin = f"sky130_fd_sc_hd__{SCAN_TWIN[kind]}_1"
        assert twin in cells, twin
        c["type"] = twin; c["connections"]["SCE"] = [se]; c["connections"]["SCD"] = [prev]
        prev = c["connections"]["Q"][0]; n += 1
    m["ports"]["scan_out"] = {"direction": "output", "bits": [prev]}
    area1 = sum(cells[c["type"]]["area"] for c in m["cells"].values())
    return n, area0, area1

# ---------------- combinational core and bit-parallel evaluation
class Comb:
    """Cuts every flip-flop: Q becomes a pseudo primary input, D a pseudo primary output (what full scan gives
    the tester). Nets are numbered; each gate is (out_net, compiled function of the value list v)."""
    def __init__(self, m, lib):
        cells = lib["cells"]; self.lib = lib
        idx = {}; self.net_names = []
        def nid(b):
            if isinstance(b, str): b = "const" + b
            if b not in idx: idx[b] = len(idx); self.net_names.append(b)
            return idx[b]
        nid("0"); nid("1")                                 # nets 0 and 1 are constants
        self.pis, self.pos = [], []
        for pn, p in m["ports"].items():
            for b in p["bits"]:
                if isinstance(b, str): continue
                (self.pis if p["direction"] == "input" else self.pos).append(nid(b))
        gates = []; drv = {}
        for iname, c in m["cells"].items():
            lc = cells[c["type"]]
            if lc["ff"]:
                self.pis.append(nid(c["connections"]["Q"][0]))
                for p, bits in c["connections"].items():          # D and any scan/enable inputs feed the flop
                    if lc["pins"][p]["dir"] == "input" and p != lc["clock"] and "RESET" not in p and "SET" not in p:
                        self.pos.append(nid(bits[0]))
                continue
            ins = {p: nid(bits[0]) for p, bits in c["connections"].items() if lc["pins"][p]["dir"] == "input"}
            for p, bits in c["connections"].items():
                if lc["pins"][p]["dir"] != "output": continue
                f = lc["pins"][p]["func"]; o = nid(bits[0])
                if f in ("0", "1"): gates.append((o, list(ins.values()), "M" if f == "1" else "0", iname)); continue
                expr = re.sub(r"[A-Za-z_][A-Za-z0-9_]*", lambda mo: f"v[{ins[mo.group(0)]}]", f.replace("!", "~"))
                gates.append((o, list(ins.values()), expr, iname)); drv[o] = len(gates) - 1
        # topological order
        known = set(self.pis) | {0, 1}; order = []; pending = gates[:]
        while pending:
            rest = []
            for g in pending:
                if all(i in known for i in g[1]): order.append(g); known.add(g[0])
                else: rest.append(g)
            assert len(rest) < len(pending), "combinational loop"
            pending = rest
        self.gates = order; self.n = len(idx)
        self.code = [(o, ins, compile(f"({e}) & M", "<g>", "eval") if e not in ("M", "0") else e, nm) for o, ins, e, nm in order]
        self.pis = [p for p in dict.fromkeys(self.pis)]; self.pos = [p for p in dict.fromkeys(self.pos)]

    def sim(self, pi_vals, M, fault=None):
        """pi_vals: list of ints (one bit per pattern) for self.pis; fault: (net, stuck value) or None.
        Returns the value list v."""
        v = [0] * self.n; v[1] = M
        for p, x in zip(self.pis, pi_vals): v[p] = x
        if fault and fault[0] in self.pis_set: v[fault[0]] = M if fault[1] else 0
        g = {"v": v, "M": M}
        for o, ins, c, nm in self.code:
            v[o] = M if c == "M" else 0 if c == "0" else eval(c, g)
            if fault and o == fault[0]: v[o] = M if fault[1] else 0
        return v
    @property
    def pis_set(self):
        if not hasattr(self, "_ps"): self._ps = set(self.pis)
        return self._ps
