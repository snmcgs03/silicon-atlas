"""figs11.py : Volume 11 figures (low power, security, safety). Plots read book/data/vol11.json."""
import json, math, pathlib
from figs import Fig, FIGS
from figs0 import Plot

DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(): return json.loads((DATA / "vol11.json").read_text())

def cpafig():
    d = _j(); k = d['key']
    f = Fig('v11cpa', 1000, 300, f'Correlation power analysis on simulated AES-128 first-round traces (leakage = Hamming weight of the S-box output + Gaussian noise σ = 2). Left: 5,000 traces of an unprotected implementation; the right key guess 0x{k:02X} correlates at {d["peak_plain"]}, the best wrong guess at {d["next_plain"]}. Right: 50,000 traces of a first-order masked implementation; no guess stands out (right key ranks {d["rank_masked"]} of 256).')
    for i, (title, c, cls) in enumerate((('unprotected, 5,000 traces', d['corr_plain'], 'wave'), ('masked, 50,000 traces', d['corr_masked'], 'wave3'))):
        lim = 0.65 if i == 0 else 0.02
        p = Plot(f, 70 + i * 480, 20, 400, 220, (0, 255), (-lim, lim), 'key guess  (' + title + ')', 'correlation' if i == 0 else '', xticks=(0, 64, 128, 192, 255), yticks=(-lim, 0, lim))
        p.line([(g, v) for g, v in enumerate(c)], cls=cls + ' thin')
        p.mark(k, c[k], f'0x{k:02X}', dx=8, dy=-6, cls='r')
    return f.svg()

def cpatraces():
    d = _j(); r = d['cpa']
    f = Fig('v11tr', 900, 290, 'Traces an attacker needs before the right key byte ranks first (median of 10 attacks), against noise. Signal-to-noise ratio = variance of the leakage (2 bit²) over σ²; the count grows roughly as 1/SNR. Noise alone is a weak defence: σ = 8 still falls to a few hundred traces.')
    p = Plot(f, 80, 20, 520, 220, (0, 4.5), (0, 3), 'log₂(noise σ / 0.5)', 'log₁₀ traces', xticks=(0, 1, 2, 3, 4), yticks=(0, 1, 2, 3))
    pts = [(math.log2(x['sigma'] / 0.5), math.log10(x['traces'])) for x in r]
    p.line(pts, cls='wave')
    for (x, y), row in zip(pts, r): p.mark(x, y, f"σ {row['sigma']}: {row['traces']}", dx=6, dy=14)
    return f.svg()

def dvfsfig():
    d = _j(); r = d['dvfs']
    f = Fig('v11dvfs', 900, 290, 'Voltage scaling under the alpha-power law (Vt 0.35 V, α 1.3), normalised to 1.0 V. Frequency falls slower than voltage, so dynamic power (CV²f) falls fast and energy per operation (CV²) falls as V². Running at 0.6 V takes 2.1× longer but uses 36 % of the energy.')
    p = Plot(f, 80, 20, 520, 220, (0.6, 1.1), (0, 1.4), 'supply (V)', 'relative to 1.0 V', xticks=(0.6, 0.7, 0.8, 0.9, 1.0, 1.1), yticks=(0, 0.5, 1.0))
    p.line([(x['v'], x['f']) for x in r], cls='wave'); p.line([(x['v'], x['p']) for x in r], cls='wave3'); p.line([(x['v'], x['e']) for x in r], cls='wave2')
    f.text(640, 60, 'frequency (blue)', anchor='start', cls='ft c'); f.text(640, 80, 'power CV²f (red)', anchor='start', cls='ft r'); f.text(640, 100, 'energy per op CV² (green)', anchor='start', cls='ft c2')
    return f.svg()

def pmuwave():
    f = Fig('v11pmu', 1000, 300, 'The power-down and power-up order that sec_pmu enforces and UPF describes. Isolation clamps the domain outputs before anything else; state is saved; the switches open and the controller waits for the acknowledge. Waking reverses it, but the domain stays in reset and isolated until the supply is back.')
    states = ['ON', 'ISO', 'SAVE', 'OFF_REQ', 'OFF', 'ON_REQ', 'RESTORE', 'UNISO', 'ON']
    w = [60, 70, 70, 110, 120, 110, 80, 70, 60]
    sig = {'iso_en': [0, 1, 1, 1, 1, 1, 1, 0, 0], 'save': [0, 0, 1, 0, 0, 0, 0, 0, 0], 'pwr_en': [1, 1, 1, 0, 0, 1, 1, 1, 1],
           'supply': [1, 1, 1, .5, 0, .5, 1, 1, 1], 'dom_rst_n': [1, 1, 1, 0, 0, 0, 1, 1, 1], 'restore': [0, 0, 0, 0, 0, 0, 1, 0, 0]}
    x0 = 140; xs = [x0]
    for v in w: xs.append(xs[-1] + v)
    for i, s in enumerate(states):
        f.raw(f'<rect class="fb" x="{xs[i]}" y="14" width="{w[i]}" height="22"/>'); f.text(xs[i] + w[i] / 2, 30, s, cls='ft t')
    for r, (nm, v) in enumerate(sig.items()):
        y = 66 + r * 36; f.text(x0 - 10, y + 4, nm, anchor='end', cls='ft s')
        pts = []
        for i, b in enumerate(v):
            yy = y + 10 - b * 20
            if b == .5:   # ramp
                pts += [(xs[i], y + 10 - v[i - 1] * 20), (xs[i + 1], y + 10 - v[i + 1] * 20)]
            else: pts += [(xs[i], yy), (xs[i + 1], yy)]
        f.raw('<polyline class="fw wave" points="' + ' '.join(f'{a:.0f},{b:.0f}' for a, b in pts) + '"/>')
    for x in xs: f.raw(f'<line class="grid" x1="{x}" y1="40" x2="{x}" y2="280"/>')
    return f.svg()

FIGS.update({'cpafig': cpafig, 'cpatraces': cpatraces, 'dvfsfig': dvfsfig, 'pmuwave': pmuwave})
