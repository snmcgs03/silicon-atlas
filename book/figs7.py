"""figs7.py : Volume 7 figures (DSP and communications). Plots read book/data/vol7_comms.json and vol7_rtl.json."""
import json, math, pathlib
from figs import Fig, FIGS
from figs0 import Plot, circle

DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(n): return json.loads((DATA / n).read_text())

def logplot(f, x0, y0, w, h, xr, decades, xt, yt, xticks):
    """y axis in log10 units from 10^-decades to 1; returns the Plot (feed it log10 values)"""
    p = Plot(f, x0, y0, w, h, xr, (-decades, 0), xt, '', xticks=xticks, yticks=range(-decades, 1))
    for d in range(-decades, 1):
        f.raw(f'<text class="ft t" x="{x0-8}" y="{p.Y(d)+4:.1f}" text-anchor="end">1e{d}</text>' if d else f'<text class="ft t" x="{x0-8}" y="{p.Y(d)+4:.1f}" text-anchor="end">1</text>')
    f.raw(f'<text class="ft s" x="{x0-48}" y="{y0+h/2}" text-anchor="middle" transform="rotate(-90 {x0-48} {y0+h/2})">{yt}</text>')
    return p

def sampling():
    f = Fig('smp', 1000, 305, 'Sampling a 0.9 Hz sine at 1 Hz (below its Nyquist rate of 1.8 Hz): the samples (dots) fit a 0.1 Hz sine just as well, so after sampling the two are indistinguishable. That is aliasing; an anti-alias filter must remove everything above fs/2 before the ADC.')
    p = Plot(f, 70, 20, 860, 220, (0, 10), (-1.2, 1.2), 'time (s)', '', xticks=range(0, 11), yticks=(-1, 0, 1))
    p.line([(t / 50, math.sin(2 * math.pi * 0.9 * t / 50)) for t in range(501)], cls='wave')
    p.line([(t / 50, math.sin(2 * math.pi * -0.1 * t / 50 + math.pi) * -1) for t in range(501)], cls='wave3 dash')
    for n in range(11): p.mark(n, math.sin(2 * math.pi * 0.9 * n), '')
    f.text(70, 292, 'blue: the 0.9 Hz input', anchor='start', cls='ft c'); f.text(930, 292, 'red dashed: the 0.1 Hz alias through the same samples', anchor='end', cls='ft r')
    return f.svg()

def sqnrbits():
    d = _j('vol7_comms.json')['sqnr']
    f = Fig('sqnr', 900, 290, 'Measured SQNR of an ideal ADC against resolution, for a full-scale sine: 6.02 dB per bit plus 1.76 dB, as theory says. Real converters are quoted by ENOB, the resolution of an ideal converter with the same measured SINAD.')
    p = Plot(f, 80, 20, 520, 220, (4, 16), (0, 100), 'bits', 'SQNR (dB)', xticks=(4, 6, 8, 10, 12, 14, 16), yticks=(0, 25, 50, 75, 100))
    p.line([(r['bits'], r['theory']) for r in d], cls='thin dash'); p.line([(r['bits'], r['measured']) for r in d], cls='wave')
    for r in d: p.mark(r['bits'], r['measured'], f"{r['measured']}", dx=6, dy=12)
    f.text(640, 60, 'measured (blue)', anchor='start', cls='ft c'); f.text(640, 80, '6.02 N + 1.76 (dashed)', anchor='start', cls='ft s')
    return f.svg()

