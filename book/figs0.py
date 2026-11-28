"""figs0.py : the figures of Volume 0. Plots read the measured data in book/data/
(vol0_spice.json from tools/vol0/spice.py, vol0_ppa.json from tools/vol0/adder_ppa.sh)."""
import json, math, pathlib
from figs import Fig, FIGS

DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(name):
    return json.loads((DATA / name).read_text())

# ---------------------------------------------------------------- helpers
def circle(f, x, y, r, text='', cls='', sub=''):
    f.raw(f'<circle class="fb {cls}" cx="{x}" cy="{y}" r="{r}"/>')
    if text: f.text(x, y + (0 if sub else 4), text, cls='ft b')
    if sub: f.text(x, y + 15, sub, cls='ft s')

def arc(f, x1, y1, x2, y2, bend=30, cls='', label='', lx=0, ly=0):
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    dx, dy = x2 - x1, y2 - y1; d = math.hypot(dx, dy) or 1
    cx, cy = mx - dy / d * bend, my + dx / d * bend
    f.raw(f'<path class="fw {cls}" d="M{x1},{y1} Q{cx:.1f},{cy:.1f} {x2},{y2}" marker-end="url(#{f.name}-a)"/>')
    if label:
        px, py = 0.25 * x1 + 0.5 * cx + 0.25 * x2, 0.25 * y1 + 0.5 * cy + 0.25 * y2   # the curve's midpoint
        f.raw(f'<circle cx="{px+lx:.1f}" cy="{py+ly-4:.1f}" r="9" fill="var(--surface)" stroke="none"/>')
        f.text(px + lx, py + ly, label, cls='ft c')

def loop(f, x, y, r, label='', up=True):
    s = -1 if up else 1
    f.raw(f'<path class="fw" d="M{x-10},{y+s*r} C{x-30},{y+s*(r+40)} {x+30},{y+s*(r+40)} {x+10},{y+s*r}" marker-end="url(#{f.name}-a)"/>')
    if label: f.text(x, y + s * (r + 36) + (0 if up else 10), label, cls='ft c')

