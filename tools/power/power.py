#!/usr/bin/env python3
"""power.py : power estimate from switching activity, the method of PrimePower / Voltus / Joules in miniature.
  1 synthesise ps_timer to SKY130 HD twice: without and with clock gating (CG parameter; ICG = dlclkp_1)
  2 gate-level simulation (Icarus) of an ACTIVE and an IDLE phase, full VCD
  3 per net: toggles in each window; capacitance = fanout pin caps + 1.5 fF wire per fanout
  4 switching energy  sum over nets  0.5 C V^2 per toggle
    internal energy   sum over cell pins  Liberty internal_power (rise/fall tables) per toggle of that pin
    leakage           sum of cell_leakage_power
  P = (switching + internal) / window + leakage. Corner tt_025C_1v80, 100 MHz.
Writes book/data/power.json and build/power_tests.txt."""
import json, pathlib, re, subprocess, sys, collections
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools/pd"))
import asic
from liberty import load, lookup
from netlist import cell_models, write_verilog
V, WIRE = 1.8, 0.0015
LIB = load(asic.LIB); OUT = ROOT / "build/power"; OUT.mkdir(parents=True, exist_ok=True)

def vcd_toggles(path, windows):
    """returns {signal name: [toggles per window]} for 1-bit signals and bits of vectors"""
    ids = {}; scope = []; cnt = collections.defaultdict(lambda: [0] * len(windows)); last = {}; t = 0
    with open(path) as f:
        for line in f:
            if line.startswith("$scope"): scope.append(line.split()[2]); continue
            if line.startswith("$upscope"): scope.pop(); continue
            if line.startswith("$var"):
                p = line.split(); w = int(p[2]); code = p[3]; name = p[4]
                if len(scope) == 2: ids.setdefault(code, []).append((name, w, p[5] if len(p) > 6 else ""))
                continue
            if line[0] == "#": t = int(line[1:]); continue
            if line[0] in "01xz" and len(line) > 1:
                code = line[1:].strip(); val = line[0]; bits = [val]
            elif line[0] == "b":
                v, code = line[1:].split(); bits = list(v)
            else: continue
            if code not in ids: continue
            for name, w, rng in ids[code]:
                bv = bits if len(bits) == w else ["0"] * (w - len(bits)) + bits
                for k in range(w):
                    key = (name, w - 1 - k) if w > 1 else (name, None)
                    old = last.get(key); new = bv[k]; last[key] = new
                    if old is not None and old != new:
                        for wi, (a, b) in enumerate(windows):
                            if a <= t < b: cnt[key][wi] += 1
    return cnt

