#!/usr/bin/env python3
"""ppa.py : early area/timing estimate of a generated SoC from block-level SKY130 synthesis (Volume 6).

  python3 tools/socgen/ppa.py configs/socgen/atlas.yaml configs/socgen/atlas_lite.yaml ...
  -> build/socgen/ppa.json, a table per configuration

Method (the budgeting step of a real project, before a full-chip synthesis exists):
  1. the configuration decides which blocks exist and with which parameters (harts, sets, depth, devices)
  2. every distinct (block, parameters) is synthesised once to SKY130 HD (tools/pd/asic.py: sv2v, Yosys, ABC with
     the Liberty) and timed by the repository's STA (tools/pd/sta.py); results are cached in build/socgen/ppa/
  3. SoC area = sum of block areas x instances; register count likewise; the SoC's period estimate is the
     slowest block's internal register-to-register path
Not included (and said so in the report): the 4 KiB boot ROM and the debug module (macro / third-party IP: listed,
not synthesised), top-level wiring and placement (typically +10-30 % area after place and route), paths between
blocks, clock tree. Caches are flip-flop arrays here: a real chip uses SRAM macros (Volume 12: about 3-6x smaller)."""
import sys, os, json, pathlib, time
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(ROOT / "tools/pd"))
from socgen import load, CATALOG
import asic
from liberty import load as load_lib
from sta import analyse

CACHE = ROOT / "build/socgen/ppa"; CACHE.mkdir(parents=True, exist_ok=True)
CORE = ("rtl/mc/mc_alu.sv rtl/mc/mc_cache.sv rtl/mc/mc_csr.sv rtl/mc/mc_div.sv rtl/mc/mc_pmp.sv rtl/mc/rvc_expand.sv "
        "rtl/fpu/fpu.sv rtl/fpu/fpu_round.sv rtl/fpu/fpu_unpack.sv rtl/vec/mc_vec.sv rtl/vec/vec_est7.sv rtl/mc/mc_core.sv")
PERIPH = ("rtl/soc/soc_clkrst.sv rtl/periph/gen/timer_regs.sv rtl/periph/gen/i2c_regs.sv rtl/periph/gen/rtc_regs.sv "
          "rtl/periph/gen/pinmux_regs.sv rtl/periph/ps_periph.sv")
# block: (top, files)
BLOCK = {
    "core": ("mc_core", CORE), "sb": ("soc_sb", "rtl/soc/soc_sb.sv"), "l1": ("mp_l1", "rtl/mp/mp_l1.sv"),
    "l2": ("soc_l2", "rtl/soc/soc_l2.sv"), "apb": ("soc_apb", "rtl/soc/soc_apb_decode.sv rtl/soc/soc_apb.sv"),
    "plic": ("soc_plic", "rtl/soc/soc_plic_arb.sv rtl/soc/soc_plic.sv"), "clint": ("soc_clint", "rtl/soc/soc_clint.sv"),
    "coh_mux": ("soc_coh_mux", "rtl/soc/soc_coh_mux.sv"),
    "uart": ("soc_uart", "rtl/soc/soc_uart.sv"), "gpio": ("soc_gpio", "rtl/soc/soc_gpio.sv"),
    "dma": ("soc_dma", "rtl/soc/soc_dma.sv"), "spi": ("soc_spi", "rtl/soc/soc_spi.sv"),
    "wdt": ("soc_wdt", "rtl/soc/soc_wdt.sv"), "periph": ("ps_top", PERIPH),
}

def instances(c):
    """(block, chparam string, count) for one configuration"""
    n = c["harts"]
    L = [("core", "", n), ("sb", f"-set DEPTH {c['sb_depth']}", n), ("l1", f"-set SETS {c['l1_sets']}", n),
         ("l2", f"-set N {n} -set SETS {c['l2_sets']} -set LAT {c['l2_latency']}", 1),
         ("apb", "-set NS 12 -set M 3", 1), ("plic", f"-set N {n}", 1), ("clint", f"-set N {n}", 1), ("coh_mux", "", 1)]
    L += [(d, "", 1) for d in CATALOG if d in c["dev"]]
    return L

def core_area(key):
    """the core (FPU, vector unit, MMU) is too large to flatten in Yosys on a 7 GB machine: synthesise it
    hierarchically, map each module to SKY130 and take the Liberty area (no timing for this block)"""
    import subprocess, re
    v = ROOT / "build/pd/socgen_core.v2005.v"
    r = subprocess.run([asic.SV2V, *[f"-I{ROOT}/{i}" for i in ("rtl", "rtl/mc", "rtl/fpu", "rtl/vec")], "-DSYNTHESIS",
                        *[str(ROOT / f) for f in CORE.split()]], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-400:])
    v.write_text(r.stdout)
    lib = asic.LIB
    script = (f"read_liberty -lib {lib}; read_verilog -sv {v}; synth -top mc_core; dfflibmap -liberty {lib}; "
              f"abc -liberty {lib}; opt_clean; stat -liberty {lib}")
    r = subprocess.run(["yosys", "-q", "-p", script + "; tee -o " + str(CACHE / "core_stat.txt") + " stat -liberty " + str(lib)],
                       capture_output=True, text=True, timeout=5400)
    t = (CACHE / "core_stat.txt").read_text() if (CACHE / "core_stat.txt").exists() else ""
    m = re.findall(r"Chip area for (?:top )?module '\\?mc_core'[^:]*:\s*([\d.]+)", t)
    cells = re.findall(r"Number of cells:\s+(\d+)", t)
    ffs = sum(int(n) for n in re.findall(r"sky130_fd_sc_hd__(?:dfxtp|dfrtp|dfstp|dfbbp|dfrbp|edfxtp|sdf\w*|dlxtp|dlclkp)_\d+\s+(\d+)", t.split("=== design hierarchy ===")[-1]))
    if not m: raise RuntimeError("core: no area in Yosys report: " + (r.stderr or t)[-400:])
    return dict(cells=int(cells[-1]), flops=ffs, area=float(m[-1]), period=0.0, depth=0)

