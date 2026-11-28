#!/usr/bin/env python3
"""analog.py : the measured results of Volume 9 (analog, mixed-signal and clocks).

ngspice (same level-1, 180 nm-like models as Volume 0):
  1. current mirror: output current against output voltage (output resistance)
  2. five-transistor OTA: DC gain, unity-gain bandwidth, phase margin
  3. bandgap reference: output voltage from -40 to 125 C
  4. LDO: load-step response
Python (numpy, fixed seeds):
  5. 10-bit SAR ADC with capacitor mismatch: DNL / INL from a code-density test
  6. sigma-delta modulators (1st and 2nd order): SNR against oversampling ratio
  7. charge-pump PLL (behavioural, discrete time): lock transient
Writes book/data/vol9.json and build/analog_tests.txt.
"""
import json, math, pathlib, re, subprocess, tempfile
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODELS = """
.model nch nmos level=1 vto=0.45  kp=170u lambda=0.08 gamma=0.4 phi=0.8 tox=4n cgso=0.3n cgdo=0.3n cj=1m cjsw=0.2n
.model pch pmos level=1 vto=-0.45 kp=68u  lambda=0.10 gamma=0.4 phi=0.8 tox=4n cgso=0.3n cgdo=0.3n cj=1m cjsw=0.2n
"""

def run(deck, outs):
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "deck.cir"; p.write_text(deck.replace("@D@", d))
        r = subprocess.run(["ngspice", "-b", str(p)], capture_output=True, text=True, timeout=300)
        res = {}
        for o in outs:
            f = pathlib.Path(d) / o
            if not f.exists(): raise SystemExit("ngspice produced no " + o + "\n" + r.stdout[-1500:] + r.stderr[-1500:])
            res[o] = [[float(x) for x in ln.split()] for ln in f.read_text().split("\n") if ln.strip()]
        meas = {k.lower(): float(v) for k, v in re.findall(r"^(\w+)\s*=\s*([-+0-9.eE]+)", r.stdout, flags=re.M)}
        return res, meas

out = {}
# ---------------------------------------------------------------- 1. current mirror
deck = f"""* mirror
{MODELS}
Vdd vdd 0 1.8
Iref vdd g 20u
M1 g g 0 0 nch w=2u l=0.5u
M2 d g 0 0 nch w=2u l=0.5u
Vd d 0 0.9
.control
dc Vd 0 1.8 0.02
wrdata @D@/mir -i(Vd)
.endc
.end
"""
res, _ = run(deck, ["mir"])
m = res["mir"]
i09 = [r[1] for r in m if abs(r[0] - 0.9) < 0.011][0]; i15 = [r[1] for r in m if abs(r[0] - 1.5) < 0.011][0]
out["mirror"] = dict(iref_ua=20, iout_ua_at_0v9=round(i09 * 1e6, 2), rout_kohm=round(0.6 / (i15 - i09) / 1e3, 1),
                     curve=[[round(r[0], 2), round(r[1] * 1e6, 3)] for r in m])

# ---------------------------------------------------------------- 2. five-transistor OTA, open loop, 1 pF load
deck = f"""* 5T OTA
{MODELS}
Vdd vdd 0 1.8
Vb b 0 0.75
Vip ip 0 dc 0.9 ac 0.5
Vin in 0 dc 0.9 ac -0.5
M5 t b 0 0 nch w=4u l=0.5u
M1 x ip t 0 nch w=4u l=0.5u
M2 o in t 0 nch w=4u l=0.5u
M3 x x vdd vdd pch w=8u l=0.5u
M4 o x vdd vdd pch w=8u l=0.5u
CL o 0 1p
.control
op
print v(o) i(Vdd)
ac dec 40 1 10g
wrdata @D@/ota vdb(o) vp(o)
.endc
.end
"""
res, _ = run(deck, ["ota"])
a = res["ota"]                               # columns: f, dB, f, phase(rad)
gain0 = a[0][1]
ugb = next(r for r in a if r[1] <= 0)
pm = 180 + math.degrees(ugb[3]) if ugb[3] < 0 else 180 - abs(math.degrees(ugb[3]))
f3 = next(r for r in a if r[1] <= gain0 - 3)[0]
out["ota"] = dict(gain_db=round(gain0, 1), f3db_khz=round(f3 / 1e3, 1), ugb_mhz=round(ugb[0] / 1e6, 1),
                  phase_margin_deg=round(pm, 1), bode=[[round(math.log10(r[0]), 3), round(r[1], 2)] for r in a[::2]])