def estimate(cg):
    tag = f"timer_cg{cg}"
    w = OUT / f"wrap_{tag}.sv"
    w.write_text(f"module wrap_{tag} (input logic clk, rst_n, psel, penable, pwrite, input logic [7:0] paddr, input logic [31:0] pwdata,\n"
                 f"  input logic [3:0] pstrb, output logic [31:0] prdata, output logic pready, pslverr, irq, output logic [3:0] pwm);\n"
                 f"  ps_timer #(.CG({cg})) u (.*);\nendmodule\n")
    j = asic.synth(f"wrap_{tag}", f"rtl/soc/soc_clkrst.sv rtl/periph/gen/timer_regs.sv rtl/periph/ps_periph.sv {w.relative_to(ROOT)}",
                   tag=tag, defines=("SKY130",))
    m = next(v for v in json.loads(j.read_text())["modules"].values() if v.get("attributes", {}).get("top"))
    asic.repair_fanout(m, LIB)
    (OUT / f"{tag}.v").write_text(write_verilog(m, "DUT"))
    (OUT / f"{tag}_models.v").write_text(cell_models(LIB, {c["type"] for c in m["cells"].values()}))
    vcd = OUT / f"{tag}.vcd"
    exe = OUT / f"{tag}.vvp"
    r = subprocess.run(["iverilog", "-g2012", f"-DVCD=\"{vcd}\"", "-o", str(exe), str(ROOT / "tb/tb_power.v"), str(OUT / f"{tag}_models.v"), str(OUT / f"{tag}.v")], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-1000:])
    out = subprocess.run(["vvp", "-n", str(exe)], capture_output=True, text=True).stdout
    tm = {k: int(v) for k, v in re.findall(r"(ACTIVE|ACTIVE_END|IDLE|IDLE_END) (\d+)", out)}
    scale = 1                                             # %t prints in the precision unit (ps), as the VCD does
    wins = [(tm["ACTIVE"] * scale, tm["ACTIVE_END"] * scale), (tm["IDLE"] * scale, tm["IDLE_END"] * scale)]
    tog = vcd_toggles(vcd, wins)
    # net names as written by write_verilog
    names = {}
    for pn, p in m["ports"].items():
        for k, b in enumerate(p["bits"]):
            if not isinstance(b, str): names.setdefault(b, (pn, k if len(p["bits"]) > 1 else None))
    def nkey(b): return names.get(b, (f"n{b}", None))
    loads = collections.defaultdict(list); drv = {}
    for iname, c in m["cells"].items():
        lc = LIB["cells"][c["type"]]
        for pin, bits in c["connections"].items():
            b = bits[0]
            if isinstance(b, str): continue
            (drv.__setitem__(b, (iname, pin)) if lc["pins"][pin]["dir"] == "output" else loads[b].append((iname, pin)))
    def cap(b): return sum(LIB["cells"][m["cells"][i]["type"]]["pins"][p]["cap"] + WIRE for i, p in loads[b])
    def epin(cell, pin, load):
        tabs = LIB["cells"][cell]["pins"][pin]["ipwr"]
        if not tabs: return 0.0
        return sum(max(0.0, lookup(t, 0.05, load)) for t in tabs) / len(tabs) * 2 / 2   # average of rise and fall entries
    res = []
    for wi in range(2):
        T = (wins[wi][1] - wins[wi][0]) * 1e-12
        e_sw = e_int = 0.0; e_clk = 0.0
        for b in set(list(loads) + list(drv)):
            n = tog.get(nkey(b), [0, 0])[wi]
            if not n: continue
            c = cap(b) * 1e-12
            e_sw += 0.5 * c * V * V * n
            for i, p in loads[b]: e_int += epin(m["cells"][i]["type"], p, 0) * 1e-12 * n
            if b in drv: i, p = drv[b]; e_int += epin(m["cells"][i]["type"], p, cap(b)) * 1e-12 * n
            if any(LIB["cells"][m["cells"][i]["type"]]["pins"][p]["clock"] for i, p in loads[b]): e_clk += (0.5 * c * V * V + sum(epin(m["cells"][i]["type"], p, 0) * 1e-12 for i, p in loads[b])) * n
        leak = sum(LIB["cells"][c["type"]]["leak"] for c in m["cells"].values()) * 1e-9
        res.append(dict(phase=["active", "idle"][wi], switching_uw=round(e_sw / T * 1e6, 2), internal_uw=round(e_int / T * 1e6, 2),
                        clock_uw=round(e_clk / T * 1e6, 2), leakage_uw=round(leak * 1e6, 3), total_uw=round((e_sw + e_int) / T * 1e6 + leak * 1e6, 2)))
    area = sum(LIB["cells"][c["type"]]["area"] for c in m["cells"].values())
    return dict(cg=cg, cells=len(m["cells"]), area=round(area, 1), icg=sum("dlclkp" in c["type"] for c in m["cells"].values()),
                flops=sum(LIB["cells"][c["type"]]["ff"] and "dlclkp" not in c["type"] for c in m["cells"].values()), phases=res,
                sim_ok="IDLE_END" in out)

r0, r1 = estimate(0), estimate(1)
d = dict(nocg=r0, cg=r1, freq_mhz=100, corner="tt_025C_1v80")
for k in (0, 1):
    d[f"saving_{['active', 'idle'][k]}_pct"] = round(100 * (1 - r1["phases"][k]["total_uw"] / r0["phases"][k]["total_uw"]), 1)
(ROOT / "book/data/power.json").write_text(json.dumps(d, indent=1))
for r in (r0, r1): print(f"CG={r['cg']} cells {r['cells']} area {r['area']} ICGs {r['icg']} flops {r['flops']}", r["phases"])
ok = r0["sim_ok"] and r1["sim_ok"] and d["saving_idle_pct"] > 0
line = (f"power            {1 if ok else 0} passed {0 if ok else 1} failed   (ps_timer on SKY130 from gate-level activity: idle {r0['phases'][1]['total_uw']} -> "
        f"{r1['phases'][1]['total_uw']} uW with clock gating ({d['saving_idle_pct']} % less), active {r0['phases'][0]['total_uw']} -> {r1['phases'][0]['total_uw']} uW)")
(ROOT / "build/power_tests.txt").write_text(line + "\n"); print(line)
