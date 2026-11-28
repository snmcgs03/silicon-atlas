#!/usr/bin/env python3
"""emg.py : Volume 15 models of emerging hardware.
  1. analog in-memory computing: the Volume 8 digits MLP on a crossbar of differential conductance pairs,
     with programming variation, read noise, limited conductance levels and ADC resolution
  2. photonic computing: a mesh of Mach-Zehnder interferometers; decompose a random unitary into
     phases, rebuild it, and measure fidelity against phase error
  3. superconducting qubits: a three-level transmon driven by a Gaussian pulse; Rabi oscillation, leakage
     to |2>, and the DRAG correction that removes it
  4. neuromorphic: a leaky integrate-and-fire neuron, firing rate against input current (theory vs simulation)
Writes book/data/vol15.json and build/emg_tests.txt."""
import json, math, pathlib
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[2]; res = {}; ok = True
rng = np.random.default_rng(15)

# ---------------- 1. analog in-memory MVM
from sklearn.datasets import load_digits
from sklearn.neural_network import MLPClassifier
X, y = load_digits(return_X_y=True); X = X / 16.0
idx = np.random.default_rng(1).permutation(len(X)); X, y = X[idx], y[idx]
Xtr, ytr, Xte, yte = X[:1400], y[:1400], X[1400:], y[1400:]
mlp = MLPClassifier(hidden_layer_sizes=(64,), max_iter=600, random_state=0).fit(Xtr, ytr)
W1, b1, W2, b2 = mlp.coefs_[0], mlp.intercepts_[0], mlp.coefs_[1], mlp.intercepts_[1]
GMAX = 25e-6                                                  # siemens, top conductance of one device
def crossbar(W, sigma, levels):
    """W -> (G+, G-) pairs; quantise to `levels` conductance states; multiplicative programming error sigma"""
    s = np.max(np.abs(W)) / GMAX
    gp = np.clip(W, 0, None) / s; gn = np.clip(-W, 0, None) / s
    if levels:
        step = GMAX / (levels - 1); gp = np.round(gp / step) * step; gn = np.round(gn / step) * step
    gp = gp * (1 + sigma * rng.standard_normal(gp.shape)); gn = gn * (1 + sigma * rng.standard_normal(gn.shape))
    return gp, gn, s
def mvm(x, G, adc_bits, read_sigma=0.0):
    gp, gn, s = G
    i = x @ (gp - gn)                                          # Kirchhoff: column currents (inputs as voltages)
    if read_sigma: i = i + read_sigma * np.abs(i).mean() * rng.standard_normal(i.shape)
    if adc_bits:
        full = np.max(np.abs(i)); lsb = 2 * full / (2 ** adc_bits); i = np.clip(np.round(i / lsb) * lsb, -full, full)
    return i * s
def accuracy(sigma, levels=None, adc=None, read=0.0, trials=5):
    acc = []
    for _ in range(trials):
        G1, G2 = crossbar(W1, sigma, levels), crossbar(W2, sigma, levels)
        h = np.maximum(mvm(Xte, G1, adc, read) + b1, 0)
        acc.append(np.mean(np.argmax(mvm(h, G2, adc, read) + b2, 1) == yte))
    return round(float(np.mean(acc)), 4)
base = float(np.mean(np.argmax(np.maximum(Xte @ W1 + b1, 0) @ W2 + b2, 1) == yte))
aimc = dict(digital=round(base, 4),
            sigma=[dict(s=s, acc=accuracy(s)) for s in (0.0, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5)],
            levels=[dict(n=n, acc=accuracy(0.0, levels=n)) for n in (2, 4, 8, 16, 32)],
            adc=[dict(bits=b, acc=accuracy(0.0, adc=b)) for b in (3, 4, 5, 6, 8)],
            realistic=accuracy(0.05, levels=16, adc=6, read=0.02))
res["aimc"] = aimc; ok &= aimc["sigma"][0]["acc"] == round(base, 4)
print("AIMC", aimc)

# ---------------- 2. Clements MZI mesh
def mzi(n, m, theta, phi):
    """2x2 MZI on modes m, m+1 embedded in n modes: external phase phi then internal phase theta"""
    T = np.eye(n, dtype=complex)
    T[m, m] = np.exp(1j * phi) * np.cos(theta); T[m, m + 1] = -np.sin(theta)
    T[m + 1, m] = np.exp(1j * phi) * np.sin(theta); T[m + 1, m + 1] = np.cos(theta)
    return T
def decompose(U):
    """Reck-style triangular mesh: null the lower triangle row by row from the bottom, each element by one MZI
    acting on two adjacent columns (U <- U T^+). What is left is a diagonal of phases D, and U = D T_K ... T_1.
    (Clements' rectangular arrangement uses the same n(n-1)/2 MZIs in half the optical depth.)"""
    U = U.copy(); n = U.shape[0]; seq = []
    for r in range(n - 1, 0, -1):
        for c in range(r):
            a, b = U[r, c], U[r, c + 1]
            theta = math.atan2(abs(a), abs(b)); phi = np.angle(a) - np.angle(b)
            T = mzi(n, c, theta, phi); U = U @ T.conj().T; seq.append((c, theta, phi))
    return seq, np.diag(U)
