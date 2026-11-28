"""figs13.py : Volume 13 figures (inside the EDA tools). Plots read book/data/vol13.json."""
import json, math, pathlib
from figs import Fig, FIGS
from figs0 import Plot

DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(): return json.loads((DATA / "vol13.json").read_text())

def placefig():
    d = _j()['place']; W = d['core_um']
    f = Fig('v13pl', 1000, 340, f'Placing the SECDED netlist ({d["cells"]} cells, {d["nets"]} nets). Left: the quadratic solution, HPWL {d["hpwl_quadratic"]} µm, but cells are pulled towards their pins and overlap in a small region. Right: legalised into {d["rows"]} rows and improved by simulated annealing, HPWL {d["hpwl_anneal"]} µm (random legal placement: {d["hpwl_random"]} µm). Squares: IO pins on the boundary.')
    for k, (title, pts) in enumerate((('quadratic (not legal)', d['pts_quadratic']), ('legalised + annealed', d['pts_final']))):
        x0 = 70 + k * 480; s = 260 / W
        f.raw(f'<rect class="fb" x="{x0}" y="20" width="260" height="260"/>')
        for x, y in pts: f.raw(f'<circle class="fd" cx="{x0 + x * s:.1f}" cy="{280 - y * s:.1f}" r="1.6"/>')
        for x, y in d['pads']: f.raw(f'<rect class="fb hot" x="{x0 + x * s - 3:.1f}" y="{280 - y * s - 3:.1f}" width="6" height="6"/>')
        f.text(x0 + 130, 305, title, cls='ft s')
    return f.svg()

def congfig():
    d = _j()['route']; u = d['use']; n = d['grid']; mx = max(max(r) for r in u)
    f = Fig('v13cg', 900, 330, f'Global-routing demand per tile ({n} × {n} tiles of {d["gcell_um"]:.0f} µm) when each tile edge holds only 10 wires: the centre needs more than it has, and {d["cap10"][-1]["overflow_edges"]} edges stay over capacity after {len(d["cap10"])} rounds of negotiation. With a realistic 24 tracks the same nets route with no overflow in {len(d["cap24"])} rounds. Overflow that negotiation cannot remove means a bigger core or a better placement.')
    s = 260 / n
    for j, row in enumerate(u):
        for i, v in enumerate(row):
            a = v / mx
            f.raw(f'<rect x="{200 + i * s:.1f}" y="{20 + (n - 1 - j) * s:.1f}" width="{s:.1f}" height="{s:.1f}" style="fill:rgb({int(255 - 60 * a)},{int(255 - 200 * a)},{int(255 - 200 * a)});stroke:none"/>')
    f.raw(f'<rect x="200" y="20" width="260" height="260" style="fill:none;stroke:currentColor"/>')
    f.text(520, 80, f'darkest tile: {mx} wires on its two edges', anchor='start', cls='ft s')
    f.text(520, 100, f'capacity 10: overflow on {d["cap10"][-1]["overflow_edges"]} edges', anchor='start', cls='ft r')
    f.text(520, 120, f'capacity 24: 0 overflow, {d["cap24"][-1]["wirelength"]} tile edges', anchor='start', cls='ft c')
    return f.svg()

def stascale():
    d = _j()['sta']
    f = Fig('v13sta', 900, 290, 'Critical path of the ripple-carry and Kogge-Stone adders against width, from the static timing analyser on SKY130 netlists. Ripple grows linearly with width, the prefix adder with log₂ of the width: at 64 bits it is 3.8× faster and 2.2× larger.')
    p = Plot(f, 80, 20, 520, 220, (2, 6.3), (0, 10), 'log₂ width (4 to 64 bits)', 'critical path (ns)', xticks=(2, 3, 4, 5, 6), yticks=(0, 2.5, 5, 7.5, 10))
    L = lambda w: math.log2(w)
    p.line([(L(r['W']), r['rca']) for r in d], cls='wave3'); p.line([(L(r['W']), r['ks']) for r in d], cls='wave')
    for r in d: p.mark(L(r['W']), r['rca'], f"{r['rca']:.2f}", dx=-6, dy=-8, cls='r', anchor='end'); p.mark(L(r['W']), r['ks'], f"{r['ks']:.2f}", dx=6, dy=16, cls='c')
    f.text(640, 60, 'ripple-carry (red)', anchor='start', cls='ft r'); f.text(640, 80, 'Kogge-Stone (blue)', anchor='start', cls='ft c')
    return f.svg()

FIGS.update({'placefig': placefig, 'congfig': congfig, 'stascale': stascale})
