#!/usr/bin/env python3
"""collect.py : SoC generator results -> book/data/socgen.json (Volume 6, chapter "An SoC generator").
Reads build/socgen/regress.log, the per-program outputs, the generated configs and build/socgen/ppa.json."""
import json, re, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]; B = ROOT / "build/socgen"
sys.path.insert(0, str(ROOT / "tools/socgen"))
from socgen import load

d = {}
log = (B / "regress.log").read_text() if (B / "regress.log").exists() else ""
d["pass"] = len(re.findall(r"^ok ", log, re.M)); d["fail"] = len(re.findall(r"^FAIL ", log, re.M))
d["rejected"] = [dict(file=m.group(1), why=m.group(2)) for m in re.finditer(r"^ok +rejected: configs/socgen/(\S+) \((.*)\)$", log, re.M)]
d["proofs"] = len(re.findall(r"^ok .*\(SAT\)$", log, re.M))          # complete proofs (not bounded checks)
d["same_programs"] = int(m.group(1)) if (m := re.search(r"\((\d+) programs byte-identical\)", log)) else 0
for name in ("atlas", "atlas_lite", "atlas_meter"):
    c = load(ROOT / f"configs/socgen/{name}.yaml")
    progs = re.findall(rf"^ok +{name} \(.*\): (\w+)$", log, re.M)
    failed = re.findall(rf"^FAIL +{name}: (\w+) ", log, re.M)
    r = dict(harts=c["harts"], l1=c["l1_sets"] * 16, l2=c["l2_sets"] * 16, sb=c["sb_depth"], ram_kib=c["ram_size"] // 1024,
             boot=c["boot"] + (" (DMA)" if c["boot"] == "flash" and "dma" in c["dev"] else " (CPU copy)" if c["boot"] == "flash" else ""),
             devices=", ".join(sorted(c["dev"])), uart=f"0x{c['dev']['uart']['base']:08X}", irq_uart=c["irq"]["uart"],
             programs=len(progs), failed=len(failed), program_list=", ".join(progs))
    m = re.search(rf"^ok +{name}: boot ROM builds \((\d+) bytes\)", log, re.M); r["rom_bytes"] = int(m.group(1)) if m else 0
    h = B / f"{name}_hello.txt"
    if h.exists() and (m := re.search(r"^PASS \((\d+) cycles", h.read_text(), re.M)):
        r["hello_cycles"] = int(m.group(1))
    d[name] = r
ppa = json.loads((B / "ppa.json").read_text()) if (B / "ppa.json").exists() else {}
for name, p in ppa.items():
    if name in d:
        d[name].update(area_mm2=p["area_mm2"], flops=p["flops"], cells=p["cells"], fmax=p["fmax_mhz"], crit=p["critical_block"],
                       uncore=p["area_no_core_l2_mm2"], l1_share=p["l1_share"],
                       missing=", ".join(p.get("missing", [])) or "none",
                       l2_mm2=next((round(r["area"] / 1e6, 3) for r in p["rows"] if r["block"] == "l2"), "not synthesised"))
        d[name]["ppa_rows"] = p["rows"]
(ROOT / "book/data/socgen.json").write_text(json.dumps(d, indent=1))
print(f"socgen: {d['pass']} ok, {d['fail']} failed; " + "; ".join(f"{n}: {d[n]['programs']} programs" for n in ("atlas", "atlas_lite", "atlas_meter")))