class Plot:
    """axes at (x0, y0) top-left, w x h pixels, data ranges xr, yr"""
    def __init__(self, f, x0, y0, w, h, xr, yr, xt='', yt='', xticks=(), yticks=()):
        self.f, self.x0, self.y0, self.w, self.h, self.xr, self.yr = f, x0, y0, w, h, xr, yr
        for t in xticks:
            X = self.X(t); f.raw(f'<line class="grid" x1="{X:.1f}" y1="{y0}" x2="{X:.1f}" y2="{y0+h}"/>'); f.text(X, y0 + h + 16, f'{t:g}', cls='ft t')
        for t in yticks:
            Y = self.Y(t); f.raw(f'<line class="grid" x1="{x0}" y1="{Y:.1f}" x2="{x0+w}" y2="{Y:.1f}"/>'); f.text(x0 - 8, Y + 4, f'{t:g}', anchor='end', cls='ft t')
        f.raw(f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="none" stroke="currentColor" stroke-width="1"/>')
        if xt: f.text(x0 + w / 2, y0 + h + 34, xt, cls='ft s')
        if yt: f.raw(f'<text class="ft s" x="{x0-40}" y="{y0+h/2}" text-anchor="middle" transform="rotate(-90 {x0-40} {y0+h/2})">{yt}</text>')
    def X(self, v): return self.x0 + (v - self.xr[0]) / (self.xr[1] - self.xr[0]) * self.w
    def Y(self, v): return self.y0 + self.h - (v - self.yr[0]) / (self.yr[1] - self.yr[0]) * self.h
    def line(self, pts, cls='wave'):
        d = ' '.join(f'{self.X(x):.1f},{self.Y(y):.1f}' for x, y in pts)
        self.f.raw(f'<polyline class="fw {cls}" points="{d}"/>')
    def mark(self, x, y, label='', cls='c', dx=6, dy=-6, anchor='start'):
        self.f.raw(f'<circle class="fd" cx="{self.X(x):.1f}" cy="{self.Y(y):.1f}" r="3.5"/>')
        if label: self.f.text(self.X(x) + dx, self.Y(y) + dy, label, anchor=anchor, cls='ft ' + cls)

def mos(f, x, y, kind='n', label='', flip=False):
    """a MOSFET symbol: gate on the left at (x, y+20); drain top (x+30, y), source bottom (x+30, y+40)"""
    f.wire([(x, y + 20), (x + 16, y + 20)], arrow=False)
    if kind == 'p': f.raw(f'<circle class="fb" cx="{x+12}" cy="{y+20}" r="4"/>')
    f.wire([(x + 18, y + 6), (x + 18, y + 34)], arrow=False, cls='bus')
    f.wire([(x + 23, y + 4), (x + 23, y + 36)], arrow=False)
    f.wire([(x + 23, y + 8), (x + 30, y + 8), (x + 30, y)], arrow=False)
    f.wire([(x + 23, y + 32), (x + 30, y + 32), (x + 30, y + 40)], arrow=False)
    if label: f.text(x + 36, y + 24, label, anchor='start', cls='ft t')

def rail(f, x1, x2, y, text):
    f.wire([(x1, y), (x2, y)], arrow=False, cls='bus'); f.text(x2 + 6, y + 4, text, anchor='start', cls='ft t')

# ---------------------------------------------------------------- 1. the abstraction ladder
def v0ladder():
    f = Fig('lad', 980, 330, 'The abstraction ladder: transistors make gates, gates make blocks, blocks written in RTL make a processor, processors and devices make an SoC, and software runs on the SoC. Each rung hides the one below behind a contract.')
    rungs = [('Transistor', 'a voltage switch', 'Vol 0 ch 1-3', 'n'),
             ('Gate', 'NAND, NOR, flop', 'Vol 0 ch 4, 9', 'p'),
             ('Block', 'adder, FIFO, FSM', 'Vol 0 ch 6-13', 'ox'),
             ('RTL', 'SystemVerilog', 'Vol 0 ch 14-17', 'iris'),
             ('Processor', 'datapath + control', 'Vol 1-4', 'blue'),
             ('Cluster, SoC', 'cores, caches, I/O', 'Vol 5-6', 'ok'),
             ('Software', 'firmware, OS, apps', 'Vol 1-3, 6', 'st')]
    for i, (a, b, c, cls) in enumerate(rungs):
        x = 20 + i * 136; y = 236 - i * 34
        f.box(x, y, 128, 60, a, b, cls=cls)
        f.text(x + 64, y - 8, c, cls='ft c')
    f.wire([(30, 316), (950, 316)], cls='gold'); f.text(490, 310, 'each rung is a contract: use the one below without looking inside it', cls='ft l')
    return f.svg()

# ---------------------------------------------------------------- 2. MOSFET cross-section
def mosxs():
    f = Fig('mxs', 960, 300, 'An nMOS transistor in cross-section. The gate sits on a thin oxide above p-type silicon between two n+ regions. A positive gate voltage above Vt pulls electrons under the oxide into a channel that connects source and drain.')
    f.box(60, 150, 520, 120, '', cls='p', r=2); f.text(320, 260, 'p-type substrate (body)', cls='ft s')
    f.box(90, 150, 130, 50, 'n+', 'source', cls='n', r=2); f.box(420, 150, 130, 50, 'n+', 'drain', cls='n', r=2)
    f.box(230, 136, 180, 14, '', cls='ox', r=1); f.text(224, 147, 'oxide ~4 nm', anchor='end', cls='ft t')
    f.box(230, 88, 180, 48, 'gate', 'poly or metal', cls='iris', r=2)
    f.raw('<rect class="fill" x="220" y="150" width="200" height="8"/>'); f.text(320, 216, 'channel (inversion layer) forms here when VGS > Vt', cls='ft c')
    f.wire([(320, 88), (320, 50)], arrow=False); f.text(320, 42, 'G', cls='ft b')
    f.wire([(155, 150), (155, 50)], arrow=False); f.text(155, 42, 'S', cls='ft b')
    f.wire([(485, 150), (485, 50)], arrow=False); f.text(485, 42, 'D', cls='ft b')
    f.wire([(320, 270), (320, 290)], arrow=False); f.text(338, 292, 'B', anchor='start', cls='ft b')
    f.wire([(230, 168), (410, 168)], cls='acc'); f.text(320, 236, 'L = channel length (arrow); the "node" name once meant L', cls='ft s')
    # right: the three regions
    x = 640
    f.text(x, 60, 'Three regions (VGS, VDS > 0)', anchor='start', cls='ft b')
    rows = [('cutoff', 'VGS < Vt', 'ID ≈ 0 (only leakage)'),
            ('linear', 'VDS < VGS − Vt', 'ID = k(VGS−Vt−VDS/2)·VDS'),
            ('saturation', 'VDS ≥ VGS − Vt', 'ID = (k/2)(VGS−Vt)²(1+λVDS)')]
    for i, (a, b, c) in enumerate(rows):
        y = 84 + i * 62
        f.box(x, y, 300, 52, '', cls=['hot', 'blue', 'ok'][i])
        f.text(x + 10, y + 20, a, anchor='start', cls='ft b'); f.text(x + 110, y + 20, b, anchor='start', cls='ft t')
        f.text(x + 10, y + 40, c, anchor='start', cls='ft m')
    f.text(x, 286, 'k = μ·Cox·W/L : wider or shorter = stronger', anchor='start', cls='ft l')
    return f.svg()

def idvd():
    d = _j('vol0_spice.json')['idvd']
    f = Fig('idvd', 1000, 330, 'Measured nMOS output characteristics (ngspice, level-1 model, W/L = 1 µm / 0.18 µm). Below VDS = VGS − Vt the device behaves like a resistor (linear region); above it, the current saturates and depends mainly on VGS.')
    ymax = max(p[1] for c in d.values() for p in c)
    yt = 50 * math.ceil(ymax / 50 / 4)
    p = Plot(f, 90, 20, 560, 250, (0, 1.8), (0, yt * 4), 'VDS (V)', 'ID (µA)', xticks=(0, 0.3, 0.6, 0.9, 1.2, 1.5, 1.8), yticks=[yt * i for i in range(5)])
    cols = ['wave3', 'wave2', 'wave', 'wave', 'wave']
    for i, (vg, c) in enumerate(d.items()):
        p.line(c, cls=cols[min(i, 4)])
        p.mark(c[-1][0], c[-1][1], f'VGS = {vg} V', dx=8, dy=4)
    # boundary VDS = VGS - Vt
    pts = []
    for vg, c in d.items():
        vds = float(vg) - 0.45
        q = min(c, key=lambda r: abs(r[0] - vds)); pts.append((q[0], q[1]))
    p.line(pts, cls='thin dash'); f.text(p.X(0.55), p.Y(yt * 3.6), 'linear │ saturation', cls='ft l')
    f.text(920, 60, 'VDS = VGS − Vt', cls='ft s'); f.text(920, 76, '(dashed line)', cls='ft s')
    f.text(920, 120, 'Saturation current', cls='ft s'); f.text(920, 136, 'grows with (VGS − Vt)²', cls='ft s')
    f.text(920, 180, 'Slope in saturation', cls='ft s'); f.text(920, 196, '= channel-length', cls='ft s'); f.text(920, 212, 'modulation (λ)', cls='ft s')
    return f.svg()

# ---------------------------------------------------------------- 3. inverter
def cmosinv():
    s = _j('vol0_spice.json'); v = s['inv']
    f = Fig('inv', 980, 340, f'The CMOS inverter and its measured transfer curve. Exactly one of the two transistors conducts in each steady state, so no current flows from VDD to ground. Switching threshold VM = {v["vm"]} V; noise margins NML = {v["nml"]} V and NMH = {v["nmh"]} V; peak gain {v["gain"]}.')
    rail(f, 60, 200, 40, 'VDD'); rail(f, 60, 200, 290, 'GND')
    mos(f, 90, 70, 'p', 'pMOS'); mos(f, 90, 200, 'n', 'nMOS')
    f.wire([(120, 70), (120, 40)], arrow=False); f.wire([(120, 240), (120, 290)], arrow=False)
    f.wire([(120, 110), (120, 200)], arrow=False); f.wire([(120, 155), (180, 155)]); f.text(190, 159, 'Y', anchor='start', cls='ft b'); f.dot(120, 155)
    f.wire([(90, 90), (70, 90), (70, 220), (90, 220)], arrow=False); f.wire([(30, 155), (70, 155)], arrow=False); f.dot(70, 155)
    f.text(22, 159, 'A', anchor='end', cls='ft b')
    f.text(120, 318, 'A = 0: pMOS on, Y pulled to VDD', cls='ft s'); f.text(120, 334, 'A = 1: nMOS on, Y pulled to GND', cls='ft s')
    p = Plot(f, 330, 20, 340, 260, (0, 1.8), (0, 1.8), 'Vin (V)', 'Vout (V)', xticks=(0, 0.45, 0.9, 1.35, 1.8), yticks=(0, 0.45, 0.9, 1.35, 1.8))
    p.line(s['vtc'], cls='wave')
    p.line([(0, 0), (1.8, 1.8)], cls='thin dash')
    p.mark(v['vm'], v['vm'], f'VM {v["vm"]}', dx=8, dy=0)
    p.mark(v['vil'], v['voh'], f'VIL {v["vil"]}', dx=-8, dy=18, anchor='end', cls='c2')
    p.mark(v['vih'], v['vol'], f'VIH {v["vih"]}', dx=8, dy=-6, cls='c2')
    x = 720
    f.text(x, 40, 'Measured (ngspice)', anchor='start', cls='ft b')
    rows = [('VOH / VOL', f'{v["voh"]} / {v["vol"]} V'), ('VIL / VIH', f'{v["vil"]} / {v["vih"]} V'),
            ('NML = VIL − VOL', f'{v["nml"]} V'), ('NMH = VOH − VIH', f'{v["nmh"]} V'), ('VM', f'{v["vm"]} V (≈ VDD/2)'),
            ('peak gain', f'{v["gain"]}')]
    for i, (a, b) in enumerate(rows):
        f.text(x, 70 + i * 26, a, anchor='start', cls='ft s'); f.text(x + 130, 70 + i * 26, b, anchor='start', cls='ft m')
    f.text(x, 240, 'VIL, VIH: where the slope is −1.', anchor='start', cls='ft l')
    f.text(x, 258, 'A noise smaller than the margin', anchor='start', cls='ft l')
    f.text(x, 276, 'is removed by the next gate.', anchor='start', cls='ft l')
    return f.svg()

def invwave():
    s = _j('vol0_spice.json'); d = s['inv_fo4']; w = d['wave']
    f = Fig('invw', 900, 300, f'Measured inverter switching with a fan-out of four (FO4). Propagation delay is measured between the 50 % points: tpHL = {d["tphl"]} ps, tpLH = {d["tplh"]} ps. The finite slope of each edge is the load capacitance being charged through the transistor\'s resistance.')
    t0 = w[0][0]
    p = Plot(f, 80, 20, 640, 220, (0, w[-1][0] - t0), (-0.1, 1.95), 'time (ns)', 'V', xticks=(0, 1, 2, 3, 4), yticks=(0, 0.9, 1.8))
    p.line([(r[0] - t0, r[1]) for r in w], cls='wave2'); p.line([(r[0] - t0, r[2]) for r in w], cls='wave')
    f.text(740, 60, 'input (green)', anchor='start', cls='ft c2'); f.text(740, 80, 'output (blue)', anchor='start', cls='ft c')
    f.text(740, 130, f'tpHL {d["tphl"]} ps', anchor='start', cls='ft m'); f.text(740, 150, f'tpLH {d["tplh"]} ps', anchor='start', cls='ft m')
    f.text(740, 170, f'tp {d["tp"]} ps', anchor='start', cls='ft m'); f.text(740, 200, f'E/cycle {d["energy_fj"]} fJ', anchor='start', cls='ft m')
    return f.svg()

def nandnor():
    s = _j('vol0_spice.json'); a, b = s['nand2_fo4'], s['nor2_fo4']
    f = Fig('nn', 980, 330, f'NAND2 and NOR2 in CMOS. A NAND puts its nMOS in series and pMOS in parallel; a NOR does the opposite. With the inverter\'s transistor sizes, the series pair is about twice as slow: measured NAND2 tpHL {a["tphl"]} ps, NOR2 tpLH {b["tplh"]} ps (inverter FO4 ≈ {s["inv_fo4"]["tp"]} ps). Slow pMOS in series is why libraries prefer NAND.')
    def gate(x0, nand):
        rail(f, x0, x0 + 240, 30, 'VDD'); rail(f, x0, x0 + 240, 300, 'GND')
        if nand:
            mos(f, x0 + 30, 50, 'p', 'A'); mos(f, x0 + 140, 50, 'p', 'B')
            f.wire([(x0 + 60, 50), (x0 + 60, 30)], arrow=False); f.wire([(x0 + 170, 50), (x0 + 170, 30)], arrow=False)
            f.wire([(x0 + 60, 90), (x0 + 60, 130), (x0 + 170, 130), (x0 + 170, 90)], arrow=False)
            mos(f, x0 + 80, 150, 'n', 'A'); mos(f, x0 + 80, 220, 'n', 'B')
            f.wire([(x0 + 110, 130), (x0 + 110, 150)], arrow=False); f.wire([(x0 + 110, 190), (x0 + 110, 220)], arrow=False)
            f.wire([(x0 + 110, 260), (x0 + 110, 300)], arrow=False)
            f.box(x0 + 150, 160, 92, 90, '', cls='hot ghost'); f.text(x0 + 196, 200, 'series nMOS', cls='ft r'); f.text(x0 + 196, 216, '2× resistance', cls='ft r')
            out_y = 130; f.text(x0 + 120, 318, 'Y = NOT(A AND B)', cls='ft b')
        else:
            mos(f, x0 + 80, 40, 'p', 'A'); mos(f, x0 + 80, 105, 'p', 'B')
            f.wire([(x0 + 110, 40), (x0 + 110, 30)], arrow=False); f.wire([(x0 + 110, 80), (x0 + 110, 105)], arrow=False)
            f.wire([(x0 + 110, 145), (x0 + 110, 190)], arrow=False)
            mos(f, x0 + 30, 210, 'n', 'A'); mos(f, x0 + 140, 210, 'n', 'B')
            f.wire([(x0 + 60, 210), (x0 + 60, 190), (x0 + 170, 190), (x0 + 170, 210)], arrow=False)
            f.wire([(x0 + 60, 250), (x0 + 60, 300)], arrow=False); f.wire([(x0 + 170, 250), (x0 + 170, 300)], arrow=False)
            f.box(x0 + 150, 40, 92, 110, '', cls='hot ghost'); f.text(x0 + 196, 90, 'series pMOS', cls='ft r'); f.text(x0 + 196, 106, 'slowest case', cls='ft r')
            out_y = 190; f.text(x0 + 120, 318, 'Y = NOT(A OR B)', cls='ft b')
        f.wire([(x0 + 110, out_y), (x0 + 250, out_y)]); f.dot(x0 + 110, out_y); f.text(x0 + 256, out_y + 4, 'Y', anchor='start', cls='ft b')
    gate(30, True); f.text(150, 14, 'NAND2', cls='ft b')
    gate(370, False); f.text(490, 14, 'NOR2', cls='ft b')
    x = 720; f.text(x, 50, 'Measured, FO4 load', anchor='start', cls='ft b')
    rows = [('', 'tpHL', 'tpLH'), ('inverter', s['inv_fo4']['tphl'], s['inv_fo4']['tplh']), ('NAND2', a['tphl'], a['tplh']), ('NOR2', b['tphl'], b['tplh'])]
    for i, r in enumerate(rows):
        for j, c in enumerate(r):
            f.text(x + j * 85, 80 + i * 26, f'{c}' + (' ps' if i and j else ''), anchor='start', cls='ft m' if i else 'ft s')
    f.text(x, 210, 'Fix: widen the series devices', anchor='start', cls='ft l'); f.text(x, 228, '(2× for NAND2 nMOS,', anchor='start', cls='ft l')
    f.text(x, 246, ' 2× for NOR2 pMOS).', anchor='start', cls='ft l'); f.text(x, 274, 'Libraries do this for you:', anchor='start', cls='ft l')
    f.text(x, 292, 'NAND2_X1, X2, X4 ...', anchor='start', cls='ft l')
    return f.svg()

def vddscan():
    s = _j('vol0_spice.json')['vdd_scan']
    f = Fig('vdd', 900, 300, 'Measured supply-voltage scaling of an inverter driving FO4. Lowering VDD from 1.8 V to 1.0 V makes the gate about 3.4× slower but cuts the switching energy about 3.3×, close to the (1.8/1.0)² = 3.24 that E = C·V² predicts. This trade is what DVFS exploits.')
    p = Plot(f, 80, 20, 330, 220, (1.0, 1.8), (0, 180), 'VDD (V)', 'tp (ps)', xticks=(1.0, 1.2, 1.4, 1.6, 1.8), yticks=(0, 60, 120, 180))
    p.line([(r['vdd'], r['tp']) for r in s], cls='wave3')
    for r in s: p.mark(r['vdd'], r['tp'], f'{r["tp"]}', cls='r', dx=8, dy=-6)
    q = Plot(f, 520, 20, 330, 220, (1.0, 1.8), (0, 80), 'VDD (V)', 'energy per cycle (fJ)', xticks=(1.0, 1.2, 1.4, 1.6, 1.8), yticks=(0, 20, 40, 60, 80))
    q.line([(r['vdd'], r['energy_fj']) for r in s], cls='wave2')
    for r in s: q.mark(r['vdd'], r['energy_fj'], f'{r["energy_fj"]}', cls='c2', dx=8 if r['vdd'] < 1.1 else -4, dy=-8, anchor='start' if r['vdd'] < 1.1 else 'end')
    return f.svg()

# ---------------------------------------------------------------- 4. fabrication
def fabflow():
    f = Fig('fab', 980, 345, 'From sand to a packaged chip. Front-end-of-line (FEOL) builds transistors in the silicon; back-end-of-line (BEOL) stacks copper wires and vias above them. Each layer repeats the same loop: deposit, pattern with lithography, etch or implant, clean.')
    steps = [('Wafer', 'Si crystal, 300 mm'), ('Oxidise /', 'deposit film'), ('Lithography', 'resist + mask + light'),
             ('Etch / implant', 'remove or dope'), ('Strip, clean', 'CMP: flatten'), ('Next layer', '×40-80 masks')]
    for i, (a, b) in enumerate(steps):
        x = 20 + i * 158; f.box(x, 30, 142, 56, a, b, cls='iris' if i == 2 else '')
        if i < 5: f.wire([(x + 142, 58), (x + 158, 58)])
    f.wire([(850, 86), (850, 110), (250, 110), (250, 86)], cls='acc'); f.text(550, 126, 'repeat for every layer', cls='ft c')
    # metal stack cross-section
    x0 = 40
    f.box(x0, 280, 420, 30, 'silicon: transistors (FEOL)', cls='p', r=2)
    for i, (n, w) in enumerate([('M1', 12), ('M2', 14), ('M3', 18), ('M4-M6', 26), ('top metal', 34)]):
        y = 262 - i * 30
        k = 0
        while k + 40 + i * 10 <= 410:
            f.raw(f'<rect class="fb ox" x="{x0 + k + 10}" y="{y - min(w, 14)/2:.0f}" width="{30 + i * 10}" height="{min(w, 14)}" rx="1"/>')
            k += 60 + i * 20
        f.text(x0 + 430, y + 4, n, anchor='start', cls='ft t')
    f.text(x0 + 210, 332, 'BEOL: copper wires and vias above, thicker and wider going up', cls='ft s')
    x = 560
    f.text(x, 170, 'After the fab', anchor='start', cls='ft b')
    for i, t in enumerate(['wafer test (probe card): find bad dice', 'dice, package (wire-bond or flip-chip)', 'final test, burn-in, binning by speed',
                           'yield ≈ e^(−D·A): defect density × die area']):
        f.text(x, 196 + i * 24, '• ' + t, anchor='start', cls='ft s')
    return f.svg()

# ---------------------------------------------------------------- 5. K-map
def kmap():
    f = Fig('km', 900, 300, 'A four-variable Karnaugh map for f(a,b,c,d) = Σm(0,2,5,7,8,10,13,15). Rows and columns follow Gray order so neighbours differ in one variable; the four corners are one group. Result: f = b·d + b̄·d̄ = NOT(b XOR d).')
    ones = {0, 2, 5, 7, 8, 10, 13, 15}
    g = ['00', '01', '11', '10']
    x0, y0, c = 140, 60, 60
    f.text(x0 - 30, y0 - 18, 'ab \\ cd', cls='ft t')
    for j, cd in enumerate(g): f.text(x0 + j * c + c / 2, y0 - 8, cd, cls='ft m')
    for i, ab in enumerate(g):
        f.text(x0 - 20, y0 + i * c + c / 2 + 5, ab, cls='ft m')
        for j, cd in enumerate(g):
            m = int(ab + cd, 2); on = m in ones
            f.box(x0 + j * c, y0 + i * c, c, c, '1' if on else '0', cls='ok' if on else '', r=0)
            f.text(x0 + j * c + 50, y0 + i * c + 14, str(m), cls='ft t')
    # group b·d : rows 01,11 cols 01,11
    f.raw(f'<rect x="{x0+c+6}" y="{y0+c+6}" width="{2*c-12}" height="{2*c-12}" rx="14" fill="none" stroke="var(--accent)" stroke-width="3"/>')
    for (i, j) in [(0, 0), (0, 3), (3, 0), (3, 3)]:
        f.raw(f'<circle cx="{x0 + j*c + c/2}" cy="{y0 + i*c + c/2}" r="22" fill="none" stroke="var(--gold-3)" stroke-width="3"/>')
    x = 470
    f.text(x, 80, 'Groups (powers of two, may wrap):', anchor='start', cls='ft b')
    f.text(x, 108, 'blue square: b = 1 and d = 1  →  b·d', anchor='start', cls='ft c')
    f.text(x, 132, 'four corners: b = 0 and d = 0  →  b̄·d̄', anchor='start', cls='ft s')
    f.text(x, 170, 'f = b·d + b̄·d̄ = NOT(b ⊕ d)', anchor='start', cls='ft m')
    f.text(x, 200, '8 minterms × 4 literals → 1 XNOR gate', anchor='start', cls='ft l')
    f.text(x, 240, 'Synthesis tools do this (and far more)', anchor='start', cls='ft l'); f.text(x, 258, 'with algorithms, not maps.', anchor='start', cls='ft l')
    return f.svg()

# ---------------------------------------------------------------- 6. adders
def adders():
    f = Fig('add', 980, 330, 'Left: a full adder, and a ripple-carry adder built from a chain of them: the carry has to pass through every bit. Right: a Kogge-Stone prefix network for 8 bits: every position combines with the one 1, 2, then 4 places to its right, so all carries are ready after log2(8) = 3 levels.')
    # full adder chain
    for i in range(4):
        x = 330 - i * 90
        f.box(x, 60, 64, 56, 'FA', f'bit {i}')
        f.wire([(x + 20, 30), (x + 20, 60)]); f.wire([(x + 44, 30), (x + 44, 60)]); f.text(x + 20, 24, f'a{i}', cls='ft t'); f.text(x + 44, 24, f'b{i}', cls='ft t')
        f.wire([(x + 32, 116), (x + 32, 146)]); f.text(x + 32, 160, f's{i}', cls='ft t')
        if i < 3: f.wire([(x, 88), (x - 26, 88)], cls='red')
    f.wire([(420, 88), (394, 88)]); f.text(424, 92, 'cin', anchor='start', cls='ft t'); f.text(40, 92, 'cout', anchor='end', cls='ft t')
    f.wire([(64, 88), (44, 88)], cls='red')
    f.text(210, 192, 'carry path: 2 gates per bit → depth ≈ 2W', cls='ft r')
    f.text(210, 222, 's = a ⊕ b ⊕ cin', cls='ft m'); f.text(210, 242, 'cout = a·b + cin·(a ⊕ b)', cls='ft m')
    f.text(210, 272, 'g = a·b generates a carry; p = a ⊕ b propagates one', cls='ft l')
    # Kogge-Stone 8
    x0, dx, y0, dy = 520, 54, 50, 62
    for lvl in range(4):
        for i in range(8):
            X = x0 + (7 - i) * dx; Y = y0 + lvl * dy
            if lvl > 0:
                D = 1 << (lvl - 1)
                f.wire([(X, Y - dy + 6), (X, Y - 7)], arrow=False, cls='thin')
                if i >= D: f.wire([(X + D * dx, Y - dy + 6), (X + 3, Y - 7)], arrow=False, cls='fwd')
            comb = lvl > 0 and i >= (1 << (lvl - 1))
            f.raw(f'<circle class="fb {"iris" if comb else ""}" cx="{X}" cy="{Y}" r="{7 if comb else 4}"/>')
        f.text(x0 - 26, y0 + lvl * dy + 4, ['g,p', 'd=1', 'd=2', 'd=4'][lvl], anchor='end', cls='ft t')
    for i in range(8): f.text(x0 + (7 - i) * dx, y0 + 3 * dy + 26, f'c{i+1}', cls='ft t')
    f.text(x0 + 3.5 * dx, 300, '● = (G,P)ᵢ ∘ (G,P)ᵢ₋d : G = Gᵢ + Pᵢ·Gⱼ, P = Pᵢ·Pⱼ', cls='ft s')
    return f.svg()

def adderbars():
    d = _j('vol0_ppa.json')
    f = Fig('abar', 980, 300, 'Measured with Yosys (generic gates, structure kept as written; tools/vol0/adder_ppa.sh). Depth is the longest path in gates. Ripple carry depth doubles with width; Kogge-Stone grows by about two levels per doubling but costs about 3.5× the gates at 64 bits. Lookahead with 4-bit groups sits in between.')
    widths = [8, 16, 32, 64]; kinds = [('v0_rca', 'ripple', 'wave3'), ('v0_cla', 'lookahead', 'wave2'), ('v0_ks', 'Kogge-Stone', 'wave')]
    p = Plot(f, 80, 24, 380, 220, (0, 3), (0, 140), 'width (bits)', 'depth (gates)', yticks=(0, 35, 70, 105, 140))
    for k, (m, n, c) in enumerate(kinds):
        pts = [(i, d[f'{m}_{w}']['depth']) for i, w in enumerate(widths)]
        p.line(pts, cls=c)
        p.mark(3, pts[-1][1], f'{n} {pts[-1][1]}', cls=['r', 'c2', 'c'][k], dx=8, dy=4)
    for i, w in enumerate(widths): f.text(p.X(i), 264, str(w), cls='ft t')
    q = Plot(f, 580, 24, 300, 220, (0, 3), (0, 1200), 'width (bits)', 'gates', yticks=(0, 300, 600, 900, 1200))
    for k, (m, n, c) in enumerate(kinds):
        pts = [(i, d[f'{m}_{w}']['gates']) for i, w in enumerate(widths)]
        q.line(pts, cls=c); q.mark(3, pts[-1][1], f'{pts[-1][1]}', cls=['r', 'c2', 'c'][k], dx=8, dy=4)
    for i, w in enumerate(widths): f.text(q.X(i), 264, str(w), cls='ft t')
    return f.svg()

# ---------------------------------------------------------------- 7. latches, flops, timing
def latchff():
    f = Fig('lff', 980, 300, 'A D latch is transparent while the clock is high: Q follows D, glitches included. A D flip-flop samples D only at the rising edge and holds it for a whole period. Every synchronous design is built from flip-flops so that each signal has exactly one clock period to settle.')
    x0, w = 140, 760
    rows = [('clk', None), ('D', None), ('Q latch', None), ('Q flop', None)]
    clk_edges = [x0 + 80 + k * 160 for k in range(5)]
    def trace(y, pts, cls='wave'):
        f.raw('<polyline class="fw ' + cls + '" points="' + ' '.join(f'{x},{y - 22 * v}' for x, v in pts) + '"/>')
    for i, (n, _) in enumerate(rows): f.text(x0 - 16, 60 + i * 60, n, anchor='end', cls='ft b')
    ck = [(x0, 0)]
    for e in clk_edges: ck += [(e, 0), (e, 1), (e + 80, 1), (e + 80, 0)]
    ck.append((x0 + w, 0)); trace(64, ck, 'wave2')
    dch = [x0 + 40, x0 + 260, x0 + 285, x0 + 360, x0 + 450, x0 + 560, x0 + 575]
    D = [(x0, 0)]; v = 0
    for x in dch: D += [(x, v), (x, 1 - v)]; v = 1 - v
    D.append((x0 + w, v)); trace(124, D)
    def val_at(x):
        v = 0
        for c in dch:
            if c <= x: v = 1 - v
        return v
    # latch: transparent when clk high
    L = [(x0, 0)]; q = 0
    for x in range(x0, x0 + w, 2):
        high = any(e <= x < e + 80 for e in clk_edges)
        nq = val_at(x) if high else q
        if nq != q: L += [(x, q), (x, nq)]; q = nq
    L.append((x0 + w, q)); trace(184, L, 'wave3')
    F = [(x0, 0)]; q = 0
    for e in clk_edges:
        nq = val_at(e - 1)
        if nq != q: F += [(e + 6, q), (e + 6, nq)]; q = nq
    F.append((x0 + w, q)); trace(244, F)
    for e in clk_edges: f.raw(f'<line class="grid" x1="{e}" y1="30" x2="{e}" y2="260"/>')
    f.text(x0 + 300, 290, 'D glitches while the clock is high: the latch passes the glitch to Q, the flop never sees it', cls='ft l')
    return f.svg()

def setuphold():
    f = Fig('sh', 980, 300, 'Setup and hold. D must be stable from tsu before the clock edge until th after it. Inside that window the flip-flop may go metastable: its output hovers between 0 and 1 for an unbounded time. A two-flop synchronizer gives it one full clock period to resolve.')
    e = 400
    f.raw(f'<polyline class="fw wave2" points="80,90 {e},90 {e},40 {e+200},40 {e+200},90 900,90"/>'); f.text(60, 70, 'clk', anchor='end', cls='ft b')
    f.raw(f'<rect class="fill3" x="{e-90}" y="120" width="130" height="50"/>')
    f.raw(f'<polyline class="fw wave" points="80,170 250,170 270,120 900,120"/>'); f.text(60, 150, 'D', anchor='end', cls='ft b')
    f.wire([(e - 90, 190), (e, 190)], cls='acc'); f.text(e - 45, 206, 'tsu', cls='ft c')
    f.wire([(e, 190), (e + 40, 190)], cls='acc'); f.text(e + 20, 206, 'th', cls='ft c')
    f.wire([(e, 222), (e + 70, 222)], cls='acc'); f.text(e + 35, 238, 'tcq', cls='ft c')
    f.raw(f'<polyline class="fw wave" points="80,280 {e+70},280 {e+90},250 900,250"/>'); f.text(60, 268, 'Q', anchor='end', cls='ft b')
    f.text(e - 25, 112, 'keep-out window', cls='ft r')
    x = 600
    f.text(x, 150, 'MTBF = e^(t_r/τ) / (T0 · f_clk · f_data)', anchor='start', cls='ft m')
    f.text(x, 176, 't_r: time allowed to resolve', anchor='start', cls='ft s')
    f.text(x, 196, 'τ: flop regeneration time constant', anchor='start', cls='ft s')
    f.text(x, 216, 'one extra flop adds a full period to t_r:', anchor='start', cls='ft s')
    f.text(x, 236, 'MTBF goes from seconds to centuries', anchor='start', cls='ft s')
    return f.svg()

def stapath():
    f = Fig('sta', 980, 290, 'A register-to-register timing path. Setup: the data launched at one edge must arrive tsu before the next edge. Hold: it must not arrive so early that it corrupts the value the capture flop is still sampling. Clock skew helps one check and hurts the other.')
    f.box(60, 90, 90, 90, 'FF1', 'launch', cls='iris'); f.box(330, 70, 260, 130, 'combinational logic', 'tlogic (min / max)', cls='blue')
    f.box(780, 90, 90, 90, 'FF2', 'capture', cls='iris')
    f.wire([(150, 135), (330, 135)]); f.wire([(590, 135), (780, 135)])
    f.wire([(20, 250), (105, 250), (105, 180)]); f.wire([(105, 250), (700, 250), (825, 250), (825, 180)])
    f.box(640, 236, 50, 28, 'Δskew', cls='ghost'); f.text(20, 244, 'clk', anchor='start', cls='ft b')
    f.text(240, 126, 'tcq', cls='ft c'); f.text(680, 126, '→ D', cls='ft c')
    f.text(490, 30, 'setup:  T ≥ tcq + tlogic,max + tsu − skew', cls='ft m')
    f.text(490, 54, 'hold:   tcq + tlogic,min ≥ th + skew', cls='ft m')
    f.text(490, 230, 'slack = required − arrival; negative = violation', cls='ft l')
    return f.svg()

# ---------------------------------------------------------------- 8. FSM
def fsm1011():
    f = Fig('fsm', 980, 300, 'The Moore FSM that detects 1011 (overlapping), as implemented in rtl/vol0/v0_blocks.sv. Each state names the longest suffix of the input that is also a prefix of 1011. The output is 1 only in S1011, so it depends on the state alone.')
    st = [('S0', 90), ('S1', 260), ('S10', 430), ('S101', 600), ('S1011', 790)]
    y = 150
    for i, (n, x) in enumerate(st): circle(f, x, y, 40, n, 'ok' if n == 'S1011' else '', sub='y=1' if n == 'S1011' else 'y=0')
    arc(f, 130, 140, 220, 140, 20, label='1')
    arc(f, 300, 140, 390, 140, 20, label='0')
    arc(f, 470, 140, 560, 140, 20, label='1')
    arc(f, 640, 140, 750, 140, 20, label='1')
    loop(f, 90, y, 40, '0', up=False); loop(f, 260, y, 40, '1', up=True)
    arc(f, 400, 182, 120, 182, -60, label='0')
    arc(f, 575, 185, 455, 185, -26, label='0')
    arc(f, 765, 185, 300, 186, -95, label='1')
    arc(f, 780, 110, 450, 112, 70, label='0')
    f.text(90, 40, 'reset', cls='ft c'); f.wire([(90, 46), (90, 108)])
    return f.svg()

# ---------------------------------------------------------------- 9. memories
def sram6t():
    f = Fig('sram', 980, 320, 'Left: the 6-transistor SRAM cell, two cross-coupled inverters that hold a bit, and two access transistors that connect it to the bit lines when the word line is high. Right: the memory hierarchy, from flip-flops to flash, with typical size and access time.')
    def inv_sym(x, y, right=True):
        if right: f.raw(f'<polygon class="fb iris" points="{x},{y-22} {x+40},{y} {x},{y+22}"/><circle class="fb" cx="{x+45}" cy="{y}" r="5"/>')
        else: f.raw(f'<polygon class="fb iris" points="{x},{y-22} {x-40},{y} {x},{y+22}"/><circle class="fb" cx="{x-45}" cy="{y}" r="5"/>')
    inv_sym(200, 110, True); inv_sym(290, 210, False)
    # Q node left, QB node right
    f.wire([(250, 110), (320, 110), (320, 210), (290, 210)], arrow=False); f.wire([(240, 210), (170, 210), (170, 110), (200, 110)], arrow=False)
    f.dot(170, 160); f.dot(320, 160); f.text(180, 146, 'Q', anchor='start', cls='ft b'); f.text(310, 146, 'QB', anchor='end', cls='ft b')
    # access transistors (drawn as switches) to the bit lines
    f.wire([(60, 160), (100, 160)], arrow=False); f.box(100, 146, 40, 28, 'M5', cls='n'); f.wire([(140, 160), (170, 160)], arrow=False)
    f.wire([(320, 160), (350, 160)], arrow=False); f.box(350, 146, 40, 28, 'M6', cls='n'); f.wire([(390, 160), (430, 160)], arrow=False)
    f.wire([(60, 30), (60, 290)], arrow=False, cls='bus'); f.text(60, 308, 'BL', cls='ft b')
    f.wire([(430, 30), (430, 290)], arrow=False, cls='bus'); f.text(430, 308, 'BLB', cls='ft b')
    f.wire([(30, 272), (460, 272)], arrow=False, cls='acc'); f.text(245, 292, 'word line WL (gates of M5, M6)', cls='ft c')
    f.wire([(120, 270), (120, 174)], arrow=False, cls='thin dash'); f.wire([(370, 270), (370, 174)], arrow=False, cls='thin dash')
    f.text(245, 40, 'two cross-coupled inverters (4 transistors)', cls='ft s'); f.text(245, 56, 'hold Q and QB = NOT Q', cls='ft s')
    f.text(245, 240, 'read: precharge BL and BLB, raise WL;', cls='ft t'); f.text(245, 256, 'a sense amp sees which line drops', cls='ft t')
    # hierarchy pyramid
    levels = [('registers / flops', '~1 KB', '< 1 clock', 'iris'), ('SRAM: L1 cache', '32-64 KB', '1-4 clocks', 'blue'),
              ('SRAM: L2/L3', '1-32 MB', '10-40 clocks', 'blue'), ('DRAM (1T1C)', 'GB', '~60-100 ns', 'ok'), ('flash (floating gate)', 'GB-TB', '25-100 µs read', 'ox')]
    for i, (a, b, c, cls) in enumerate(levels):
        w = 160 + i * 70; x = 740 - w / 2; y = 30 + i * 54
        f.box(x, y, w, 46, a, f'{b} · {c}', cls=cls)
    f.text(740, 310, 'faster, smaller, costlier per bit ↑     slower, bigger, cheaper ↓', cls='ft l')
    return f.svg()

def asyncfifo():
    f = Fig('afifo', 980, 300, 'An asynchronous FIFO (rtl/vol0/v0_fifo.sv). The memory is written in the write clock domain and read in the read clock domain. Pointers cross between domains only in Gray code, through two-flop synchronizers, so a pointer caught mid-change is off by at most one: the FIFO looks fuller or emptier than it is, never wrong.')
    f.raw('<rect class="fill" x="20" y="20" width="300" height="260" rx="10"/>'); f.text(170, 40, 'write clock domain', cls='ft c')
    f.raw('<rect class="fill2" x="660" y="20" width="300" height="260" rx="10"/>'); f.text(810, 40, 'read clock domain', cls='ft c2')
    f.box(390, 90, 200, 110, 'dual-port memory', 'DEPTH × W', cls='iris')
    f.box(60, 80, 220, 50, 'write pointer', 'binary + Gray'); f.box(700, 80, 220, 50, 'read pointer', 'binary + Gray')
    f.box(60, 200, 220, 50, 'full = (wptr_gray ==', 'rptr_sync with top 2 bits flipped)', cls='hot')
    f.box(700, 200, 220, 50, 'empty = (rptr_gray ==', 'wptr_sync)', cls='hot')
    f.wire([(280, 105), (390, 120)]); f.wire([(590, 120), (700, 105)])
    f.box(400, 220, 80, 40, '2 flops', cls='ox'); f.box(500, 220, 80, 40, '2 flops', cls='ox')
    f.wire([(810, 130), (810, 170), (450, 170), (450, 220)], cls='fwd2'); f.wire([(450, 260), (450, 275), (170, 275), (170, 250)], cls='fwd2')
    f.wire([(170, 130), (170, 160), (540, 160), (540, 220)], cls='fwd'); f.wire([(540, 260), (540, 285), (810, 285), (810, 250)], cls='fwd')
    f.text(330, 156, 'wptr (Gray)', cls='ft c'); f.text(650, 166, 'rptr (Gray)', cls='ft c2')
    return f.svg()

# ---------------------------------------------------------------- 10. the chip flow
def chipflow():
    f = Fig('flow', 1000, 400, 'The chip flow end to end. Every arrow is a hand-off with a check; the loops back are where most of the schedule goes. Open-source tools in italics (Yosys, OpenROAD, Magic, KLayout, Netgen); commercial equivalents in plain text.')
    steps = [
        ('Spec', 'features, PPA targets', ''), ('Architecture', 'blocks, interfaces, models', ''),
        ('RTL', 'SystemVerilog', 'Verilator, VCS, Xcelium'), ('Verification', 'sim, formal, coverage', 'UVM, JasperGold, SymbiYosys'),
        ('Synthesis', 'RTL → gates + SDC', 'Genus, DC · Yosys'), ('DFT', 'scan, ATPG, MBIST', 'Modus, TestMAX'),
        ('Floorplan', 'die, macros, power grid', 'Innovus, ICC2 · OpenROAD'), ('Place', 'cells into rows', ''),
        ('CTS', 'clock tree', ''), ('Route', 'wires on metal', ''),
        ('Sign-off', 'STA, DRC, LVS, IR, EM', 'PrimeTime, Calibre · OpenSTA'), ('Tape-out', 'GDSII to the foundry', ''),
        ('Fab', 'wafers, 8-14 weeks', ''), ('Package, test', 'probe, ATE, binning', ''), ('Bring-up', 'boot, debug, characterise', '')]
    for i, (a, b, c) in enumerate(steps):
        r, k = divmod(i, 5)
        x = 20 + k * 196 if r % 2 == 0 else 20 + (4 - k) * 196
        y = 30 + r * 120
        cls = 'iris' if i < 4 else 'blue' if i < 11 else 'ok'
        f.box(x, y, 170, 58, a, b, cls=cls)
        if c: f.text(x + 85, y + 76, c if len(c) < 34 else c[:32] + '…', cls='ft t')
        if i < len(steps) - 1:
            if k < 4:
                if r % 2 == 0: f.wire([(x + 170, y + 29), (x + 196, y + 29)])
                else: f.wire([(x, y + 29), (x - 26, y + 29)])
            else:
                f.wire([(x + 85, y + 58), (x + 85, y + 120)]) if False else f.wire([(x + 85, y + 86), (x + 85, y + 120)])
    f.wire([(497, 30), (497, 14), (300, 14), (300, 30)], cls='red'); f.text(400, 10, 'bugs found → back to RTL', cls='ft r')
    f.text(500, 392, 'front end (purple) · back end / physical design (blue) · manufacturing (green)', cls='ft l')
    return f.svg()

# ---------------------------------------------------------------- 11. Atlas-8
def atlas8():
    f = Fig('a8', 980, 320, 'Atlas-8 (rtl/vol0/v0_atlas8.sv): one memory for program and data, a program counter, an instruction register, one accumulator, an adder/subtractor, and a two-state control FSM. Every stored-program computer, including the RISC-V cores of Volumes 1-6, is this picture with more registers and more states.')
    f.box(40, 120, 90, 60, 'PC', '5 bits', cls='iris'); f.box(220, 60, 170, 200, 'Memory', '32 × 8 bits', cls='ox')
    f.box(480, 60, 110, 60, 'IR', 'op | addr', cls='iris'); f.box(480, 200, 110, 70, 'ACC', '8 bits', cls='iris')
    f.box(670, 180, 110, 110, 'ADD / SUB', '+ carry', cls='blue')
    f.box(760, 40, 200, 100, 'Control FSM', 'FETCH → EXEC', cls='ok')
    f.wire([(130, 150), (220, 150)]); f.text(175, 142, 'address', cls='ft t')
    f.wire([(390, 90), (480, 90)]); f.text(435, 82, 'instruction', cls='ft t')
    f.wire([(535, 120), (535, 160), (310, 160)], cls='acc'); f.text(450, 176, 'operand address', cls='ft c')
    f.wire([(390, 230), (670, 230)]); f.text(620, 222, 'M[a]', cls='ft t')
    f.wire([(590, 245), (670, 245)]); f.wire([(780, 235), (820, 235), (820, 300), (535, 300), (535, 270)])
    f.wire([(480, 250), (430, 250), (430, 300), (300, 300), (300, 260)], cls='fwd2'); f.text(365, 314, 'STA', cls='ft c2')
    f.wire([(590, 90), (760, 90)]); f.text(675, 82, 'op', cls='ft t')
    f.wire([(860, 140), (860, 170)], cls='thin'); f.text(860, 186, 'controls every register', cls='ft s')
    f.wire([(130, 130), (160, 130), (160, 40), (550, 40), (550, 60)], arrow=False, cls='thin dash'); f.text(300, 34, 'JMP / JZ load PC from IR.addr', cls='ft s')
    return f.svg()

FIGS.update({'v0ladder': v0ladder, 'mosxs': mosxs, 'idvd': idvd, 'cmosinv': cmosinv, 'invwave': invwave, 'nandnor': nandnor,
             'vddscan': vddscan, 'fabflow': fabflow, 'kmap': kmap, 'adders': adders, 'adderbars': adderbars, 'latchff': latchff,
             'setuphold': setuphold, 'stapath': stapath, 'fsm1011': fsm1011, 'sram6t': sram6t, 'asyncfifo': asyncfifo,
             'chipflow': chipflow, 'atlas8': atlas8})
