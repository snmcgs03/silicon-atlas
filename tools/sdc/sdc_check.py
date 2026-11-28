#!/usr/bin/env python3
"""sdc_check.py : consistency check of constraints/soc_top.sdc against rtl/soc/soc_top.sv.
  - every get_ports pattern matches at least one port of soc_top
  - every clock used by a delay or group was created
  - every port is covered: a clock, an input/output delay, or a false path (unconstrained I/O is the most
    common SDC mistake: the timer then ignores the path)
This is a lint, not a timer: OpenSTA or PrimeTime read the same file for real."""
import re, sys, pathlib, fnmatch
ROOT = pathlib.Path(__file__).resolve().parents[2]
rtl = (ROOT / "rtl/soc/soc_top.sv").read_text()
hdr = rtl[rtl.index("module soc_top"):]; hdr = hdr[:hdr.index(");\n")]
ports = {}
for d, names in re.findall(r"(input|output)\s+logic\s*(?:\[[^\]]*\])?\s*([\w\s,]+?)(?:\[[^\]]*\])?\s*(?:,\s*//|,\s*$|\n|//|$)", hdr, re.M):
    for n in names.split(","):
        n = n.strip()
        if re.fullmatch(r"\w+", n): ports[n] = d
sdc = (ROOT / "constraints/soc_top.sdc").read_text()
sdc_body = "\n".join(l.split(";#")[0] for l in sdc.splitlines() if not l.strip().startswith("#"))
vars_ = dict(re.findall(r"^set (\w+)\s+\[get_ports \{([^}]*)\}\]", sdc_body, re.M))
clocks = set(re.findall(r"create(?:_generated)?_clock -name (\w+)", sdc_body))
errors, covered = [], {}
def ports_of(pats):
    out = set()
    for p in pats.split():
        m = [n for n in ports if fnmatch.fnmatch(n, p)]
        if not m: errors.append(f"pattern '{p}' matches no port")
        out |= set(m)
    return out
for line in sdc_body.splitlines():
    l = line.strip()
    if not l: continue
    for v, pats in vars_.items(): l = l.replace("$" + v, "[get_ports {" + pats + "}]")
    gp = []
    for m in re.finditer(r"\[get_ports (\{[^}]*\}|\w+)\]", l): gp.append(ports_of(m.group(1).strip("{}")))
    for m in re.finditer(r"-clock (\w+)", l):
        if m.group(1) not in clocks: errors.append(f"clock {m.group(1)} not created")
    for m in re.finditer(r"get_clocks \{?([\w ]+)\}?\]", l):
        for c in m.group(1).split():
            if c not in clocks: errors.append(f"clock {c} not created")
    kind = l.split()[0]
    for s in gp:
        for p in s:
            if kind in ("create_clock", "create_generated_clock", "set_input_delay", "set_output_delay", "set_false_path"): covered[p] = kind
unc = sorted(p for p in ports if p not in covered)
n_in = sum(1 for p in ports if ports[p] == "input"); n_out = len(ports) - n_in
ok = not errors and not unc
print(f"SDC {'PASS' if ok else 'FAIL'}: {len(ports)} ports ({n_in} in, {n_out} out), {len(clocks)} clocks, {len(covered)} ports constrained"
      + (f"; errors {errors}" if errors else "") + (f"; unconstrained {unc}" if unc else ""))
sys.exit(0 if ok else 1)