def butterfly():
    f = Fig('bfly', 1000, 330, 'Left: the radix-2 decimation-in-frequency butterfly: sum on top, difference times a twiddle factor below. Right: the R2SDF pipeline built from it (rtl/dsp/dsp_fft_sdf.sv): one butterfly and one delay line per stage, delays N/2, N/4, ... 1, one sample per clock in and out, outputs in bit-reversed order.')
    f.box(40, 70, 40, 30, 'a', r=2); f.box(40, 190, 40, 30, 'b', r=2)
    f.wire([(80, 85), (200, 85)]); f.wire([(80, 205), (200, 205)]); f.wire([(80, 85), (200, 205)], cls='thin'); f.wire([(80, 205), (200, 85)], cls='thin')
    f.text(140, 70, '+', cls='ft b'); f.text(140, 232, '−', cls='ft b')
    circle(f, 240, 205, 18, '×', 'ox'); f.wire([(200, 205), (222, 205)], arrow=False); f.text(240, 245, 'W_N^k', cls='ft c')
    f.wire([(200, 85), (300, 85)]); f.wire([(258, 205), (300, 205)])
    f.text(310, 89, 'a + b', anchor='start', cls='ft m'); f.text(310, 209, '(a − b)·W', anchor='start', cls='ft m')
    f.text(170, 300, 'W_N^k = e^(−j2πk/N): N/2·log2N butterflies instead of N² products', cls='ft l')
    x = 470
    for i, D in enumerate([32, 16, 8, 4, 2, 1]):
        X = x + i * 85
        f.box(X, 60, 70, 40, f'z^-{D}', cls='ox')
        f.box(X, 130, 70, 50, 'BF', 'stage ' + str(i), cls='iris')
        f.wire([(X + 35, 100), (X + 35, 130)], arrow=False); f.wire([(X + 20, 130), (X + 20, 100)], arrow=False)
        if i < 5: f.wire([(X + 70, 155), (X + 85, 155)])
    f.wire([(440, 155), (470, 155)]); f.text(436, 159, 'x', anchor='end', cls='ft b')
    f.wire([(x + 5 * 85 + 70, 155), (x + 5 * 85 + 95, 155)]); f.text(x + 5 * 85 + 100, 159, 'X', anchor='start', cls='ft b')
    f.text(x + 250, 215, 'N = 64: 6 stages, 63 delay words, 5 complex multipliers', cls='ft s')
    f.text(x + 250, 235, '1 sample per clock, latency N − 1', cls='ft s')
    return f.svg()

def berplot():
    d = _j('vol7_comms.json')['ber']
    f = Fig('ber', 1000, 330, 'Measured bit error rate (dots, 400,000-600,000 bits per point) against the closed-form curves (lines) in additive white Gaussian noise. Every doubling of bits per symbol costs several dB: 16-QAM needs about 4 dB more than QPSK for the same BER, 64-QAM about 4 dB more again.')
    p = logplot(f, 90, 20, 640, 250, (0, 20), 6, 'Eb/N0 (dB)', 'bit error rate', xticks=range(0, 21, 2))
    cls = {'BPSK': 'wave', 'QPSK': 'wave', '16-QAM': 'wave2', '64-QAM': 'wave3'}
    for k, rows in d.items():
        th = [(r['ebn0'], math.log10(r['theory'])) for r in rows if r['theory'] > 1e-6]
        th2 = []
        for e10 in range(0, 201):
            e = e10 / 10
            if k in ('BPSK', 'QPSK'): v = 0.5 * math.erfc(math.sqrt(10 ** (e / 10)))
            else:
                m = 16 if k == '16-QAM' else 64; s = math.isqrt(m); kk = math.log2(m)
                v = 4 / kk * (1 - 1 / s) * 0.5 * math.erfc(math.sqrt(3 * kk / (m - 1) * 10 ** (e / 10)) / math.sqrt(2))
            if v > 1e-6: th2.append((e, math.log10(v)))
        if k != 'QPSK': p.line(th2, cls=cls[k])
        for r in rows:
            if r['measured'] > 1e-6: p.mark(r['ebn0'], math.log10(r['measured']))
    f.text(760, 60, 'BPSK = QPSK (blue)', anchor='start', cls='ft c'); f.text(760, 80, '16-QAM (green)', anchor='start', cls='ft c2')
    f.text(760, 100, '64-QAM (red)', anchor='start', cls='ft r'); f.text(760, 130, 'dots: Monte Carlo', anchor='start', cls='ft s')
    f.text(760, 150, 'lines: theory', anchor='start', cls='ft s')
    return f.svg()

def coding():
    d = _j('vol7_comms.json')['coding']
    f = Fig('cod', 900, 300, 'Measured coding gain of the rate-1/2, constraint-length-3 convolutional code with soft-decision Viterbi decoding (30,000 bits per point), against uncoded BPSK at the same energy per information bit. At BER 1e-4 the code saves about 3.5 dB, the price being half the data rate and a decoder.')
    p = logplot(f, 90, 20, 520, 220, (0, 8), 5, 'Eb/N0 (dB)', 'bit error rate', xticks=range(0, 9))
    p.line([(r['ebn0'], math.log10(r['uncoded'])) for r in d if r['uncoded'] > 1e-5], cls='wave3')
    p.line([(r['ebn0'], math.log10(r['coded'])) for r in d if r['coded'] > 0], cls='wave2')
    for r in d:
        if r['coded'] > 0: p.mark(r['ebn0'], math.log10(r['coded']))
    f.text(640, 60, 'uncoded BPSK (red)', anchor='start', cls='ft r'); f.text(640, 80, 'K=3 (7,5), soft Viterbi (green)', anchor='start', cls='ft c2')
    f.text(640, 120, 'points at 6-8 dB: no errors', anchor='start', cls='ft s'); f.text(640, 138, 'in 30,000 bits', anchor='start', cls='ft s')
    return f.svg()

