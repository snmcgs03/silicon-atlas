#!/usr/bin/env python3
"""comms.py : the measured communication-system results of Volume 7 (numpy Monte Carlo, fixed seeds).

  1. ADC quantisation: SQNR against bits (theory 6.02 N + 1.76 dB)
  2. BER against Eb/N0 for BPSK, QPSK, 16-QAM, 64-QAM in AWGN, against the closed-form curves
  3. Channel coding: rate-1/2 K=3 (7,5) convolutional code with soft Viterbi decoding against uncoded BPSK
  4. OFDM: 64 subcarriers, 16-QAM, a 4-tap multipath channel; with and without a cyclic prefix
  5. FIR: frequency response of the 16-tap filter the RTL implements
  6. FMCW radar: two targets, range FFT, detected ranges
  7. Beamforming: 8-element array steered to 30 degrees, array factor
Writes book/data/vol7_comms.json and build/dsp_comms.txt.
"""
import json, math, pathlib
import numpy as np
from scipy import signal, special

ROOT = pathlib.Path(__file__).resolve().parents[2]
rng = np.random.default_rng(2026)
Q = lambda x: 0.5 * special.erfc(x / np.sqrt(2))
out = {}

# ---------------------------------------------------------------- 1. quantisation
sq = []
t = np.arange(200000)
x = 0.999 * np.sin(2 * np.pi * 0.01234567 * t)
for n in (4, 6, 8, 10, 12, 14, 16):
    q = np.round(x * (2 ** (n - 1) - 0.5)) / (2 ** (n - 1) - 0.5)
    sq.append(dict(bits=n, measured=round(float(10 * np.log10(np.mean(x ** 2) / np.mean((x - q) ** 2))), 2),
                   theory=round(6.02 * n + 1.76, 2)))
out["sqnr"] = sq

