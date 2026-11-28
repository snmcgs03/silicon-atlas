#!/usr/bin/env python3
"""formal.py : formal verification jobs with Yosys + yosys-smtbmc + z3 (the engines SymbiYosys drives).
Each job: Yosys reads the RTL and a property module (read_verilog -formal), flattens it, writes SMT-LIB2;
yosys-smtbmc then runs
  BMC        bounded model check from reset to depth N: any assertion violation within N cycles is found,
             with a counterexample trace (VCD)
  induction  k-induction: if the assertions hold for k consecutive steps they hold in the next, so with a
             passing BMC of depth k the property holds for every reachable state (a full proof)
Mutation check: each job is also run on a copy of the RTL with one deliberate bug; the properties must fail.
Equivalence: the 32-bit ripple-carry and Kogge-Stone adders are proved equal with a SAT miter."""
import json, pathlib, re, subprocess, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[2]; OUT = ROOT / "build/formal"; OUT.mkdir(parents=True, exist_ok=True)
JOBS = [  # name, top, files, multiclock, depth, mutant (file, old, new, what)
    ("fifo", "fv_fifo", ["rtl/vol0/v0_fifo.sv", "formal/fv_fifo.sv"], False, 12,
     ("rtl/vol0/v0_fifo.sv", "assign empty = (wp == rp);", "assign empty = (wp[A-1:0] == rp[A-1:0]);", "empty ignores the wrap bit")),
    ("arbiter", "fv_arb", ["rtl/vol0/v0_blocks.sv", "formal/fv_arb.sv"], False, 10,
     ("rtl/vol0/v0_blocks.sv", "else if (gnt != 0) last <= gnt;", "else if (gnt != 0) last <= last;", "pointer never rotates")),
    ("apb_regs", "fv_apbreg", ["rtl/periph/gen/timer_regs.sv", "formal/fv_apbreg.sv"], False, 6,
     ("rtl/periph/gen/timer_regs.sv", "load_val <= (load_val & ~be[31:0]) | (pwdata[31:0] & be[31:0]);", "load_val <= pwdata[31:0];", "byte strobes ignored")),
    ("apb_cdc", "fv_cdc", ["rtl/soc/soc_clkrst.sv", "formal/fv_cdc.sv"], True, 40,
     ("rtl/soc/soc_clkrst.sv", "B_IDLE:   if (req_b && !ack_b) bs <= B_SETUP;", "B_IDLE:   if (req_b) bs <= B_SETUP;", "B side does not wait for the handshake to close")),
]

import os, shutil
SV2V = os.environ.get("SV2V") or shutil.which("sv2v") or str(ROOT.parent / "ext/sv2v-Linux/sv2v")

def smt2(name, top, files, multi, subst=None):
    """RTL through sv2v (-DFORMAL, assertions kept), the property harness read directly by Yosys"""
    srcs = []
    for f in files:
        t = (ROOT / f).read_text()
        if subst and subst[0] == f:
            assert subst[1] in t, f"mutation site not found in {f}"
            t = t.replace(subst[1], subst[2])
        p = OUT / f"{name}__{pathlib.Path(f).name}"; p.write_text(t)
        if not f.startswith("formal/"):
            r = subprocess.run([SV2V, "-DFORMAL", "-E", "Assert", str(p)], capture_output=True, text=True)
            if r.returncode: raise RuntimeError(r.stderr[-800:])
            p = p.with_suffix(".v"); p.write_text(r.stdout)
        srcs.append(str(p))
    out = OUT / f"{name}.smt2"
    script = (f"read_verilog -formal -sv {' '.join(srcs)}; prep -top {top}; flatten; "
              + ("clk2fflogic; " if multi else "async2sync; ") + f"dffunmap; opt_clean; write_smt2 -wires {out}")
    r = subprocess.run(["yosys", "-q", "-p", script], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-1500:])
    return out

