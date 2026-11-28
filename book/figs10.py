"""figs10.py : Volume 10 figures (high-speed interfaces). Plots read book/data/vol10.json."""
import json, pathlib
from figs import Fig, FIGS
from figs0 import Plot

DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(): return json.loads((DATA / "vol10.json").read_text())

def chanloss():
    d = _j(); n, p = d['nrz'], d['pam4']
    f = Fig('v10ch', 900, 290, f'The channel: loss grows with √f (skin effect) and f (dielectric). At 56 Gb/s, NRZ must survive the loss at 28 GHz ({n["loss_db"]} dB); PAM4 sends 2 bits per symbol at half the baud rate and sees only {p["loss_db"]} dB at 14 GHz, at the cost of three times smaller level spacing (about 9.5 dB of SNR).')
    pp = Plot(f, 80, 20, 560, 220, (0, 40), (-35, 0), 'frequency (GHz)', 'insertion loss (dB)', xticks=(0, 7, 14, 21, 28, 35), yticks=(-30, -20, -10, 0))
    pp.line(d['channel'], cls='wave')
    pp.mark(28, -n['loss_db'], f'NRZ Nyquist {-n["loss_db"]} dB', dx=6, dy=-8, cls='r')
    pp.mark(14, -p['loss_db'], f'PAM4 Nyquist {-p["loss_db"]} dB', dx=6, dy=-8, cls='c2')
    return f.svg()

def eyes():
    d = _j()
    f = Fig('v10eye', 1000, 300, f'Simulated eye diagrams at 56 Gb/s (120 overlaid 2-UI traces each). Left: NRZ without equalisation, closed by inter-symbol interference. Middle: NRZ with a 3-tap transmit FFE ({d["nrz"]["ffe"]}): open. Right: PAM4 with FFE: three smaller eyes.')
    panels = [('NRZ, no equaliser', d['nrz']['eyes']['none'], 'wave3'), ('NRZ, 3-tap FFE', d['nrz']['eyes']['ffe'], 'wave'), ('PAM4, 3-tap FFE', d['pam4']['eyes']['ffe'], 'wave2')]
    for k, (title, tr, cls) in enumerate(panels):
        lim = max(abs(v) for t in tr for v in t) * 1.05
        p = Plot(f, 50 + k * 320, 20, 270, 220, (0, len(tr[0]) - 1), (-lim, lim), title, '', xticks=(), yticks=())
        for t in tr: p.line([(i, v) for i, v in enumerate(t)], cls=cls + ' thin')
    return f.svg()

def eyebars():
    d = _j()
    f = Fig('v10bar', 900, 280, f'Worst-case inner eye height (peak-distortion analysis) and BER with the same noise (σ = {d["noise_sigma"]} of full swing), 200,000 symbols each. Both formats are unusable without equalisation; FFE opens them, and a 1-tap DFE adds a little more by cancelling the first post-cursor exactly.')
    rows = [('NRZ', d['nrz']), ('PAM4', d['pam4'])]
    x0 = 60
    for i, (nm, r) in enumerate(rows):
        for j, (lab, key, bkey) in enumerate((('none', 'eye_raw', 'ber_none'), ('FFE', 'eye_ffe', 'ber_ffe'), ('FFE+DFE', 'eye_dfe', 'ber_dfe'))):
            x = x0 + i * 420 + j * 120; v = r[key]
            h = abs(v) * 250; y = 120 - (h if v > 0 else 0)
            f.raw(f'<rect class="fb {"ok" if v > 0 else "hot"}" x="{x}" y="{y:.0f}" width="80" height="{h:.0f}"/>')
            f.text(x + 40, 120 + (h + 14 if v < 0 else -h - 6), f'{v:+.3f}', cls='ft t')
            f.text(x + 40, 254, lab, cls='ft s'); f.text(x + 40, 270, f'BER {r[bkey]:.0e}', cls='ft t')
        f.text(x0 + i * 420 + 180, 20, nm, cls='ft b')
    f.raw('<line class="grid" x1="40" y1="120" x2="880" y2="120"/>')
    return f.svg()

FIGS.update({'chanloss': chanloss, 'eyes': eyes, 'eyebars': eyebars})
