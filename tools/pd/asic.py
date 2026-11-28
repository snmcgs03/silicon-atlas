#!/usr/bin/env python3
"""asic.py : Volume 12 flow. Synthesises blocks of this repository to the SKY130 HD standard cells,
times them (tools/pd/sta.py), and takes the Tiny Tapeout Atlas-8 through gate-level simulation, scan
insertion and ATPG. Writes book/data/vol12.json and build/pd_tests.txt.

    tools/pd/fetch_pdk.sh && python3 tools/pd/asic.py
"""
import json, os, pathlib, shutil, subprocess, sys, collections, time
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from liberty import load
from sta import analyse, repair_fanout
from netlist import cell_models, write_verilog, insert_scan, Comb
import atpg

LIB = ROOT / "build/pdk/sky130_fd_sc_hd__tt_025C_1v80.lib"
OUT = ROOT / "build/pd"; OUT.mkdir(parents=True, exist_ok=True)
V1 = "rtl/rv_decode.sv rtl/rv_alu.sv rtl/rv_regfile.sv rtl/rv_lsu.sv rtl/rv_csr.sv"
BLOCKS = [  # name, top, chparam, files, volume
    ("32-bit ripple-carry adder", "v0_rca", "", "rtl/vol0/v0_adders.sv", 0),
    ("32-bit carry-lookahead adder", "v0_cla", "", "rtl/vol0/v0_adders.sv", 0),
    ("32-bit Kogge-Stone adder", "v0_ks", "", "rtl/vol0/v0_adders.sv", 0),
    ("32-bit barrel shifter", "v0_barrel", "", "rtl/vol0/v0_blocks.sv", 0),
    ("16-bit Booth multiplier", "v0_booth", "", "rtl/vol0/v0_booth.sv", 0),
    ("Atlas-8 CPU", "v0_atlas8", "", "rtl/vol0/v0_atlas8.sv", 0),
    ("RV32I single-cycle core", "rv_core_single", "", V1 + " rtl/rv_core_single.sv", 1),
    ("RV32I 5-stage pipeline", "rv_core_pipe", "", V1 + " rtl/rv_core_pipe.sv", 1),
    ("CRC-32 (8 bits/clock)", "dsp_crc32", "", "rtl/dsp/dsp_blocks.sv", 7),
    ("4x4 INT8 systolic array", "acc_systolic", "", "rtl/acc/acc_systolic.sv", 8),
    ("8b/10b encoder", "pcs_enc8b10b", "", "rtl/serdes/serdes_pcs.sv", 10),
    ("SHA-256 engine", "sec_sha256", "", "rtl/sec/sec_blocks.sv", 11),
    ("SECDED (39,32) enc+dec", "sec_secded", "", "rtl/sec/sec_blocks.sv", 11),
]

SV2V = os.environ.get("SV2V") or shutil.which("sv2v") or str(ROOT.parent / "ext/sv2v-Linux/sv2v")

