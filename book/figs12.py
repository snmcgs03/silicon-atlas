"""figs12.py : Volume 12 figures (physical design and tape-out). Plots read book/data/vol12.json."""
import json, math, pathlib
from figs import Fig, FIGS
from figs0 import Plot

DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(): return json.loads((DATA / "vol12.json").read_text())

def pdflow():
    f = Fig('v12flow', 1000, 330, 'The RTL-to-GDSII flow. Top row: the steps; middle: what each produces; bottom: the open tool (OpenROAD/LibreLane flow) and the commercial equivalents. Each step is followed by a check: equivalence after synthesis, STA after every physical step, DRC/LVS/antenna before tape-out.')
    steps = [('Synthesis', 'gate netlist', 'Yosys + ABC', 'Genus, DC'), ('Floorplan', 'die, rows, macros, IO', 'OpenROAD ifp', 'Innovus, ICC2'),
             ('Power grid', 'rings, straps, rails', 'pdngen', 'Innovus, ICC2'), ('Placement', 'cell positions', 'RePlAce, DPL', 'Innovus, ICC2'),
             ('CTS', 'clock tree', 'TritonCTS', 'CCOpt, ICC2 CTS'), ('Routing', 'wires, vias', 'TritonRoute', 'NanoRoute, Zroute'),
             ('Sign-off', 'GDSII', 'OpenSTA, Magic, KLayout, Netgen', 'Tempus, PrimeTime, Calibre')]
    w = 128; gap = 10
    for i, (s, o, op, co) in enumerate(steps):
        x = 14 + i * (w + gap)
        f.box(x, 30, w, 50, s, cls='iris' if i in (0, 6) else '')
        f.text(x + w / 2, 110, o, cls='ft s')
        f.box(x, 140, w, 60, '', cls='ox'); f.box(x, 220, w, 60, '', cls='')
        for txt, y0 in ((op, 170), (co, 250)):
            parts = [p.strip() for p in txt.split(',')] if len(txt) > 15 else [txt]
            for k, ptxt in enumerate(parts): f.text(x + w / 2, y0 + (k - (len(parts) - 1) / 2) * 16, ptxt, cls='ft t')
        if i < len(steps) - 1: f.wire([(x + w, 55), (x + w + gap, 55)])
    f.text(14, 135, 'open', anchor='start', cls='ft c'); f.text(14, 215, 'commercial', anchor='start', cls='ft s')
    f.text(500, 315, 'checks between steps: logic equivalence (LEC), static timing, IR drop and EM, DRC, LVS, antenna', cls='ft s')
    return f.svg()

def adderppa():
    d = _j(); b = {x['name']: x for x in d['blocks']}
    rows = [('ripple-carry', b['32-bit ripple-carry adder']), ('carry-lookahead', b['32-bit carry-lookahead adder']), ('Kogge-Stone', b['32-bit Kogge-Stone adder'])]
    r0, r2 = rows[0][1], rows[2][1]
    f = Fig('v12add', 900, 280, f'Three 32-bit adders from Volume 0, synthesised to SKY130 HD and timed with the same model: the parallel-prefix Kogge-Stone is {r0["period"] / r2["period"]:.1f}× faster than ripple-carry for {r2["area"] / r0["area"]:.1f}× the area. With a structure-preserving mapping script, synthesis keeps the architecture you write.')
    for i, (nm, r) in enumerate(rows):
        y = 40 + i * 70
        f.text(150, y + 20, nm, anchor='end', cls='ft b')
        wd = r['period'] / 7 * 220; f.raw(f'<rect class="fb hot" x="160" y="{y}" width="{wd:.0f}" height="26"/>'); f.text(166 + wd, y + 18, f"{r['period']:.2f} ns, {r['depth']} levels", anchor='start', cls='ft t')
        wa = r['area'] / 2200 * 180; f.raw(f'<rect class="fb ok" x="620" y="{y}" width="{wa:.0f}" height="26"/>'); f.text(626 + wa, y + 18, f"{r['area']:.0f} µm²", anchor='start', cls='ft t')
    f.text(160, 24, 'critical path', anchor='start', cls='ft s'); f.text(620, 24, 'cell area', anchor='start', cls='ft s')
    return f.svg()

def atpgcurve():
    d = _j()['tt']; c = d['atpg_curve']; F = d['atpg']['faults']
    f = Fig('v12atpg', 900, 290, f'Stuck-at fault coverage of the scanned Tiny Tapeout Atlas-8 against random patterns ({F} faults on {d["atpg"]["scan_inputs"]} controllable and {d["atpg"]["scan_outputs"]} observable points). Coverage climbs fast and then flattens: the last faults are redundant (untestable by any pattern) or random-resistant, which is where deterministic ATPG earns its keep.')
    p = Plot(f, 80, 20, 520, 220, (0, math.log10(c[-1][0]) + 0.1), (80, 100), 'log₁₀ patterns', 'fault coverage (%)', xticks=(1, 2, 3), yticks=(80, 85, 90, 95, 100))
    p.line([(math.log10(n), 100 * k / F) for n, k in c], cls='wave')
    a = d['atpg']
    f.text(640, 60, f"detected {a['detected']} of {a['faults']}", anchor='start', cls='ft c')
    f.text(640, 80, f"redundant {a['redundant']}, random-resistant {a['resistant']}", anchor='start', cls='ft s')
    f.text(640, 100, f"fault coverage {a['coverage']} %", anchor='start', cls='ft s')
    f.text(640, 120, f"test coverage {a['test_coverage']} %", anchor='start', cls='ft s')
    f.text(640, 140, f"{a['patterns']} useful patterns", anchor='start', cls='ft s')
    return f.svg()

def ttcells():
    d = _j()['tt']; h = d['hist']
    f = Fig('v12cells', 900, 300, f'What the Tiny Tapeout Atlas-8 is made of: the twelve most used SKY130 HD cells. The 32-byte memory is 256 plain flip-flops (dfxtp) read through mux4 trees; {d["buffers"]} buf_4 cells were inserted to split high-fanout nets (the read-address and write-enable lines).')
    mx = max(n for _, n in h)
    for i, (nm, n) in enumerate(h):
        y = 16 + i * 22; wd = n / mx * 520
        f.text(200, y + 14, nm, anchor='end', cls='ft t'); f.raw(f'<rect class="fb iris" x="210" y="{y}" width="{wd:.0f}" height="16"/>'); f.text(216 + wd, y + 13, str(n), anchor='start', cls='ft t')
    return f.svg()

FIGS.update({'pdflow': pdflow, 'adderppa': adderppa, 'atpgcurve': atpgcurve, 'ttcells': ttcells})
