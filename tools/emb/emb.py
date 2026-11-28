#!/usr/bin/env python3
"""emb.py : Volume 14 results. Reads the RTOS test output from the RTL SoC (build/rtos/rtl.txt) and from
QEMU (build/rtos/qemu.txt), the device-tree check (build/rtos/dts.txt) and the OpenSBI boot on the SoC
(build/soc_opensbi.txt, Volume 6), and the RTOS code size. Writes book/data/vol14.json, build/emb_tests.txt."""
import json, pathlib, re, subprocess
ROOT = pathlib.Path(__file__).resolve().parents[2]; B = ROOT / "build/rtos"
def results(p):
    t = p.read_text() if p.exists() else ""
    return {k: int(v) for k, v in re.findall(r"^R (\w+) (\d+)", t, re.M)}, t
rtl, rtl_txt = results(B / "rtl.txt"); qemu, _ = results(B / "qemu.txt")
cyc = re.search(r"PASS \((\d+) cycles, (\d+) instructions", rtl_txt)
d = dict(rtl=rtl, qemu=qemu, rtl_cycles=int(cyc.group(1)) if cyc else None, rtl_instr=int(cyc.group(2)) if cyc else None)
size = subprocess.run(["llvm-size", "-A", str(B / "rtos_q.elf")], capture_output=True, text=True).stdout
sec = {m.group(1): int(m.group(2)) for m in re.finditer(r"^(\.\w+)\s+(\d+)", size, re.M)}
d["text_bytes"] = sec.get(".text", 0); d["bss_bytes"] = sec.get(".bss", 0)
src = (ROOT / "sw/rtos/atlas_rtos.c").read_text()
d["kernel_lines"] = src.index("// ---------------------------------------------------------------- tests") and src[:src.index("// ---------------------------------------------------------------- tests")].count("\n")
dts = (B / "dts.txt").read_text().strip() if (B / "dts.txt").exists() else ""
d["dts"] = dts
osbi = (ROOT / "build/soc_opensbi.txt").read_text() if (ROOT / "build/soc_opensbi.txt").exists() else ""
m = re.search(r"soc-opensbi-2h\s+1 passed.*?(\d+) cycles\)", osbi)
d["opensbi_cycles"] = int(m.group(1)) if m else None
d["opensbi_ok"] = bool(m)
for k in ("rr_count0", "rr_count1"):
    pass
if rtl.get("rr_count0"):
    a, b = rtl["rr_count0"], rtl["rr_count1"]; d["rr_ratio"] = round(min(a, b) / max(a, b), 3)
(ROOT / "book/data/vol14.json").write_text(json.dumps(d, indent=1))
ok = rtl.get("fails") == 0 and qemu.get("fails") == 0 and "DTS PASS" in dts and rtl.get("queue_order_ok") == 1 \
     and rtl.get("noinherit_wait_ticks", 0) > rtl.get("inherit_wait_ticks", 99)
line = (f"emb              {1 if ok else 0} passed {0 if ok else 1} failed   (Atlas RTOS on the RTL SoC and QEMU: round-robin, "
        f"preemption latency {rtl.get('lat_avg_cycles')} cycles avg, {rtl.get('cycles_per_switch')} cycles per switch, 200-item queue in order, "
        f"priority inversion {rtl.get('noinherit_wait_ticks')} -> {rtl.get('inherit_wait_ticks')} ticks with inheritance; {dts}; "
        f"OpenSBI boot {'ok' if d['opensbi_ok'] else 'not run'})")
(ROOT / "build/emb_tests.txt").write_text(line + "\n"); print(line)
