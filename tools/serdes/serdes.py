#!/usr/bin/env python3
"""serdes.py : Volume 10 link measurements (numpy, fixed seeds).

A 56 Gb/s link over a backplane-like channel whose loss grows with sqrt(f) (skin effect) and f (dielectric).
  NRZ  : 56 GBd, Nyquist 28 GHz
  PAM4 : 28 GBd, Nyquist 14 GHz (half the bandwidth, a third of the eye height)
For each: pulse response, eye opening by peak-distortion analysis, a 3-tap FFE and 1-tap DFE (zero-forcing),
eye diagrams, and BER with Gaussian noise counted over 200,000 symbols.
Writes book/data/vol10.json and build/serdes_tests.txt (with the RTL result from tb_serdes if present).
"""
import json, math, pathlib
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
rng = np.random.default_rng(10)
OS = 32                                                   # samples per UI
def channel(f):                                           # loss in dB at frequency f (GHz)
    return 2.2 * np.sqrt(f) + 0.45 * f                    # about 23 dB at 28 GHz, 13 dB at 14 GHz

def pulse_response(baud_g):
    n = 4096; fs = baud_g * OS                            # GHz
    f = np.fft.rfftfreq(n, 1 / fs)
    H = 10 ** (-channel(f) / 20) * np.exp(-1j * 2 * np.pi * f * (n / 4) / fs)   # delay to centre it
    x = np.zeros(n); x[:OS] = 1.0                         # one UI-long rectangular pulse
    y = np.fft.irfft(np.fft.rfft(x) * H, n)
    pk = int(np.argmax(y))
    return y, pk

def cursors(y, pk, pre=1, post=6):
    return np.array([y[pk + k * OS] for k in range(-pre, post + 1)])

def eye_pda(c, levels, dfe=0):
    """worst-case inner eye height by peak-distortion analysis. c[1] is the main cursor; symbols lie in [-1, 1],
    so adjacent levels are 2/(levels-1) apart; every other cursor can push the sample by up to |c|.
    With a DFE, the first dfe post-cursors are cancelled exactly and drop out."""
    main = c[1]
    isi = abs(c[0]) + np.sum(np.abs(c[2 + dfe:]))
    return float(main * 2 / (levels - 1) - 2 * isi)

def ffe_taps(c, ntap=3):
    """zero-forcing 3-tap FFE (pre, main, post) on the baud-spaced cursors c (index 1 is main)"""
    N = len(c); L = N + ntap - 1
    C = np.zeros((L, ntap))
    for j in range(ntap):
        C[j:j + N, j] = c
    target = np.zeros(L); target[1 + 1] = 1.0             # equalised main cursor one tap later
    w, *_ = np.linalg.lstsq(C, target, rcond=None)
    return w / np.sum(np.abs(w))                          # transmitter FFE: total swing fixed (peak power limit)

def run(name, baud, levels):
    y, pk = pulse_response(baud)
    c = cursors(y, pk)
    raw = eye_pda(c, levels)
    w = ffe_taps(c)
    # equalised baud-spaced response: FFE on the transmit side
    ce = np.convolve(c, w)                                # index 2 is the new main cursor
    ce = np.roll(ce, -1)[:len(c) + 1]
    ffe = eye_pda(ce[:len(c)], levels)
    dfe = eye_pda(ce[:len(c)], levels, dfe=1)
    # eye diagrams (oversampled), random symbols
    sym_vals = np.linspace(-1, 1, levels)
    nsym = 3000
    s = rng.integers(0, levels, nsym); a = sym_vals[s]
    def waveform(taps):
        tx = np.convolve(a, taps)[:nsym] if taps is not None else a
        up = np.zeros(nsym * OS); up[::OS] = tx
        return np.convolve(up, y)[pk - OS // 2: pk - OS // 2 + nsym * OS]
    eyes = {}
    for key, taps in (("none", None), ("ffe", w)):
        wv = waveform(taps)
        tr = []
        for t in range(50, 50 + 120):
            seg = wv[t * OS: t * OS + 2 * OS + 1: 2]
            tr.append([round(float(v), 3) for v in seg])
        eyes[key] = tr
    # BER: noise sigma fixed relative to the transmit swing, baud-spaced simulation with FFE + DFE
    sigma = 0.012
    nb = 200000
    s = rng.integers(0, levels, nb); a = sym_vals[s]
    def ber(taps, use_dfe):
        tx = np.convolve(a, taps)[:nb] if taps is not None else a
        rx = np.convolve(tx, c)[1:nb + 1] + sigma * rng.standard_normal(nb)     # sample at the main cursor
        gain = (c[1] if taps is None else np.convolve(c, taps)[2])
        if taps is not None: rx = np.convolve(tx, c)[2:nb + 2] + sigma * rng.standard_normal(nb)
        post1 = 0 if not use_dfe else (np.convolve(c, taps)[3] if taps is not None else c[2])
        dec = np.zeros(nb); prev = 0.0
        thr = (sym_vals[:-1] + sym_vals[1:]) / 2 * gain
        for i in range(nb):
            v = rx[i] - post1 * prev
            k = int(np.searchsorted(thr, v)); dec[i] = sym_vals[k]; prev = dec[i]
        return float(np.mean(dec != a))
    b_none = ber(None, False); b_ffe = ber(w, False); b_dfe = ber(w, True)
    return dict(name=name, baud_g=baud, levels=levels, nyquist_ghz=baud / 2, loss_db=round(float(channel(baud / 2)), 1),
                cursors=[round(float(v), 4) for v in c], ffe=[round(float(v), 3) for v in w],
                eye_raw=round(raw, 4), eye_ffe=round(ffe, 4), eye_dfe=round(dfe, 4),
                ber_none=b_none, ber_ffe=b_ffe, ber_dfe=b_dfe, eyes=eyes)

out = dict(bitrate_gbps=56, noise_sigma=0.012, nrz=run("NRZ", 56, 2), pam4=run("PAM4", 28, 4))
f = np.linspace(0.1, 40, 200)
out["channel"] = [[round(float(x), 2), round(float(-channel(x)), 2)] for x in f]
(ROOT / "book" / "data" / "vol10.json").write_text(json.dumps(out, separators=(",", ":")))
for k in ("nrz", "pam4"):
    print(k, {a: b for a, b in out[k].items() if a not in ("eyes",)})
rtl = ROOT / "build" / "serdes_rtl.txt"
rtl_ok = rtl.exists() and "PASS" in rtl.read_text()
n, p = out["nrz"], out["pam4"]
ok = rtl_ok and n["eye_raw"] < n["eye_dfe"] and p["eye_raw"] < p["eye_dfe"] and n["ber_dfe"] < n["ber_none"]
line = (f"serdes           {1 if ok else 0} passed {0 if ok else 1} failed   (8b/10b RTL exhaustive + 50,000-symbol stream, PRBS31 loopback; "
        f"56 Gb/s channel: NRZ eye {n['eye_raw']:.3f} -> {n['eye_dfe']:.3f} with FFE+DFE, BER {n['ber_none']:.1e} -> {n['ber_dfe']:.1e}; "
        f"PAM4 eye {p['eye_raw']:.3f} -> {p['eye_dfe']:.3f}, BER {p['ber_none']:.1e} -> {p['ber_dfe']:.1e})\n")
(ROOT / "build" / "serdes_tests.txt").write_text(line); print(line, end="")
