#!/usr/bin/env python3
"""liberty.py : a small Liberty (.lib) reader, enough for static timing analysis and area/leakage reports.

A Liberty file is a tree of groups  name (args) { ... }  holding simple attributes  key : value ;  and
complex attributes  key (v1, v2, ...) ; . This reader parses the whole tree, then extracts per cell:
area, leakage, pin directions and capacitances, the flip-flop clock pin, and every timing arc with its
NLDM look-up tables (delay and output slew as functions of input slew and output load; setup and hold
as functions of clock slew and data slew).

    python3 tools/pd/liberty.py build/pdk/sky130_fd_sc_hd__tt_025C_1v80.lib   # writes a JSON cache beside it
"""
import json, re, sys, pathlib

TOK = re.compile(r'"(?:[^"\\]|\\.)*"|[A-Za-z0-9_.+\-\[\]!\']+|[{}();:,]')

def parse(text):
    text = text.replace("\\\n", " ")
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    toks = TOK.findall(text); n = len(toks); i = 0
    def group():
        # at "{": returns list of (name, args, body-or-None, value)
        nonlocal i
        items = []
        i += 1
        while i < n and toks[i] != "}":
            name = toks[i]; i += 1
            if toks[i] == ":":                       # simple attribute
                i += 1; val = []
                while toks[i] != ";": val.append(toks[i]); i += 1
                i += 1; items.append((name, None, None, " ".join(val).strip('"')))
            elif toks[i] == "(":                     # group or complex attribute
                i += 1; args = []
                while toks[i] != ")":
                    if toks[i] != ",": args.append(toks[i].strip('"'))
                    i += 1
                i += 1
                if i < n and toks[i] == "{":
                    body = group(); items.append((name, args, body, None))
                else:
                    if i < n and toks[i] == ";": i += 1
                    items.append((name, args, None, None))
            else:
                i += 1
        i += 1
        return items
    while toks[i] != "{": i += 1
    return group()

def _f(s): return [float(x) for x in s.replace(",", " ").split()]
def _table(body, templates):
    t = {"tmpl": None, "i1": None, "i2": None, "v": None}
    for name, args, sub, val in body:
        if name == "index_1": t["i1"] = _f(args[0])
        elif name == "index_2": t["i2"] = _f(args[0])
        elif name == "values": t["v"] = [_f(a) for a in args]
    return t