def synth(top, files, params="", tag=None, defines=(), incs=()):
    """sv2v (SystemVerilog -> Verilog-2005), then Yosys: generic synthesis, flip-flop and gate mapping to
    the SKY130 HD library (dfflibmap, ABC with the Liberty), tie cells for constants."""
    tag = tag or top; j = OUT / f"{tag}.json"; v = OUT / f"{tag}.v2005.v"
    r = subprocess.run([SV2V, f"-I{ROOT}/rtl", *[f"-I{ROOT}/{i}" for i in incs], "-DSYNTHESIS", *[f"-D{d}" for d in defines], *[str(ROOT / f) for f in files.split()]], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(f"{top}: sv2v: {r.stderr[-600:]}")
    v.write_text(r.stdout)
    script = (f"read_liberty -lib {LIB}; read_verilog -sv {v}; {'chparam ' + params + ' ' + top + '; ' if params else ''}"
              
              f"synth -top {top} -flatten; dfflibmap -liberty {LIB}; abc -liberty {LIB} -script +strash;dretime;map,-D,5000;topo;buffer;upsize,-D,5000;dnsize,-D,5000; opt_clean; "
              f"setundef -zero; hilomap -singleton -hicell sky130_fd_sc_hd__conb_1 HI -locell sky130_fd_sc_hd__conb_1 LO; "
              f"opt_clean; write_json {j}")
    r = subprocess.run(["yosys", "-q", "-p", script], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(f"{top}: {r.stderr[-600:]}")
    return j

def synth_adder(top, W):
    """an adder of width W through a small wrapper (parameters set by instantiation, not chparam)"""
    w = OUT / f"wrap_{top}_{W}.sv"
    w.write_text(f"module wrap_{top}_{W} (input logic [{W-1}:0] a, b, input logic cin, output logic [{W-1}:0] s, output logic cout);\n"
                 f"  {top} #(.W({W})) u (.a, .b, .cin, .s, .cout);\nendmodule\n")
    return synth(f"wrap_{top}_{W}", f"rtl/vol0/v0_adders.sv {w.relative_to(ROOT)}", tag=f"{top}_{W}")

def main():
    lib = load(LIB); res = {"blocks": []}; t0 = time.time()
    for name, top, par, files, vol in BLOCKS:
        if not all((ROOT / f).exists() for f in files.split()): print("skip", name); continue
        j = synth(top, files, par)
        r = analyse(j, lib); r.update(name=name, vol=vol)
        r["path"] = r["path"][-12:]
        res["blocks"].append(r)
        print(f"{name:30s} cells {r['cells']:6d}  ff {r['flops']:5d}  area {r['area']:9.0f} um2  period {r['period']:6.2f} ns  depth {r['depth']}")
    # ---------------- Tiny Tapeout Atlas-8: gate-level simulation, scan, ATPG
    j = synth("tt_um_silicon_atlas8", "rtl/tt/tt_um_silicon_atlas8.sv rtl/vol0/v0_atlas8.sv", tag="tt")
    nl = json.loads(j.read_text()); top = "tt_um_silicon_atlas8"; m = nl["modules"][top]
    nbuf = repair_fanout(m, lib)
    tt = analyse(j, lib); tt["buffers"] = nbuf
    hist = collections.Counter(c["type"].split("__")[1] for c in m["cells"].values())
    tt["hist"] = hist.most_common(12)
    (OUT / "tt_gl.v").write_text(write_verilog(m, top))
    types = {c["type"] for c in m["cells"].values()}
    # scan version
    ms = json.loads(json.dumps(m))
    nff, a0, a1 = insert_scan(ms, lib)
    (OUT / "tt_scan_gl.v").write_text(write_verilog(ms, top))
    types |= {c["type"] for c in ms["cells"].values()}
    (OUT / "sky130_models.v").write_text(cell_models(lib, types))
    def gsim(netlist, defs):
        exe = OUT / "tt_sim"
        r = subprocess.run(["iverilog", "-g2012", *defs, "-o", str(exe), str(ROOT / "tb/tb_tt.v"), str(OUT / "sky130_models.v"), str(netlist)],
                           capture_output=True, text=True)
        if r.returncode: raise RuntimeError(r.stderr[-800:])
        out = subprocess.run(["vvp", "-n", str(exe)], capture_output=True, text=True).stdout
        return [l for l in out.splitlines() if l.startswith("TT ")][-1]
    tt["gl_sim"] = gsim(OUT / "tt_gl.v", [])
    tt["scan_sim"] = gsim(OUT / "tt_scan_gl.v", ["-DSCAN", f"-DNFF={nff}"])
    tt["scan_ff"] = nff; tt["area_noscan"] = round(a0, 1); tt["area_scan"] = round(a1, 1)
    tt["scan_overhead_pct"] = round(100 * (a1 - a0) / a0, 1)
    print("TT gate-level:", tt["gl_sim"], "| scan:", tt["scan_sim"], f"| {nff} scan flops, area +{tt['scan_overhead_pct']} %")
    comb = Comb(ms, lib)
    at = atpg.run(comb, words=120)
    tt["atpg"] = {k: v for k, v in at.items() if k != "curve"}
    tt["atpg_curve"] = at["curve"]
    tt["test_cycles"] = at["patterns"] * (nff + 1); tt["test_ms_50mhz"] = round(tt["test_cycles"] / 50e6 * 1e3, 1)
    print("ATPG:", tt["atpg"])
    # Tiny Tapeout tile fit (SKY130 tile ~160 x 100 um; aim for <= ~60 % placement density)
    tile = 160 * 100
    tt["tiles_needed"] = next(t for t in (1, 2, 4, 6, 8) if tt["area"] / (t * tile) <= 0.6)
    tt["util_1x2"] = round(100 * tt["area"] / (2 * tile), 1)
    res["tt"] = tt
    res["lib"] = dict(cells=len(lib["cells"]), corner="tt_025C_1v80", file=LIB.name)
    (ROOT / "book/data/vol12.json").write_text(json.dumps(res, indent=1))
    ok = "PASS" in tt["gl_sim"] and "PASS" in tt["scan_sim"] and at["test_coverage"] > 95
    line = (f"pd               {1 if ok else 0} passed {0 if ok else 1} failed   ({len(res['blocks'])} blocks synthesised to SKY130 HD and timed; "
            f"Tiny Tapeout Atlas-8 {tt['area']:.0f} um2, {tt['period']} ns, gate-level {tt['gl_sim']}; scan {nff} flops {tt['scan_sim']}; "
            f"ATPG {at['detected']}/{at['faults']} stuck-at faults, test coverage {at['test_coverage']} %, {at['patterns']} patterns)")
    (ROOT / "build/pd_tests.txt").write_text(line + "\n")
    print(line, f"[{time.time() - t0:.0f} s]")

if __name__ == "__main__":
    main()
