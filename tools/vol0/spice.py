#!/usr/bin/env python3
"""spice.py : the measured device and gate numbers of Volume 0, from ngspice.

Model: SPICE level 1 (Shichman-Hodges, long channel) with parameters chosen to resemble a 180 nm
process: VDD 1.8 V, |Vt| 0.45 V, pMOS mobility about 2.5x lower than nMOS. Level 1 has no velocity
saturation or short-channel effects, so absolute delays are illustrative; the ratios and trends
(NAND vs NOR, fan-out, supply voltage) are the point. Volume 7 repeats the measurements with the
SKY130 PDK models.

Writes book/data/vol0_spice.json (curves and numbers the Volume 0 figures and tables read).
Run: python3 tools/vol0/spice.py      (needs ngspice on PATH)
"""
import json, pathlib, subprocess, tempfile, re

ROOT = pathlib.Path(__file__).resolve().parents[2]
VDD = 1.8
MODELS = """
.model nch nmos level=1 vto=0.45  kp=170u lambda=0.08 gamma=0.4 phi=0.8 tox=4n cgso=0.3n cgdo=0.3n cj=1m cjsw=0.2n
.model pch pmos level=1 vto=-0.45 kp=68u  lambda=0.10 gamma=0.4 phi=0.8 tox=4n cgso=0.3n cgdo=0.3n cj=1m cjsw=0.2n
"""
L = "0.18u"
WN, WP = "0.5u", "1.25u"           # inverter: pMOS 2.5x wider so rise and fall are about equal
AD = lambda w: f"ad={float(w[:-1]) * 0.5:.3f}p as={float(w[:-1]) * 0.5:.3f}p pd={2 * float(w[:-1]) + 1:.2f}u ps={2 * float(w[:-1]) + 1:.2f}u"

def inv(name, a, y, vdd="vdd"):
    return (f"M{name}p {y} {a} {vdd} {vdd} pch w={WP} l={L} {AD(WP)}\n"
            f"M{name}n {y} {a} 0 0 nch w={WN} l={L} {AD(WN)}\n")

def nand2(name, a, b, y):         # same transistor sizes as the inverter (unsized), to show the cost
    return (f"M{name}pa {y} {a} vdd vdd pch w={WP} l={L} {AD(WP)}\nM{name}pb {y} {b} vdd vdd pch w={WP} l={L} {AD(WP)}\n"
            f"M{name}na {y} {a} {name}x 0 nch w={WN} l={L} {AD(WN)}\nM{name}nb {name}x {b} 0 0 nch w={WN} l={L} {AD(WN)}\n")

def nor2(name, a, b, y):
    return (f"M{name}pa {name}x {a} vdd vdd pch w={WP} l={L} {AD(WP)}\nM{name}pb {y} {b} {name}x vdd pch w={WP} l={L} {AD(WP)}\n"
            f"M{name}na {y} {a} 0 0 nch w={WN} l={L} {AD(WN)}\nM{name}nb {y} {b} 0 0 nch w={WN} l={L} {AD(WN)}\n")

def fo4(src):                     # four inverter loads, each driving its own inverter (realistic input slope)
    return "".join(inv(f"L{i}", src, f"l{i}") + inv(f"LL{i}", f"l{i}", f"ll{i}") for i in range(4))

def run(deck, outs):
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "deck.cir"
        p.write_text(deck.replace("@D@", d))
        r = subprocess.run(["ngspice", "-b", str(p)], capture_output=True, text=True, timeout=300)
        res = {}
        for o in outs:
            f = pathlib.Path(d) / o
            if not f.exists():
                raise SystemExit("ngspice produced no " + o + "\n" + r.stdout[-2000:] + r.stderr[-2000:])
            res[o] = [[float(x) for x in ln.split()] for ln in f.read_text().split("\n") if ln.strip()]
        meas = dict(re.findall(r"^(\w+)\s*=\s*([-+0-9.eE]+)", r.stdout, flags=re.M))
        return res, {k.lower(): float(v) for k, v in meas.items()}

out = dict(model="SPICE level 1, 180 nm-like parameters (see tools/vol0/spice.py)", vdd=VDD)

# ---------------------------------------------------------------- 1. nMOS output characteristics
deck = f"""* nMOS Id-Vds
{MODELS}
Vd d 0 0
Vg g 0 0
M1 d g 0 0 nch w=1u l={L}
.control
"""
for vg in (0.6, 0.9, 1.2, 1.5, 1.8):
    deck += f"alter Vg dc={vg}\ndc Vd 0 1.8 0.05\nwrdata @D@/id_{int(vg*10)} -i(Vd)\n"
deck += ".endc\n.end\n"
res, _ = run(deck, [f"id_{v}" for v in (6, 9, 12, 15, 18)])
out["idvd"] = {str(v / 10): [[round(r[0], 3), round(r[1] * 1e6, 2)] for r in res[f"id_{v}"]] for v in (6, 9, 12, 15, 18)}

# ---------------------------------------------------------------- 2. inverter transfer curve and noise margins
deck = f"""* inverter VTC
{MODELS}
Vdd vdd 0 {VDD}
Vin a 0 0
{inv("1", "a", "y")}
.control
dc Vin 0 1.8 0.005
wrdata @D@/vtc v(y)
.endc
.end
"""
res, _ = run(deck, ["vtc"])
vtc = [(r[0], r[1]) for r in res["vtc"]]
slope = [((vtc[i + 1][1] - vtc[i][1]) / (vtc[i + 1][0] - vtc[i][0]), (vtc[i][0] + vtc[i + 1][0]) / 2,
          (vtc[i][1] + vtc[i + 1][1]) / 2) for i in range(len(vtc) - 1)]