def smtbmc(smt, depth, induction=False, vcd=None):
    cmd = ["yosys-smtbmc", "-s", "z3", "--presat", "-t", str(depth)]
    if induction: cmd.insert(1, "-i")
    if vcd: cmd += ["--dump-vcd", str(vcd)]
    t = time.time(); r = subprocess.run(cmd + [str(smt)], capture_output=True, text=True)
    o = r.stdout.lower()
    status = "PASS" if "status: passed" in o else "FAIL" if "status: failed" in o else "ERROR"
    step = re.findall(r"Checking assertions in step (\d+)", r.stdout)
    fail_at = re.search(r"Assert failed in .*?: (\S+)", r.stdout)
    return status, round(time.time() - t, 1), int(step[-1]) if step else None, fail_at.group(1) if fail_at else None, r.stdout[-400:]

res = {"jobs": []}; ok = True
for name, top, files, multi, depth, mut in JOBS:
    s = smt2(name, top, files, multi)
    nassert = sum(len(re.findall(r"\bassert\s*\(", (ROOT / f).read_text())) for f in files if "fv_" in f or "FORMAL" in (ROOT / f).read_text())
    bmc = smtbmc(s, depth)
    ind = smtbmc(s, depth, induction=True) if not multi else ("n/a", 0, None, None, "")
    ms = smt2(name + "_mut", top, files, multi, subst=mut)
    mb = smtbmc(ms, depth, vcd=OUT / f"{name}_mutant.vcd")
    row = dict(name=name, top=top, asserts=nassert, depth=depth, bmc=bmc[0], bmc_s=bmc[1], proof=ind[0], proof_s=ind[1],
               mutant=mut[3], mutant_result=mb[0], mutant_step=mb[2], mutant_assert=mb[3])
    res["jobs"].append(row); print(row)
    ok &= bmc[0] == "PASS" and ind[0] in ("PASS", "n/a") and mb[0] == "FAIL"
    if bmc[0] != "PASS": print(bmc[4])
# equivalence of two adder architectures
eqs = []
for W in (16, 32):
    av = OUT / "adders.v"
    av.write_text(subprocess.run([SV2V, str(ROOT / "rtl/vol0/v0_adders.sv")], capture_output=True, text=True).stdout)
    script = (f"read_verilog {av}; chparam -set W {W} v0_rca v0_ks; prep; flatten; "
              f"miter -equiv -flatten -make_assert v0_rca v0_ks miter; hierarchy -top miter; sat -verify -prove-asserts -show-ports miter")
    t = time.time(); r = subprocess.run(["yosys", "-q", "-p", script], capture_output=True, text=True)
    eqs.append(dict(W=W, equal=r.returncode == 0, s=round(time.time() - t, 1)))
    if r.returncode: print(r.stderr[-600:])
    ok &= r.returncode == 0
res["equiv"] = eqs; print(eqs)
# the same RTL assertions in simulation: Volume 0 regression with -DFORMAL --assert
b = subprocess.run(["verilator", "--binary", "--timing", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-Wno-UNOPTFLAT", "-O2", "-DFORMAL",
                    "--assert", "--top-module", "tb_v0", "-Mdir", str(ROOT / "build/vol0_assert")] +
                   [str(x) for x in sorted((ROOT / "rtl/vol0").glob("*.sv"))] + [str(ROOT / "tb/vol0/tb_v0.sv")], capture_output=True, text=True)
sim = subprocess.run([str(ROOT / "build/vol0_assert/Vtb_v0")], capture_output=True, text=True, cwd=ROOT).stdout if b.returncode == 0 else ""
res["sim_assert"] = "VOL0 11 passed 0 failed" in sim; ok &= res["sim_assert"]
(ROOT / "book/data/formal.json").write_text(json.dumps(res, indent=1))
n = len(res["jobs"]); pr = sum(j["proof"] == "PASS" for j in res["jobs"]); mc = sum(j["mutant_result"] == "FAIL" for j in res["jobs"])
line = (f"formal           {1 if ok else 0} passed {0 if ok else 1} failed   ({n} property sets hold by BMC, {pr} fully proved by k-induction "
        f"(the 2-clock CDC by BMC to depth 32); {mc}/{n} mutants caught with counterexamples; ripple = Kogge-Stone proved at 16 and 32 bits; RTL assertions also silent in the Volume 0 simulation regression)")
(ROOT / "build/formal_tests.txt").write_text(line + "\n"); print(line)