# ---------------------------------------------------------------- 2. BER in AWGN
def qam_map(bits, m):
    k = int(math.log2(m)); s = int(math.isqrt(m))
    b = bits.reshape(-1, k)
    def gray_pam(bb):                               # Gray-coded PAM levels -(s-1) .. (s-1)
        v = np.zeros(len(bb), int)
        for i in range(bb.shape[1]): v = (v << 1) | (bb[:, i] ^ (v & 1) if i else bb[:, i])
        g = np.zeros(len(bb), int); acc = np.zeros(len(bb), int)
        for i in range(bb.shape[1]): acc = acc ^ bb[:, i]; g = (g << 1) | acc
        return 2 * g - (s - 1)
    i = gray_pam(b[:, :k // 2]); qd = gray_pam(b[:, k // 2:])
    return (i + 1j * qd), s

def qam_demap(y, m):
    k = int(math.log2(m)); s = int(math.isqrt(m))
    def inv(v):
        g = np.clip(np.round((v + (s - 1)) / 2), 0, s - 1).astype(int)
        bits = []
        prev = np.zeros(len(v), int)
        for i in range(k // 2 - 1, -1, -1): bits.append((g >> i) & 1)
        out_b = [bits[0]]
        for i in range(1, len(bits)): out_b.append(bits[i] ^ bits[i - 1])
        return np.stack(out_b, 1)
    return np.concatenate([inv(y.real), inv(y.imag)], 1).reshape(-1)

ber = {}
ebn0 = list(range(0, 21, 2))
for name, m in (("BPSK", 2), ("QPSK", 4), ("16-QAM", 16), ("64-QAM", 64)):
    rows = []
    for e in ebn0:
        nb = 600000 if m > 2 else 400000
        if m == 2:
            b = rng.integers(0, 2, nb); sym = 2.0 * b - 1; es = 1.0; k = 1
        else:
            k = int(math.log2(m)); nb -= nb % k
            b = rng.integers(0, 2, nb); sym, s = qam_map(b, m); es = 2 * (m - 1) / 3
        n0 = es / (k * 10 ** (e / 10))
        noise = np.sqrt(n0 / 2) * (rng.standard_normal(len(sym)) + (1j * rng.standard_normal(len(sym)) if m > 2 else 0))
        y = sym + noise
        bh = (y.real > 0).astype(int) if m == 2 else qam_demap(y, m)
        meas = float(np.mean(bh != b))
        if m <= 4: th = float(Q(np.sqrt(2 * 10 ** (e / 10))))
        else:
            s = int(math.isqrt(m)); kk = math.log2(m)
            th = float(4 / kk * (1 - 1 / s) * Q(np.sqrt(3 * kk / (m - 1) * 10 ** (e / 10))))
        rows.append(dict(ebn0=e, measured=meas, theory=th))
    ber[name] = rows
out["ber"] = ber

# ---------------------------------------------------------------- 3. convolutional code, soft Viterbi
def conv_enc(b):
    s1 = s2 = 0; o = []
    for x in b:
        o += [x ^ s1 ^ s2, x ^ s2]; s2, s1 = s1, x                  # generators 7 (111) and 5 (101)
    return np.array(o)
def viterbi(r):                                                     # r: soft values (+1 = bit 0 sent as -1? see map)
    ns = 4; inf = 1e18
    pm = np.full(ns, inf); pm[0] = 0
    T = len(r) // 2; prev = np.zeros((T, ns), int); dec = np.zeros((T, ns), int)
    for t_ in range(T):
        npm = np.full(ns, inf)
        for st in range(ns):
            if pm[st] >= inf: continue
            s1, s2 = st & 1, st >> 1
            for x in (0, 1):
                o0, o1 = x ^ s1 ^ s2, x ^ s2
                m_ = -(r[2 * t_] * (2 * o0 - 1) + r[2 * t_ + 1] * (2 * o1 - 1))
                nst = x | (s1 << 1)
                if pm[st] + m_ < npm[nst]: npm[nst] = pm[st] + m_; prev[t_, nst] = st; dec[t_, nst] = x
        pm = npm
    st = int(np.argmin(pm)); bits = np.zeros(T, int)
    for t_ in range(T - 1, -1, -1): bits[t_] = dec[t_, st]; st = prev[t_, st]
    return bits
cod = []
for e in range(0, 9):
    nb = 30000
    b = rng.integers(0, 2, nb); b[-2:] = 0
    c = conv_enc(b); tx = 2.0 * c - 1
    n0 = 1 / (0.5 * 10 ** (e / 10))                                # rate 1/2: Es = Eb / 2
    rx = tx + np.sqrt(n0 / 2) * rng.standard_normal(len(tx))
    bh = viterbi(rx)
    cod.append(dict(ebn0=e, coded=float(np.mean(bh != b)), uncoded=float(Q(np.sqrt(2 * 10 ** (e / 10))))))
out["coding"] = cod

# ---------------------------------------------------------------- 4. OFDM over multipath
NSC, CP, NSYM = 64, 16, 400
h = np.array([1.0, 0.5 - 0.3j, 0.25j, -0.1])                       # 4-tap channel, delay spread 3 samples
snr_db = 30
def ofdm(cp):
    bits = rng.integers(0, 2, NSC * NSYM * 4)
    X, _ = qam_map(bits, 16); X = X.reshape(NSYM, NSC) / np.sqrt(10)
    x_t = np.fft.ifft(X, axis=1) * np.sqrt(NSC)
    tx = np.concatenate([x_t[:, -cp:], x_t], 1).reshape(-1) if cp else x_t.reshape(-1)
    rx = np.convolve(tx, h)[:len(tx)]
    rx += np.sqrt(10 ** (-snr_db / 10) / 2) * (rng.standard_normal(len(rx)) + 1j * rng.standard_normal(len(rx)))
    rx = rx.reshape(NSYM, NSC + cp)[:, cp:]
    Y = np.fft.fft(rx, axis=1) / np.sqrt(NSC)
    H = np.fft.fft(h, NSC)
    Xh = Y / H                                                     # one complex division per subcarrier
    evm = float(np.sqrt(np.mean(np.abs(Xh - X) ** 2) / np.mean(np.abs(X) ** 2)))
    bh = qam_demap(Xh.reshape(-1) * np.sqrt(10), 16)
    return dict(ber=float(np.mean(bh != bits)), evm_pct=round(100 * evm, 2),
                points=[[round(float(v.real), 3), round(float(v.imag), 3)] for v in Xh.reshape(-1)[:600]])
out["ofdm"] = dict(subcarriers=NSC, cp=CP, snr_db=snr_db, with_cp=ofdm(CP), without_cp=ofdm(0),
                   channel_db=[round(float(20 * np.log10(abs(v))), 2) for v in np.fft.fft(h, NSC)])

# ---------------------------------------------------------------- 5. FIR response (the RTL's taps)
taps = np.round(signal.firwin(16, 0.2) * 32768) / 32768
w, H = signal.freqz(taps, worN=256)
out["fir"] = dict(taps=[int(round(v * 32768)) for v in taps], resp=[[round(float(a / np.pi), 4), round(float(20 * np.log10(max(abs(b), 1e-6))), 2)] for a, b in zip(w, H)])

# ---------------------------------------------------------------- 6. FMCW radar
c0, B_, T_, fs, Ns = 3e8, 150e6, 50e-6, 10e6, 512                  # 150 MHz sweep -> 1 m resolution
slope = B_ / T_
targets = [(12.0, 1.0), (31.5, 0.4)]
tt = np.arange(Ns) / fs
beat = sum(a * np.exp(2j * np.pi * (2 * r * slope / c0) * tt) for r, a in targets)
beat += 0.05 * (rng.standard_normal(Ns) + 1j * rng.standard_normal(Ns))
spec = np.abs(np.fft.fft(beat * np.hanning(Ns), 4 * Ns))
rng_axis = np.arange(4 * Ns) * fs / (4 * Ns) * c0 / (2 * slope)
pk = signal.find_peaks(spec[:4 * Ns // 2], height=spec.max() * 0.15)[0]
out["radar"] = dict(bandwidth_mhz=150, resolution_m=round(c0 / (2 * B_), 3), targets=[r for r, _ in targets],
                    detected=[round(float(rng_axis[p]), 2) for p in pk],
                    spectrum=[[round(float(rng_axis[i]), 2), round(float(20 * np.log10(spec[i] / spec.max() + 1e-9)), 1)] for i in range(0, 4 * Ns // 4, 2)])

# ---------------------------------------------------------------- 7. beamforming
Nel, d, steer = 8, 0.5, 30
ang = np.linspace(-90, 90, 361)
wv = np.exp(-2j * np.pi * d * np.arange(Nel) * np.sin(np.radians(steer))) / Nel
af = np.abs(np.exp(2j * np.pi * d * np.outer(np.sin(np.radians(ang)), np.arange(Nel))) @ wv)
out["beam"] = dict(elements=Nel, steer_deg=steer, peak_deg=float(ang[np.argmax(af)]),
                   pattern=[[float(a), round(float(20 * np.log10(v + 1e-6)), 2)] for a, v in zip(ang[::2], af[::2])])

(ROOT / "book" / "data" / "vol7_comms.json").write_text(json.dumps(out, separators=(",", ":")))
ok = (abs(sq[-1]["measured"] - sq[-1]["theory"]) < 0.5
      and all(abs(r["measured"] - r["theory"]) / r["theory"] < 0.3 for v in ber.values() for r in v if 1e-3 < r["theory"] < 0.05)
      and cod[5]["coded"] < cod[5]["uncoded"] / 10
      and out["ofdm"]["with_cp"]["ber"] < 1e-3 and out["ofdm"]["without_cp"]["ber"] > 1e-2
      and all(any(abs(dd - r) < 1.0 for dd in out["radar"]["detected"]) for r, _ in targets)
      and abs(out["beam"]["peak_deg"] - steer) < 1)
line = (f"dsp-comms        {1 if ok else 0} passed {0 if ok else 1} failed   (numpy: SQNR vs bits, BER of BPSK/QPSK/16/64-QAM vs theory, "
        f"K=3 Viterbi coding gain, OFDM with/without cyclic prefix BER {out['ofdm']['with_cp']['ber']:.1e}/{out['ofdm']['without_cp']['ber']:.1e}, "
        f"FMCW radar ranges {out['radar']['detected']}, beam peak {out['beam']['peak_deg']} deg)\n")
(ROOT / "build" / "dsp_comms.txt").write_text(line)
print(json.dumps({k: v for k, v in out.items() if k in ("sqnr", "coding")}, indent=0)[:1500]); print(line, end="")