steep = [s for s in slope if s[0] <= -1]
vil, voh = steep[0][1], steep[0][2]
vih, vol = steep[-1][1], steep[-1][2]
vm = min(vtc, key=lambda p: abs(p[0] - p[1]))[0]
out["vtc"] = [[round(x, 3), round(y, 3)] for x, y in vtc[::4]]
out["inv"] = dict(vm=round(vm, 3), vil=round(vil, 3), vih=round(vih, 3), voh=round(voh, 3), vol=round(vol, 3),
                  nml=round(vil - vol, 3), nmh=round(voh - vih, 3), gain=round(min(s[0] for s in slope), 1))

# ---------------------------------------------------------------- 3. inverter delay, FO1 and FO4, energy
def delay_deck(gate_lines, load_lines, vdd=VDD, extra_in=""):
    return f"""* delay
{MODELS}
Vdd vdd 0 {vdd}
Vddg vddg 0 {vdd}
Vin in 0 pulse(0 {vdd} 0.2n 40p 40p 1.96n 4n)
{inv("D1", "in", "a")}{inv("D2", "a", "a2")}
{extra_in}{gate_lines.replace(" vdd vdd ", " vddg vddg ")}{load_lines}
.tran 1p 8.2n
.measure tran tphl trig v(a2) val={vdd/2} rise=2 targ v(y) val={vdd/2} fall=2
.measure tran tplh trig v(a2) val={vdd/2} fall=2 targ v(y) val={vdd/2} rise=2
.measure tran q integ i(Vddg) from=4.2n to=8.2n
.control
run
wrdata @D@/wave v(a2) v(y)
.endc
.end
"""
def delays(gate, load, vdd=VDD, keepwave=False):
    res, m = run(delay_deck(gate, load, vdd), ["wave"])
    e = -m["q"] * vdd                                   # energy drawn from the gate-under-test supply per cycle (one rise + one fall)
    d = dict(tphl=round(m["tphl"] * 1e12, 1), tplh=round(m["tplh"] * 1e12, 1),
             tp=round((m["tphl"] + m["tplh"]) / 2 * 1e12, 1), energy_fj=round(e * 1e15, 1))
    if keepwave:
        w = res["wave"]
        d["wave"] = [[round(r[0] * 1e9, 4), round(r[1], 3), round(r[3], 3)] for r in w if 4.0e-9 <= r[0] <= 8.2e-9][::3]
    return d

out["inv_fo1"] = delays(inv("G", "a2", "y"), inv("L0", "y", "l0") + inv("LL0", "l0", "ll0"))
out["inv_fo4"] = delays(inv("G", "a2", "y"), fo4("y"), keepwave=True)
out["nand2_fo4"] = delays(nand2("G", "a2", "vdd", "y"), fo4("y"))     # worst input: the one nearest the output
out["nor2_fo4"] = delays(nor2("G", "0", "a2", "y"), fo4("y"))          # input at the pMOS nearest the output
# supply voltage scaling
out["vdd_scan"] = []
for v in (1.0, 1.2, 1.4, 1.6, 1.8):
    d = delays(inv("G", "a2", "y"), fo4("y"), vdd=v)
    out["vdd_scan"].append(dict(vdd=v, tp=d["tp"], energy_fj=d["energy_fj"]))

# ---------------------------------------------------------------- 4. five-stage ring oscillator
deck = f"""* ring oscillator
{MODELS}
Vdd vdd 0 {VDD}
{inv("R1", "n1", "n2")}{inv("R2", "n2", "n3")}{inv("R3", "n3", "n4")}{inv("R4", "n4", "n5")}{inv("R5", "n5", "n1")}
.ic v(n1)=0 v(n2)=1.8 v(n3)=0 v(n4)=1.8 v(n5)=0
.tran 1p 6n uic
.measure tran per trig v(n1) val=0.9 rise=3 targ v(n1) val=0.9 rise=4
.control
run
wrdata @D@/ro v(n1)
.endc
.end
"""
_, m = run(deck, ["ro"])
out["ring5"] = dict(period_ps=round(m["per"] * 1e12, 1), freq_ghz=round(1 / m["per"] / 1e9, 3),
                    stage_ps=round(m["per"] / 10 * 1e12, 1))

dst = ROOT / "book" / "data" / "vol0_spice.json"
dst.write_text(json.dumps(out, separators=(",", ":")))
summary = {k: v for k, v in out.items() if k not in ("idvd", "vtc")}
for k in ("inv_fo4",):
    summary[k] = {a: b for a, b in out[k].items() if a != "wave"}
print(json.dumps(summary, indent=1))
ok = (out["inv"]["nml"] > 0.4 and out["inv"]["nmh"] > 0.4 and out["nor2_fo4"]["tplh"] > out["nand2_fo4"]["tplh"]
      and out["inv_fo4"]["tp"] > out["inv_fo1"]["tp"] and out["vdd_scan"][0]["tp"] > out["vdd_scan"][-1]["tp"])
(ROOT / "build").mkdir(exist_ok=True)
(ROOT / "build" / "vol0_spice.txt").write_text(
    f"vol0-spice       {1 if ok else 0} passed {0 if ok else 1} failed   (ngspice level 1: inverter VTC and noise margins, "
    f"FO1/FO4 delay, NAND2 vs NOR2, VDD scan, 5-stage ring oscillator {out['ring5']['freq_ghz']} GHz)\n")
print((ROOT / "build" / "vol0_spice.txt").read_text())
