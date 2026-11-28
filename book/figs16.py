"""figs16.py : Volume 16 figures (practice). Plots read book/data/vol16.json."""
import json, math, pathlib
from figs import Fig, FIGS
from figs0 import Plot

DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(): return json.loads((DATA / "vol16.json").read_text())

def costfig():
    d = _j()['cost']
    f = Fig('v16cost', 900, 300, 'Silicon cost per good die against die area, for published wafer-price estimates and a negative-binomial yield model (D₀ 0.05-0.12 defects/cm², α = 3). Cost grows faster than area because larger dies both fit fewer times on a wafer and yield worse; a new node multiplies the whole curve.')
    p = Plot(f, 80, 20, 520, 230, (math.log10(25), math.log10(800)), (0, 3), 'die area (mm², log scale)', 'log₁₀ $ per good die', xticks=(), yticks=(0, 1, 2, 3))
    for a in (25, 50, 100, 200, 400, 800): f.text(p.X(math.log10(a)), 265, str(a), cls='ft t')
    cls = ['wave2', 'wave', 'thin', 'wave3', 'dash']; lcls = ['ft c2', 'ft c', 'ft s', 'ft r', 'ft b']
    nodes = []
    for r in d:
        if r['node'] not in nodes: nodes.append(r['node'])
    for k, n in enumerate(nodes):
        pts = [(math.log10(r['area']), math.log10(r['cost'])) for r in d if r['node'] == n]
        p.line(pts, cls=cls[k]); f.text(620, 60 + 20 * k, f"{n}: ${[r['cost'] for r in d if r['node'] == n and r['area'] == 100][0]:.0f} at 100 mm²" + (" (dashed)" if k == 4 else ""), anchor='start', cls=lcls[k])
    return f.svg()

FIGS.update({'costfig': costfig})
