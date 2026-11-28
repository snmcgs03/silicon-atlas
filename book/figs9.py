"""figs9.py : Volume 9 figures (analog, mixed-signal, clocks). Plots read book/data/vol9.json."""
import json, math, pathlib
from figs import Fig, FIGS
from figs0 import Plot

DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(): return json.loads((DATA / "vol9.json").read_text())

def otabode():
    d = _j()['ota']
    f = Fig('bode', 940, 300, f'Measured open-loop response of the five-transistor OTA driving 1 pF (ngspice). DC gain {d["gain_db"]} dB (about gm·ro/2 of one transistor pair), one dominant pole at the output at {d["f3db_khz"]} kHz, unity-gain bandwidth {d["ugb_mhz"]} MHz, phase margin {d["phase_margin_deg"]}°. Gain × bandwidth stays constant: GBW = gm / (2π C_L).')
    p = Plot(f, 80, 20, 600, 230, (0, 10), (-40, 40), 'frequency (Hz, log)', 'gain (dB)', xticks=(), yticks=(-40, -20, 0, 20, 40))
    for e in range(0, 11, 2): f.raw(f'<text class="ft t" x="{p.X(e):.0f}" y="266" text-anchor="middle">1e{e}</text>')
    p.line([(x, max(y, -40)) for x, y in d['bode']], cls='wave')
    p.mark(math.log10(d['ugb_mhz'] * 1e6), 0, f'UGB {d["ugb_mhz"]} MHz', dx=8, dy=-8)
    p.mark(math.log10(d['f3db_khz'] * 1e3), d['gain_db'] - 3, f'−3 dB at {d["f3db_khz"]} kHz', dx=8, dy=-8)
    f.text(720, 70, 'M1/M2: input pair', anchor='start', cls='ft s'); f.text(720, 90, 'M3/M4: mirror load', anchor='start', cls='ft s')
    f.text(720, 110, 'M5: tail current', anchor='start', cls='ft s'); f.text(720, 140, 'slope −20 dB/decade', anchor='start', cls='ft c')
    return f.svg()

def bandgapfig():
    d = _j()['bandgap']
    f = Fig('bg', 900, 290, f'Measured bandgap output from −40 °C to 125 °C after trimming R2 to {d["r2_kohm"]} kΩ: {d["vref_v"]} V, {d["span_mv"]} mV of variation, {d["ppm_per_c"]} ppm/°C. A diode voltage falling about 2 mV/°C is cancelled by a PTAT term VT·ln 8 · R2/R1 rising at the same rate; the residue is the bowed curve.')
    c = d['curve']; lo = min(v for _, v in c); hi = max(v for _, v in c)
    p = Plot(f, 90, 20, 560, 220, (-40, 125), (lo - 0.002, hi + 0.002), 'temperature (°C)', 'Vref (V)', xticks=(-40, 0, 25, 50, 85, 125), yticks=(round(lo, 3), round((lo + hi) / 2, 3), round(hi, 3)))
    p.line(c, cls='wave')
    return f.svg()

def ldofig():
    d = _j()['ldo']
    f = Fig('ldo', 900, 290, f'Measured LDO response to a 0.1 mA → 10 mA → 0.1 mA load step (1 nF output capacitor). The output dips {d["droop_mv"]} mV until the error amplifier turns the pass transistor further on, and settles {d["load_reg_mv"]} mV lower (load regulation, set by the loop gain).')
    w = d['wave']; lo = min(v for _, v in w); hi = max(v for _, v in w)
    p = Plot(f, 90, 20, 560, 220, (0, 5), (lo - 0.003, hi + 0.003), 'time (µs)', 'Vout (V)', xticks=(0, 1, 2, 3, 4, 5), yticks=(round(lo, 3), round(hi, 3)))
    p.line(w, cls='wave')
    f.text(p.X(1) + 6, 40, '10 mA on', anchor='start', cls='ft r'); f.text(p.X(3) + 6, 40, 'off', anchor='start', cls='ft c2')
    return f.svg()