def rebuild(n, seq, D, err=0.0):
    p = lambda x: x + err * rng.standard_normal() if err else x
    M = np.diag(D)
    for (m, th, ph) in reversed(seq): M = M @ mzi(n, m, p(th), p(ph))
    return M
def haar(n):
    Z = (rng.standard_normal((n, n)) + 1j * rng.standard_normal((n, n))) / math.sqrt(2)
    Q, R = np.linalg.qr(Z); return Q * (np.diag(R) / np.abs(np.diag(R)))
def fidelity(U, V): n = U.shape[0]; return abs(np.trace(U.conj().T @ V) / n) ** 2
ph = dict(rows=[])
for n in (4, 8, 16):
    U = haar(n); seq, D = decompose(U); V = rebuild(n, seq, D)
    row = dict(n=n, mzis=len(seq), recon_err=float(np.max(np.abs(U - V))), fid={})
    for e in (0.01, 0.03, 0.1):
        row["fid"]["s%03d" % round(e * 1000)] = round(float(np.mean([fidelity(U, rebuild(n, seq, D, e)) for _ in range(20)])), 4)
    ph["rows"].append(row); ok &= row["recon_err"] < 1e-9 and row["mzis"] == n * (n - 1) // 2
res["photonic"] = ph; print("MZI", ph)

# ---------------- 3. transmon: Rabi and DRAG
def evolve(amp, beta, T=20e-9, alpha=-2 * math.pi * 250e6, steps=4000):
    """three-level transmon in the drive frame; Gaussian X pulse (sigma = T/4) with DRAG quadrature beta.
    H = alpha |2><2| + Omega(t)/2 (a + a+) + beta dOmega/dt / (2 alpha) * i (a+ - a) ... (rotating wave)"""
    a = np.diag([1, math.sqrt(2)], 1).astype(complex); ad = a.conj().T
    P2 = np.diag([0, 0, 1]).astype(complex)
    psi = np.array([1, 0, 0], complex); dt = T / steps; s = T / 4
    t = (np.arange(steps) + 0.5) * dt
    g = np.exp(-((t - T / 2) ** 2) / (2 * s * s)); g = g - g[0]
    area = g.sum() * dt; Om = amp * math.pi / area * g             # amp = 1: a pi pulse
    dOm = np.gradient(Om, dt)
    for k in range(steps):
        H = alpha * P2 + Om[k] / 2 * (a + ad) + (-beta * dOm[k] / alpha) / 2 * 1j * (ad - a)
        w, v = np.linalg.eigh(H); psi = v @ (np.exp(-1j * w * dt) * (v.conj().T @ psi))
    return np.abs(psi) ** 2
rabi = [dict(amp=round(x, 2), p1=round(float(evolve(x, 0, steps=1500)[1]), 4)) for x in np.linspace(0, 2, 21)]
q = dict(rabi=rabi)
for T in (10e-9, 20e-9):
    pg = evolve(1.0, 0.0, T=T); pd = evolve(1.0, 1.0, T=T)
    q[f"T{int(T * 1e9)}"] = dict(plain_p1=round(float(pg[1]), 5), plain_leak=float(f"{pg[2]:.2e}"),
                                 drag_p1=round(float(pd[1]), 5), drag_leak=float(f"{pd[2]:.2e}"))
res["qubit"] = q; ok &= q["T10"]["drag_leak"] < q["T10"]["plain_leak"]
print("QUBIT", {k: v for k, v in q.items() if k != "rabi"})

# ---------------- 4. leaky integrate-and-fire
tau, R, vth, vreset, tref = 20e-3, 1e7, 15e-3, 0.0, 2e-3
def lif_rate(I, T=2.0, dt=1e-5):
    v, t_last, n = 0.0, -1.0, 0
    for k in range(int(T / dt)):
        t = k * dt
        if t - t_last < tref: continue
        v += dt / tau * (-v + R * I)
        if v >= vth: n += 1; v = vreset; t_last = t
    return n / T
def lif_theory(I):
    if R * I <= vth: return 0.0
    return 1.0 / (tref + tau * math.log(R * I / (R * I - vth)))
lif = [dict(I_nA=round(float(I) * 1e9, 2), sim=round(lif_rate(I), 1), theory=round(lif_theory(I), 1)) for I in np.linspace(2e-9, 7e-9, 11)]
res["lif"] = lif; ok &= all(abs(r["sim"] - r["theory"]) <= max(2.0, 0.03 * r["theory"]) for r in lif)
print("LIF", lif)

(ROOT / "book/data/vol15.json").write_text(json.dumps(res, indent=1))
line = (f"emg              {1 if ok else 0} passed {0 if ok else 1} failed   (analog MVM digits {aimc['digital']} digital -> {aimc['realistic']} "
        f"with 5 % variation, 16 levels, 6-bit ADC; MZI mesh rebuilt exactly for 4/8/16 modes; DRAG leakage "
        f"{q['T10']['plain_leak']:.1e} -> {q['T10']['drag_leak']:.1e} at 10 ns; LIF rates match theory)")
(ROOT / "build/emg_tests.txt").write_text(line + "\n"); print(line)