def block(lib, name, par):
    key = (name + par.replace("-set ", "_").replace(" ", "")).replace("__", "_")
    f = CACHE / f"{key}.json"; bad = CACHE / f"{key}.fail"
    if f.exists():
        return json.loads(f.read_text())
    if bad.exists() and os.environ.get("PPA_RETRY") != "1":       # failed before (e.g. out of memory): do not retry
        raise RuntimeError(bad.read_text())
    top, files = BLOCK[name]
    t0 = time.time()
    if name == "core" and os.environ.get("PPA_CORE") != "1":
        # Yosys 0.33 did not finish generic synthesis of mc_core (FPU + vector unit + MMU) in 50 minutes / 4 GB on
        # the 2-CPU, 7 GB machine used for this book; PPA_CORE=1 tries anyway (hierarchical, area only)
        raise RuntimeError("not synthesised: Yosys generic synthesis of mc_core did not finish (PPA_CORE=1 to try)")
    if name == "core":
        r = core_area(key); r["seconds"] = round(time.time() - t0)
        f.write_text(json.dumps(r)); print(f"  synthesised core (hierarchical, area only): {r['area']:.0f} um2 ({r['seconds']} s)", flush=True)
        return r
    try:
        j = asic.synth(top, files, par, tag=f"socgen_{key}", incs=("rtl/mc", "rtl/fpu", "rtl/vec", "rtl/mp", "rtl/soc"))
    except RuntimeError as e:
        why = "out of memory (Yosys/ABC killed on the 7 GB machine)" if "Warning" in str(e)[-200:] else str(e)[-200:]
        bad.write_text(why); raise RuntimeError(why)
    r = analyse(j, lib)
    r = {k: r[k] for k in ("cells", "flops", "area", "period", "depth")}
    r["seconds"] = round(time.time() - t0)
    f.write_text(json.dumps(r))
    print(f"  synthesised {key}: {r['cells']} cells, {r['flops']} flops, {r['area']:.0f} um2, {r['period']:.2f} ns ({r['seconds']} s)", flush=True)
    return r

def main(cfgs):
    lib = load_lib(asic.LIB)
    out = {}
    for f in cfgs:
        c = load(f)
        rows, area, flops, cells, worst = [], 0.0, 0, 0, (0.0, "")
        insts = sorted(instances(c), key=lambda x: x[0] == "core")
        missing = []
        for name, par, k in insts:
            try:
                r = block(lib, name, par)
            except Exception as e:                       # report, do not guess
                print(f"  {name}: not synthesised ({str(e)[:120]})", flush=True); missing.append(name); continue
            rows.append(dict(block=name, params=par.replace("-set ", "").strip(), count=k, area=r["area"] * k,
                             flops=r["flops"] * k, cells=r["cells"] * k, period=r["period"]))
            area += r["area"] * k; flops += r["flops"] * k; cells += r["cells"] * k
            if r["period"] > worst[0]:
                worst = (r["period"], name)
        out[c["name"]] = dict(harts=c["harts"], l1_sets=c["l1_sets"], l2_sets=c["l2_sets"], devices=sorted(c["dev"]),
                              area_um2=round(area), area_mm2=round(area / 1e6, 3), flops=flops, cells=cells,
                              period_ns=round(worst[0], 2), fmax_mhz=round(1000 / worst[0]), critical_block=worst[1],
                              rows=rows, missing=missing)
        o = out[c["name"]]
        o["area_no_core_l2_mm2"] = round(sum(r["area"] for r in rows if r["block"] not in ("core", "l2")) / 1e6, 3)
        o["l1_share"] = round(100 * sum(r["area"] for r in rows if r["block"] == "l1") / max(1, o["area_no_core_l2_mm2"] * 1e6))
        print(f"{c['name']:12s} {'(without ' + ','.join(missing) + ') ' if missing else ''}{o['area_mm2']:7.3f} mm2  {flops:6d} flops  {cells:7d} cells  "
              f"fmax {o['fmax_mhz']} MHz (block {worst[1]})")
    p = ROOT / "build/socgen/ppa.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(out); p.write_text(json.dumps(old, indent=1))

if __name__ == "__main__":
    main(sys.argv[1:] or [str(ROOT / "configs/socgen/atlas.yaml")])
