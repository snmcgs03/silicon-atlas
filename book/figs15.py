"""figs15.py : Volume 15 figures (emerging hardware). Plots read book/data/vol15.json."""
import json, math, pathlib
from figs import Fig, FIGS
from figs0 import Plot

DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(): return json.loads((DATA / "vol15.json").read_text())

def aimcfig():
    d = _j()['aimc']
    f = Fig('v15aimc', 1000, 300, f'The Volume 8 digits network computed on simulated crossbars (digital accuracy {d["digital"]}). Left: accuracy against device programming variation; it holds to about 20 % because ReLU networks tolerate small errors. Right: against conductance levels per device (blue) and ADC bits (red): two-level devices fail, 8 levels or a 5-bit ADC are enough here.')
    p = Plot(f, 70, 20, 380, 220, (0, 0.5), (0, 1), 'device variation σ (fraction)', 'test accuracy', xticks=(0, 0.1, 0.2, 0.3, 0.4, 0.5), yticks=(0, 0.25, 0.5, 0.75, 1))
    p.line([(r['s'], r['acc']) for r in d['sigma']], cls='wave')
    for r in d['sigma']: p.mark(r['s'], r['acc'], '')
    q = Plot(f, 570, 20, 380, 220, (1, 8), (0, 1), 'levels per device (log₂) / ADC bits', '', xticks=(1, 2, 3, 4, 5, 6, 7, 8), yticks=(0, 0.25, 0.5, 0.75, 1))
    q.line([(math.log2(r['n']), r['acc']) for r in d['levels']], cls='wave'); q.line([(r['bits'], r['acc']) for r in d['adc']], cls='wave3')
    for r in d['levels']: q.mark(math.log2(r['n']), r['acc'], '')
    for r in d['adc']: q.mark(r['bits'], r['acc'], '')
    return f.svg()

def mzifig():
    d = _j()['photonic']['rows']
    f = Fig('v15mzi', 900, 290, 'Fidelity of a programmed MZI mesh against random phase error, for 4, 8 and 16 modes (n(n−1)/2 = 6, 28 and 120 interferometers). Errors accumulate with the number of interferometers on each path, so larger meshes need tighter phase control or calibration.')
    p = Plot(f, 80, 20, 520, 220, (0, 0.1), (0.75, 1), 'phase error σ (rad)', 'fidelity', xticks=(0, 0.025, 0.05, 0.075, 0.1), yticks=(0.75, 0.8, 0.85, 0.9, 0.95, 1))
    cls = ['wave', 'wave2', 'wave3']
    for k, r in enumerate(d):
        pts = [(0, 1.0)] + [(int(e[1:]) / 1000, v) for e, v in r['fid'].items()]
        p.line(pts, cls=cls[k]); p.mark(pts[-1][0], pts[-1][1], f"{r['n']} modes: {pts[-1][1]}", dx=-8, dy=-6, anchor='end')
    return f.svg()

def rabifig():
    d = _j()['qubit']
    f = Fig('v15rabi', 900, 290, f'Rabi oscillation of a simulated transmon: population of |1⟩ after a 20 ns Gaussian pulse against its amplitude (1 = a π pulse). The third level makes the transmon imperfect: a plain 10 ns π pulse leaks {d["T10"]["plain_leak"]:.0e} of the population to |2⟩; adding the DRAG quadrature cuts that to {d["T10"]["drag_leak"]:.0e}.')
    p = Plot(f, 80, 20, 520, 220, (0, 2), (0, 1), 'pulse amplitude (π units)', 'P(|1⟩)', xticks=(0, 0.5, 1, 1.5, 2), yticks=(0, 0.5, 1))
    p.line([(r['amp'], r['p1']) for r in d['rabi']], cls='wave')
    for r in d['rabi'][::2]: p.mark(r['amp'], r['p1'], '')
    return f.svg()

def liffig():
    d = _j()['lif']
    f = Fig('v15lif', 900, 290, 'A leaky integrate-and-fire neuron (τ = 20 ms, R = 10 MΩ, threshold 15 mV, 2 ms refractory): firing rate against input current, simulated (dots) and from the closed form 1 / (t_ref + τ ln(RI / (RI − V_th))) (line). Information is carried in spike timing and rate; energy is spent only on spikes.')
    p = Plot(f, 80, 20, 520, 220, (2, 7), (0, 150), 'input current (nA)', 'firing rate (Hz)', xticks=(2, 3, 4, 5, 6, 7), yticks=(0, 50, 100, 150))
    p.line([(r['I_nA'], r['theory']) for r in d], cls='wave')
    for r in d: p.mark(r['I_nA'], r['sim'], '')
    return f.svg()

FIGS.update({'aimcfig': aimcfig, 'mzifig': mzifig, 'rabifig': rabifig, 'liffig': liffig})