# ---------------------------------------------------------------- 3. bandgap (ideal op-amp, diodes, 8:1 area)
# The op-amp forces V(a) = V(b), so I = VT ln 8 / R1 (PTAT); the output adds a diode voltage (CTAT) to I * R2.
# R2 is swept and the flattest curve reported: that is the "trim" every bandgap has.
def bandgap(r2k):
    deck = f"""* bandgap
.model dio d is=1e-16 n=1 xti=3 eg=1.11
Vdd vdd 0 1.8
E1 g 0 b a 1e5
Mp1 a g vdd vdd pch w=20u l=1u
Mp2 b g vdd vdd pch w=20u l=1u
Mp3 r g vdd vdd pch w=20u l=1u
D1 a 0 dio
R1 b c 5k
D2 c 0 dio area=8
R2 r d {r2k}k
D3 d 0 dio
{MODELS}
.control
dc temp -40 125 5
wrdata @D@/bg v(r)
.endc
.end
"""
    res, _ = run(deck, ["bg"]); return res["bg"]
best = None
for r2k in range(40, 66, 1):
    bg = bandgap(r2k); v = [r[1] for r in bg]
    if best is None or max(v) - min(v) < best[1]: best = (r2k, max(v) - min(v), bg)
r2k, span, bg = best
v = [r[1] for r in bg]
out["bandgap"] = dict(r2_kohm=r2k, vref_v=round(float(np.mean(v)), 4), span_mv=round(span * 1e3, 2),
                      ppm_per_c=round(span / np.mean(v) / 165 * 1e6, 1), curve=[[r[0], round(r[1], 5)] for r in bg])

# ---------------------------------------------------------------- 4. LDO: 1.8 V in, 1.2 V out, 0 -> 10 mA step
deck = f"""* LDO
{MODELS}
Vin vin 0 1.8
Vref ref 0 0.6
E1 g 0 fb ref 200
Rg g gg 10k
Cg gg 0 0.2p
Mp out gg vin vin pch w=400u l=0.18u
R1 out fb 60k
R2 fb 0 60k
Cout out 0 1n
Iload out 0 pwl(0 0.1m 1u 0.1m 1.01u 10m 3u 10m 3.01u 0.1m 5u 0.1m)
.tran 1n 5u
.measure tran vmin min v(out) from=1u to=3u
.measure tran vss find v(out) at=2.9u
.measure tran vss0 find v(out) at=0.95u
.control
run
wrdata @D@/ldo v(out)
.endc
.end
"""
res, mm = run(deck, ["ldo"])
out["ldo"] = dict(vout_v=round(mm["vss0"], 4), droop_mv=round((mm["vss0"] - mm["vmin"]) * 1e3, 1),
                  load_reg_mv=round((mm["vss0"] - mm["vss"]) * 1e3, 2),
                  wave=[[round(r[0] * 1e6, 3), round(r[1], 4)] for r in res["ldo"][::4]])

# ---------------------------------------------------------------- 5. SAR ADC with capacitor mismatch
rng = np.random.default_rng(9)
NB = 10
unit = 1 + 0.005 * rng.standard_normal(2 ** NB)          # unit capacitors, 0.5 % sigma
caps = np.array([unit[2 ** k: 2 ** (k + 1)].sum() for k in range(NB)])   # binary-weighted banks
ctot = caps.sum() + unit[0]
vin = (np.arange(2 ** NB * 1024) + 0.5) / (2 ** NB * 1024)
codes = np.zeros(len(vin), dtype=np.int64)
for k in range(NB - 1, -1, -1):                           # the SAR loop, vectorised over all input samples
    trial = codes | (1 << k)
    vdac = ((trial[:, None] >> np.arange(NB)) & 1) @ caps / ctot
    codes = np.where(vin >= vdac, trial, codes)
hist = np.bincount(codes, minlength=2 ** NB)[1:-1].astype(float)
dnl = hist / hist.mean() - 1; inl = np.cumsum(dnl)
missing = int(np.sum(hist == 0))
out["sar"] = dict(bits=NB, cap_sigma_pct=0.5, dnl_max=round(float(np.max(np.abs(dnl))), 3), inl_max=round(float(np.max(np.abs(inl))), 3),
                  missing_codes=missing, dnl=[round(float(x), 3) for x in dnl], inl=[round(float(x), 3) for x in inl[::2]], worst_code=int(np.argmax(np.abs(dnl)) + 1))

