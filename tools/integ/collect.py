#!/usr/bin/env python3
"""collect.py : gathers the measured results of the integration and sign-off additions (clock/reset, CDC,
peripheral subsystem, coverage, power-aware simulation, interrupt latency) into book/data/integ.json."""
import json, pathlib, re
ROOT = pathlib.Path(__file__).resolve().parents[2]; B = ROOT / "build"
def rd(n): p = B / n; return p.read_text() if p.exists() else ""
d = {}
t = rd("clkrst_rtl.txt")
m = re.search(r"gate pulses (\d+); mux edges (\d+) shortest pulse ([\d.]+) ns \(sel toggled too fast: ([\d.]+) ns\); CDC (\d+) writes (\d+) reads (\d+) errors", t)
if m: d.update(gate_pulses=int(m[1]), mux_edges=int(m[2]), mux_min=m[3], mux_fast_min=m[4], cdc_writes=int(m[5]), cdc_reads=int(m[6]), cdc_errors=int(m[7]))
m = re.search(r"PASS: (\d+) checks", t); d["clkrst_checks"] = int(m[1]) if m else None
for k in ("cdc_demo", "cdc_bad"):
    m = re.search(r"(\d+) flop bits in (\d+) cells; crossings: SYNC (\d+), QUALIFIED (\d+), LOGIC (\d+), UNSYNC (\d+)", rd(k + ".txt"))
    if m: d[k] = dict(bits=int(m[1]), sync=int(m[3]), qualified=int(m[4]), logic=int(m[5]), unsync=int(m[6]))
t = rd("periph_rtl.txt")
m = re.search(r"scoreboard (\d+) transfers checked, (\d+) errors; functional coverage (\d+) / (\d+) bins \(([\d.]+) %\)", t)
if m: d.update(sb_transfers=int(m[1]), sb_errors=int(m[2]), fcov_got=int(m[3]), fcov_all=int(m[4]), fcov_pct=m[5])
m = re.search(r"PERIPH PASS: (\d+) checks", t); d["periph_checks"] = int(m[1]) if m else None
m = re.search(r"raw RTC interrupt high for (\d+) clocks while off; isolated interrupt high for (\d+)", t)
if m: d.update(pa_raw=int(m[1]), pa_iso=int(m[2]))
m = re.search(r"raw RTC interrupt high for (\d+) clocks while off; isolated interrupt high for (\d+)", rd("periph_noiso.txt"))
if m: d.update(noiso_raw=int(m[1]), noiso_iso=int(m[2]))
cov = rd("periph_cov.txt"); d["code_cov"] = re.search(r"= ([\d.]+) %", cov)[1] if "=" in cov else None
d["code_cov_files"] = [dict(file=a, hit=int(b), all=int(c), pct=e) for a, b, c, e in re.findall(r"^\s+(\S+)\s+(\d+) /\s+(\d+) points\s+([\d.]+) %", cov, re.M)]
lat = {k: int(v) for k, v in re.findall(r"^R (\w+) (\d+)", rd("irqlat.txt"), re.M)}
d["irq"] = lat
d["ps"] = {k: int(v) for k, v in re.findall(r"^R (\w+) (\d+)", rd("soc/prog_periph_2.txt"), re.M)}   # SoC-level peripheral test
m = re.search(r"^soc-programs\s+(\d+) passed\s+(\d+) failed", rd("soc_tests.txt"), re.M)   # Volume 6 program campaign
d["socprog"] = dict(passed=int(m.group(1)), total=int(m.group(1)) + int(m.group(2))) if m else dict(passed=0, total=0)
(ROOT / "book/data/integ.json").write_text(json.dumps(d, indent=1)); print(json.dumps(d)[:600])