def ofdmconst():
    d = _j('vol7_comms.json')['ofdm']
    f = Fig('ofdm', 1000, 330, f'Received 16-QAM points after the FFT and one complex division per subcarrier, over a 4-tap multipath channel at {d["snr_db"]} dB SNR. With a 16-sample cyclic prefix (left) each subcarrier sees a flat channel: EVM {d["with_cp"]["evm_pct"]} %, BER {d["with_cp"]["ber"]:.1e}. Without it (right) the previous symbol leaks in: EVM {d["without_cp"]["evm_pct"]} %, BER {d["without_cp"]["ber"]:.1e}, an error floor that more power cannot remove.')
    for k, (key, title) in enumerate((('with_cp', 'with cyclic prefix'), ('without_cp', 'without cyclic prefix'))):
        p = Plot(f, 80 + k * 470, 20, 260, 260, (-1.6, 1.6), (-1.6, 1.6), title, '', xticks=(-1, 0, 1), yticks=(-1, 0, 1))
        for x, y in d[key]['points']:
            if abs(x) < 1.6 and abs(y) < 1.6:
                f.raw(f'<circle cx="{p.X(x):.1f}" cy="{p.Y(y):.1f}" r="1.6" fill="{"var(--accent)" if k == 0 else "var(--warn)"}"/>')
    return f.svg()

def firresp():
    d = _j('vol7_comms.json')['fir']
    f = Fig('firr', 900, 290, 'Magnitude response of the 16-tap low-pass FIR the RTL implements (Hamming-windowed sinc, cut-off 0.2 of Nyquist, taps in Q1.15). The RTL output is bit-exact against direct convolution for 3,000 random samples.')
    p = Plot(f, 80, 20, 560, 220, (0, 1), (-80, 5), 'frequency (fraction of Nyquist)', 'gain (dB)', xticks=(0, 0.2, 0.4, 0.6, 0.8, 1.0), yticks=(-80, -60, -40, -20, 0))
    p.line([(a, max(b, -80)) for a, b in d['resp']], cls='wave')
    f.text(680, 60, 'taps (Q1.15):', anchor='start', cls='ft s')
    for i in range(0, 16, 4): f.text(680, 82 + i * 5, ' '.join(str(t) for t in d['taps'][i:i + 4]), anchor='start', cls='ft t')
    return f.svg()

def radarfig():
    d = _j('vol7_comms.json')['radar']
    f = Fig('radar', 900, 290, f'FMCW radar, simulated: a {d["bandwidth_mhz"]} MHz chirp gives {d["resolution_m"]} m range resolution. Mixing the echo with the transmitted chirp turns each target\'s delay into a beat frequency; one FFT of the beat signal is a range profile. Targets at {d["targets"]} m are detected at {d["detected"]} m.')
    pts = [(a, b) for a, b in d['spectrum'] if a <= 50]
    p = Plot(f, 80, 20, 600, 220, (0, 50), (-60, 0), 'range (m)', 'power (dB)', xticks=(0, 10, 20, 30, 40, 50), yticks=(-60, -40, -20, 0))
    p.line([(a, max(b, -60)) for a, b in pts], cls='wave')
    for r in d['detected']: p.mark(r, -1, f'{r} m', dx=6, dy=16)
    return f.svg()

def beamfig():
    d = _j('vol7_comms.json')['beam']
    f = Fig('beam', 900, 290, f'Array factor of an {d["elements"]}-element, half-wavelength array with phase weights steering the beam to {d["steer_deg"]}°. The main lobe points where the phases add up; the first side lobes are about 13 dB down. Massive-MIMO 5G radios do this with 64 or more elements in digital baseband.')
    p = Plot(f, 80, 20, 600, 220, (-90, 90), (-40, 0), 'angle (degrees)', 'gain (dB)', xticks=(-90, -60, -30, 0, 30, 60, 90), yticks=(-40, -30, -20, -10, 0))
    p.line([(a, max(b, -40)) for a, b in d['pattern']], cls='wave')
    p.mark(d['peak_deg'], 0, f'peak {d["peak_deg"]}°', dx=8, dy=14)
    return f.svg()

FIGS.update({'sampling': sampling, 'sqnrbits': sqnrbits, 'butterfly': butterfly, 'berplot': berplot, 'coding': coding,
             'ofdmconst': ofdmconst, 'firresp': firresp, 'radarfig': radarfig, 'beamfig': beamfig})