# ---------------------------------------------------------------- 6. sigma-delta, 1st and 2nd order, 1-bit
def sd(order, osr, n=2 ** 16):
    k = int(round(n / (4 * osr)) // 3) | 1             # an odd FFT bin well inside the signal band
    fin = k / n
    x = 0.5 * np.sin(2 * np.pi * fin * np.arange(n))
    y = np.zeros(n); i1 = i2 = 0.0; q = 0.0
    for t in range(n):
        i1 += x[t] - q
        if order == 1: q = 1.0 if i1 >= 0 else -1.0
        else:
            i2 += i1 - q
            q = 1.0 if i2 >= 0 else -1.0
        y[t] = q
    w = np.hanning(n); Y = np.abs(np.fft.rfft(y * w)) ** 2
    band = n // (2 * osr)
    sig = Y[k - 3:k + 4].sum(); noise = Y[1:band].sum() - sig
    return 10 * math.log10(sig / noise)
sdr = []
for osr in (16, 32, 64, 128):
    sdr.append(dict(osr=osr, snr1=round(sd(1, osr), 1), snr2=round(sd(2, osr), 1)))
out["sigma_delta"] = sdr

# ---------------------------------------------------------------- 7. charge-pump PLL, behavioural
fref, N, Kvco, Icp = 25e6, 40, 200e6, 100e-6        # 1 GHz output, VCO 200 MHz/V
R, C1, C2 = 8e3, 100e-12, 8e-12
dt = 1 / (fref * 200); T = 4e-6
vc = 0.0; vc1 = 0.0; th_ref = 0.0; th_div = 0.0; f0 = 0.8e9
trace = []; t = 0.0; step = 0
while t < T:
    fv = f0 + Kvco * vc
    th_ref += fref * dt; th_div += fv / N * dt
    err = th_ref - th_div                           # phase error in cycles (ideal PFD, linear range)
    i = Icp * max(-1, min(1, err))
    # loop filter: R in series with C1, C2 in parallel
    ic1 = (vc - vc1) / R                            # current into the R-C1 branch
    vc1 += ic1 / C1 * dt
    vc += (i - ic1) / C2 * dt
    if step % 400 == 0: trace.append([round(t * 1e6, 3), round(fv / 1e9, 5)])
    t += dt; step += 1
lock = next((tt for tt, f in trace if all(abs(ff - 1.0) < 0.001 for _, ff in trace[trace.index([tt, f]):])), None)
out["pll"] = dict(fref_mhz=25, n=N, fout_ghz=round(trace[-1][1], 5), lock_us=lock, trace=trace)

(ROOT / "book" / "data" / "vol9.json").write_text(json.dumps(out, separators=(",", ":")))
summ = {k: {a: b for a, b in v.items() if not isinstance(b, list)} if isinstance(v, dict) else v for k, v in out.items()}
print(json.dumps(summ, indent=1))
ok = (out["ota"]["gain_db"] > 30 and out["ota"]["phase_margin_deg"] > 45 and out["bandgap"]["ppm_per_c"] < 100
      and out["ldo"]["droop_mv"] < 200 and out["sar"]["missing_codes"] == 0 and sdr[-1]["snr2"] > sdr[-1]["snr1"]
      and abs(out["pll"]["fout_ghz"] - 1.0) < 0.001)
line = (f"analog           {1 if ok else 0} passed {0 if ok else 1} failed   (ngspice: OTA {out['ota']['gain_db']} dB / {out['ota']['ugb_mhz']} MHz / PM {out['ota']['phase_margin_deg']} deg, "
        f"bandgap {out['bandgap']['vref_v']} V {out['bandgap']['ppm_per_c']} ppm/C, LDO droop {out['ldo']['droop_mv']} mV; SAR DNL {out['sar']['dnl_max']} LSB, "
        f"2nd-order sigma-delta {sdr[-1]['snr2']} dB at OSR 128, PLL locks to {out['pll']['fout_ghz']} GHz)\n")
(ROOT / "build").mkdir(exist_ok=True); (ROOT / "build" / "analog_tests.txt").write_text(line); print(line, end="")