def extract(tree):
    lib = {"templates": {}, "cells": {}, "units": {}}
    for name, args, body, val in tree:
        if val is not None and name in ("time_unit", "capacitive_load_unit", "leakage_power_unit", "nom_voltage"):
            lib["units"][name] = val
        if name == "capacitive_load_unit" and args: lib["units"]["cap"] = args
        if name in ("lu_table_template", "power_lut_template") and body:
            var = {k: v for k, a, b, v in body if k.startswith("variable_")}
            idx = {k: _f(a[0]) for k, a, b, v in body if k.startswith("index_")}
            lib["templates"][args[0]] = dict(var=var, idx=idx)
    for name, args, body, val in tree:
        if name != "cell" or not body: continue
        cell = {"area": 0.0, "leak": 0.0, "pins": {}, "ff": False, "clock": None}
        for k, a, b, v in body:
            if k == "area": cell["area"] = float(v)
            elif k == "cell_leakage_power": cell["leak"] = float(v)
            elif k in ("ff", "latch"):
                cell["ff"] = True; cell["kind"] = k
                cell["ffinfo"] = {fk: fv for fk, fa, fb, fv in b if fv is not None}
            elif k == "pin" and b:
                pin = {"dir": None, "cap": 0.0, "arcs": [], "clock": False, "func": None, "ipwr": []}
                for pk, pa, pb, pv in b:
                    if pk == "direction": pin["dir"] = pv
                    elif pk == "capacitance": pin["cap"] = float(pv)
                    elif pk == "clock": pin["clock"] = pv == "true"
                    elif pk == "function": pin["func"] = pv
                    elif pk == "clock_gate_clock_pin": pin["clock"] = True
                    elif pk == "internal_power" and pb is not None:
                        for tk, ta, tb, tv in pb:
                            if tb is not None and tk in ("rise_power", "fall_power"):
                                tab = _table(tb, lib["templates"]); tmpl = lib["templates"].get(ta[0], {})
                                tab["var"] = tmpl.get("var", {})
                                if tab["i1"] is None: tab["i1"] = tmpl.get("idx", {}).get("index_1")
                                if tab["i2"] is None: tab["i2"] = tmpl.get("idx", {}).get("index_2")
                                if tab["v"]: pin["ipwr"].append(tab)
                    elif pk == "timing" and pb is not None:
                        arc = {"from": None, "sense": None, "type": "combinational"}
                        for tk, ta, tb, tv in pb:
                            if tk == "related_pin": arc["from"] = tv
                            elif tk == "timing_sense": arc["sense"] = tv
                            elif tk == "timing_type": arc["type"] = tv
                            elif tb is not None and tk in ("cell_rise", "cell_fall", "rise_transition", "fall_transition",
                                                           "rise_constraint", "fall_constraint"):
                                tab = _table(tb, lib["templates"]); tmpl = lib["templates"].get(ta[0], {})
                                tab["var"] = tmpl.get("var", {})
                                if tab["i1"] is None: tab["i1"] = tmpl.get("idx", {}).get("index_1")
                                if tab["i2"] is None: tab["i2"] = tmpl.get("idx", {}).get("index_2")
                                arc[tk] = tab
                        pin["arcs"].append(arc)
                if pin["clock"]: cell["clock"] = a[0]
                cell["pins"][a[0]] = pin
        lib["cells"][args[0]] = cell
    return lib

def load(path):
    path = pathlib.Path(path); cache = path.with_suffix(".json")
    if cache.exists() and cache.stat().st_mtime > path.stat().st_mtime:
        return json.loads(cache.read_text())
    lib = extract(parse(path.read_text()))
    cache.write_text(json.dumps(lib))
    return lib

# ---------------- NLDM look-up: bilinear interpolation, linear extrapolation outside the table
def _seg(axis, x):
    if len(axis) == 1: return 0, 0, 0.0
    k = 0
    while k < len(axis) - 2 and x > axis[k + 1]: k += 1
    return k, k + 1, (x - axis[k]) / (axis[k + 1] - axis[k])
def lookup(tab, slew, load):
    if tab["i1"] is None: return tab["v"][0][0]          # "scalar" table: one value
    """tab: a table dict; returns the value at (input or related slew, load or constrained slew),
    mapping the arguments onto index_1 / index_2 by the template's variable names."""
    v = tab["v"]; var1 = tab.get("var", {}).get("variable_1", "input_net_transition")
    x1, x2 = (slew, load) if ("transition" in var1 and "constrained" not in var1) or var1 == "related_pin_transition" else (load, slew)
    i1, i2 = tab["i1"], tab["i2"]
    if i2 is None or len(v[0]) == 1:
        a, b, t = _seg(i1, x1); col = [r[0] for r in v] if len(v) > 1 else v[0]
        return col[a] + (col[b] - col[a]) * t
    a, b, t = _seg(i1, x1); c, d, u = _seg(i2, x2)
    r0 = v[a][c] + (v[a][d] - v[a][c]) * u; r1 = v[b][c] + (v[b][d] - v[b][c]) * u
    return r0 + (r1 - r0) * t

if __name__ == "__main__":
    lib = load(sys.argv[1])
    c = lib["cells"]["sky130_fd_sc_hd__nand2_1"]
    print(len(lib["cells"]), "cells; nand2_1 area", c["area"], "A cap", c["pins"]["A"]["cap"],
          "delay A->Y fall @ 0.05 ns, 0.005 pF:", round(lookup([a for a in c["pins"]["Y"]["arcs"] if a["from"] == "A"][0]["cell_fall"], 0.05, 0.005), 4), "ns")
