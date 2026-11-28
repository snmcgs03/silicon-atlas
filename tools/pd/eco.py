#!/usr/bin/env python3
"""eco.py : a metal-only ECO on the Tiny Tapeout Atlas-8 netlist (Volume 12/16), and its equivalence proof.
Spec change after layout: pin uio[5] must show "running" (= not halted), as an output.
  RTL       rtl/tt/eco/tt_um_silicon_atlas8_eco.sv (two lines changed)
  netlist   patch the SKY130 netlist of the original design with spare cells only: one inv_1 from the halted
            net to uio_out[5]; uio_oe[5] moved from the LO tie to the HI tie. No re-synthesis, no re-placement
            of existing cells: in silicon this is a change to metal layers that wires up pre-placed spare cells.
  proof     Yosys equivalence (equiv_make / equiv_simple / equiv_induct) of the patched netlist against the reference:
            the signed-off netlist with the spec change written as RTL equations at its outputs ($not, constant 1 from the existing HI tie net).
            Registers match by name, so every output and every register input is proved equal for all reachable
            states. (The signed-off netlist itself was checked against the original RTL by gate-level simulation,
            Volume 12; a commercial LEC tool compares against the new RTL directly, with register mapping.)
  negative  the same proof on a wrong patch (the inverter left out) must fail.
Writes book/data/eco.json and build/eco_tests.txt."""
import json, pathlib, subprocess, sys, copy, re
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]; OUT = ROOT / "build/pd"
sys.path.insert(0, str(HERE))
import asic
from liberty import load
from netlist import cell_models
LIB = load(asic.LIB)
base = json.loads((OUT / "tt.json").read_text())

def patch(nl, with_inv=True):
    nl = copy.deepcopy(nl); m = next(v for v in nl["modules"].values() if v.get("attributes", {}).get("top"))
    halted = m["netnames"]["halted"]["bits"][0]
    hi = next(c["connections"]["HI"][0] for c in m["cells"].values() if c["type"].endswith("conb_1") and isinstance(c["connections"]["HI"][0], int)
              and any(c["connections"]["HI"][0] in p["bits"] for p in m["ports"].values()) is not None)
    nxt = 1 + max(b for c in m["cells"].values() for bits in c["connections"].values() for b in bits if isinstance(b, int))
    nxt = max(nxt, 1 + max(b for p in m["ports"].values() for b in p["bits"] if isinstance(b, int)))
    run = nxt
    if with_inv:
        m["cells"]["eco_spare_inv"] = {"type": "sky130_fd_sc_hd__inv_1", "port_directions": {"A": "input", "Y": "output"},
                                       "connections": {"A": [halted], "Y": [run]}, "attributes": {}, "parameters": {}, "hide_name": 0}
    else:
        run = halted                                         # wrong patch: forgot the inverter
    m["netnames"]["eco_running"] = {"bits": [run], "hide_name": 0, "attributes": {}}
    m["ports"]["uio_out"]["bits"][5] = run
    m["ports"]["uio_oe"]["bits"][5] = hi
    return nl, hi, halted

def reference():
    """the signed-off netlist plus the spec change as RTL-level cells: uio_out[5] = ~halted, uio_oe[5] = 1"""
    nl = copy.deepcopy(base); m = next(v for v in nl["modules"].values() if v.get("attributes", {}).get("top"))
    halted = m["netnames"]["halted"]["bits"][0]; nb = 1 + max(b for c in m["cells"].values() for bits in c["connections"].values() for b in bits if isinstance(b, int))
    nb = max(nb, 1 + max(b for p in m["ports"].values() for b in p["bits"] if isinstance(b, int)))
    m["cells"]["spec_not"] = {"type": "$not", "parameters": {"A_SIGNED": "0", "A_WIDTH": "1", "Y_WIDTH": "1"}, "attributes": {}, "hide_name": 0,
                              "port_directions": {"A": "input", "Y": "output"}, "connections": {"A": [halted], "Y": [nb]}}
    m["netnames"]["eco_running"] = {"bits": [nb], "hide_name": 0, "attributes": {}}
    m["ports"]["uio_out"]["bits"][5] = nb; m["ports"]["uio_oe"]["bits"][5] = m["ports"]["uio_oe"]["bits"][7]   # constant 1 (the HI tie net)
    return nl

def lec(nl, tag):
    j = OUT / f"eco_{tag}.json"; j.write_text(json.dumps(nl))
    types = {c["type"] for c in next(v for v in nl["modules"].values() if v.get("attributes", {}).get("top"))["cells"].values()}
    (OUT / "eco_models.v").write_text(cell_models(LIB, types))
    rj = OUT / "eco_reference.json"; rj.write_text(json.dumps(reference()))
    script = (f"read_verilog {OUT / 'eco_models.v'}; read_json {rj}; hierarchy -top tt_um_silicon_atlas8; proc; flatten; opt_clean; "
              f"rename tt_um_silicon_atlas8 gold; design -stash gold; "
              f"read_verilog {OUT / 'eco_models.v'}; read_json {j}; hierarchy -top tt_um_silicon_atlas8; proc; flatten; opt_clean; "
              f"rename tt_um_silicon_atlas8 gate; design -stash gate; "
              f"design -copy-from gold -as gold gold; design -copy-from gate -as gate gate; "
              f"async2sync; equiv_make gold gate equiv; hierarchy -top equiv; equiv_simple -seq 4; equiv_induct -seq 4; equiv_status")
    r = subprocess.run(["yosys", "-p", script], capture_output=True, text=True)
    st = re.search(r"Found (\d+) \$equiv cells .*?:\s*\n\s*Of those cells (\d+) are proven and (\d+) are unproven", r.stdout, re.S)
    if not st: return dict(error=r.stdout[-1500:] + r.stderr[-800:])
    return dict(cells=int(st.group(1)), proven=int(st.group(2)), unproven=int(st.group(3)))

good, hi, halted = patch(base); bad, _, _ = patch(base, with_inv=False)
g = lec(good, "good"); b = lec(bad, "bad")
print("good patch:", g); print("wrong patch:", b)
ok = g.get("unproven") == 0 and b.get("unproven", 0) > 0
d = dict(change="uio[5] = running (not halted), output", added=["sky130_fd_sc_hd__inv_1 (spare)"], retied=["uio_oe[5]: LO -> HI tie"],
         good=g, bad=b)
(ROOT / "book/data/eco.json").write_text(json.dumps(d, indent=1))
line = (f"eco              {int(ok)} passed {1-int(ok)} failed   (metal-only ECO on the SKY130 Atlas-8 netlist: 1 spare inverter + 1 tie swap; "
        f"equivalence to the reference {g.get('proven')}/{g.get('cells')} points proved; wrong patch leaves {b.get('unproven')} unproven)")
(ROOT / "build/eco_tests.txt").write_text(line + "\n"); print(line)