def sarfig():
    d = _j()['sar']
    f = Fig('sar', 980, 300, f'Code-density test of a {d["bits"]}-bit SAR ADC whose unit capacitors mismatch by {d["cap_sigma_pct"]} % (1σ). DNL (step width error) and INL (accumulated error) stay within ±{max(d["dnl_max"], d["inl_max"])} LSB with no missing codes; the worst step is at code {d["worst_code"]}, where the banks switching in and out happen to carry the largest net mismatch. Larger mismatch or more bits would produce missing codes, which is why high-resolution SARs calibrate their capacitor weights.')
    m = max(d['dnl_max'], d['inl_max']); lim = math.ceil(m * 10 + 0.5) / 10
    n = len(d['dnl'])
    p = Plot(f, 80, 20, 380, 220, (0, n), (-lim, lim), 'output code', 'DNL (LSB)', xticks=(0, 256, 512, 768, 1024), yticks=(-lim, 0, lim))
    p.line([(i, v) for i, v in enumerate(d['dnl'])], cls='wave')
    q = Plot(f, 560, 20, 380, 220, (0, len(d['inl'])), (-lim, lim), 'output code / 2', 'INL (LSB)', xticks=(), yticks=(-lim, 0, lim))
    q.line([(i, v) for i, v in enumerate(d['inl'])], cls='wave2')
    return f.svg()

def sdfig():
    d = _j()['sigma_delta']
    f = Fig('sdm', 900, 290, 'Measured SNR of 1-bit sigma-delta modulators against oversampling ratio. Doubling the OSR gains about 9 dB with first-order noise shaping and 15 dB with second order (theory: 3 + 6L dB per octave): oversampling and feedback buy resolution with speed instead of precise components.')
    p = Plot(f, 80, 20, 560, 220, (math.log2(16), math.log2(128)), (20, 90), 'oversampling ratio', 'SNR (dB)', xticks=(), yticks=(20, 40, 60, 80))
    for r in d: f.raw(f'<text class="ft t" x="{p.X(math.log2(r["osr"])):.0f}" y="256" text-anchor="middle">{r["osr"]}</text>')
    p.line([(math.log2(r['osr']), r['snr1']) for r in d], cls='wave3'); p.line([(math.log2(r['osr']), r['snr2']) for r in d], cls='wave2')
    for r in d:
        p.mark(math.log2(r['osr']), r['snr1'], str(r['snr1']), dx=6, dy=14, cls='r'); p.mark(math.log2(r['osr']), r['snr2'], str(r['snr2']), dx=6, dy=-8, cls='c2')
    f.text(680, 60, 'second order (green)', anchor='start', cls='ft c2'); f.text(680, 80, 'first order (red)', anchor='start', cls='ft r')
    return f.svg()

def pllfig():
    d = _j()['pll']
    f = Fig('pll', 980, 300, f'A charge-pump PLL locking (behavioural model): {d["fref_mhz"]} MHz reference, divide-by-{d["n"]}, VCO starting at 0.8 GHz. The loop slews, overshoots and settles within 0.1 % of 1 GHz after {d["lock_us"]} µs; the resistor in the loop filter adds the zero that makes the second-order loop stable.')
    p = Plot(f, 80, 20, 520, 220, (0, 4), (0.75, 1.15), 'time (µs)', 'VCO frequency (GHz)', xticks=(0, 1, 2, 3, 4), yticks=(0.8, 0.9, 1.0, 1.1))
    p.line(d['trace'], cls='wave'); p.line([(0, 1.0), (4, 1.0)], cls='thin dash')
    x = 640
    for i, (a, b) in enumerate([('PFD', 'compares ref and divided phases'), ('charge pump', '± Icp into the filter'), ('loop filter', 'R + C1, C2: zero and pole'),
                                ('VCO', 'f = f0 + Kvco · Vc'), ('÷ N', 'fout = N · fref')]):
        f.box(x, 24 + i * 52, 120, 40, a, cls=['iris', 'blue', 'ox', 'ok', 'hot'][i]); f.text(x + 130, 48 + i * 52, b, anchor='start', cls='ft s')
    return f.svg()

FIGS.update({'otabode': otabode, 'bandgapfig': bandgapfig, 'ldofig': ldofig, 'sarfig': sarfig, 'sdfig': sdfig, 'pllfig': pllfig})
