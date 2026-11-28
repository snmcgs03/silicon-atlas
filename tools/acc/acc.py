#!/usr/bin/env python3
"""acc.py : Volume 8 measurements.

  python3 tools/acc/acc.py gen     write build/acc/tiles.hex (200 INT8 tiles for tb/tb_acc.sv, N = 8)
  python3 tools/acc/acc.py check   compare build/acc/out.txt with numpy; quantisation study; roofline;
                                   write build/acc_tests.txt and book/data/vol8.json
"""
import sys, json, pathlib
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
B = ROOT / "build" / "acc"; B.mkdir(parents=True, exist_ok=True)
N, NT = 8, 200
rng = np.random.default_rng(88)

def tiles():
    out = []
    r = np.random.default_rng(88)
    for t in range(NT):
        k = 64 if t % 10 == 0 else int(r.integers(1, 65))
        if t == 1: a = np.full((N, k), -128); b = np.full((k, N), -128)        # worst case: 64 x 16384 = 2^20 per PE
        else: a = r.integers(-128, 128, (N, k)); b = r.integers(-128, 128, (k, N))
        out.append((k, a, b))
    return out

def gen():
    with open(B / "tiles.hex", "w") as f:
        for k, a, b in tiles():
            f.write(f"{k:02x}\n")
            for v in a.reshape(-1): f.write(f"{int(v) & 0xff:02x}\n")
            for v in b.reshape(-1): f.write(f"{int(v) & 0xff:02x}\n")

def quant_study():
    from sklearn.datasets import load_digits
    from sklearn.neural_network import MLPClassifier
    X, y = load_digits(return_X_y=True); X = X / 16.0
    idx = np.random.default_rng(1).permutation(len(X)); X, y = X[idx], y[idx]
    Xtr, ytr, Xte, yte = X[:1400], y[:1400], X[1400:], y[1400:]
    mlp = MLPClassifier(hidden_layer_sizes=(64,), max_iter=600, random_state=0).fit(Xtr, ytr)
    W1, b1, W2, b2 = mlp.coefs_[0], mlp.intercepts_[0], mlp.coefs_[1], mlp.intercepts_[1]
    def q(x, bits):                                     # symmetric per-tensor quantisation
        s = np.max(np.abs(x)) / (2 ** (bits - 1) - 1)
        return np.round(x / s).clip(-(2 ** (bits - 1)), 2 ** (bits - 1) - 1), s
    def run(bits):
        if bits is None:
            h = np.maximum(Xte @ W1 + b1, 0); return float(np.mean(np.argmax(h @ W2 + b2, 1) == yte))
        xq, sx = q(Xte, bits); w1q, s1 = q(W1, bits)
        h = np.maximum((xq @ w1q) * (sx * s1) + b1, 0)  # integer matmul, one float rescale
        hq, sh = q(h, bits); w2q, s2 = q(W2, bits)
        return float(np.mean(np.argmax((hq @ w2q) * (sh * s2) + b2, 1) == yte))
    res = {"fp32": run(None)}
    for bits in (8, 6, 4, 3, 2): res[f"int{bits}"] = run(bits)
    # matmul error alone
    a = rng.standard_normal((256, 256)); b = rng.standard_normal((256, 256))
    errs = {}
    for bits in (8, 4):
        aq, sa = q(a, bits); bq, sb = q(b, bits)
        errs[f"int{bits}"] = float(np.linalg.norm((aq @ bq) * sa * sb - a @ b) / np.linalg.norm(a @ b))
    return dict(accuracy=res, matmul_rel_err=errs, test_images=int(len(yte)), hidden=64)

def roofline():
    pts = []
    for n in (8, 16, 128, 256):
        for k in (64, 256, 1024, 4096):
            ai = 2 * n * n * k / (2 * n * k + 4 * n * n)          # ops per byte: int8 A, B in; int32 C out, once per tile
            pts.append(dict(n=n, k=k, intensity=round(ai, 2)))
    machines = [dict(name="8x8 array, 1 GHz, one DDR4-3200 channel", peak_gops=2 * 64 * 1.0, bw_gbs=25.6),
                dict(name="128x128 array, 1 GHz, one DDR4-3200 channel", peak_gops=2 * 16384 * 1.0, bw_gbs=25.6),
                dict(name="128x128 array, 1 GHz, one HBM3 stack", peak_gops=2 * 16384 * 1.0, bw_gbs=819.0)]
    for m in machines: m["ridge"] = round(m["peak_gops"] / m["bw_gbs"], 2)
    return dict(points=pts, machines=machines)

def check():
    rows = (B / "out.txt").read_text().strip().split("\n")
    cyc = macs = 0; err = 0; t = 0
    tl = tiles()
    for i in range(NT):
        got = np.array([[int(v) for v in rows[i * N + r].split()] for r in range(N)])
        k, a, b = tl[i]
        if not np.array_equal(got, a @ b): err += 1
    last = rows[-1].split(); cyc, macs = int(last[1]), int(last[3])
    util = macs / (cyc * N * N)
    res = dict(rtl=dict(n=N, tiles=NT, errors=err, clocks=cyc, macs=macs, utilisation=round(util, 3),
                        worst_case=int(tl[1][0] * 128 * 128)),
               quant=quant_study(), roofline=roofline())
    (ROOT / "book" / "data" / "vol8.json").write_text(json.dumps(res, indent=1))
    q = res["quant"]["accuracy"]
    ok = err == 0 and q["int8"] >= q["fp32"] - 0.01
    line = (f"acc-rtl          {1 if ok else 0} passed {0 if ok else 1} failed   (INT8 systolic array {N}x{N}: {NT} tiles, K 1-64, "
            f"bit-exact vs numpy incl. all -128; utilisation {util:.0%} without tile overlap; MLP digits accuracy "
            f"fp32 {q['fp32']:.3f} / int8 {q['int8']:.3f} / int4 {q['int4']:.3f})\n")
    (ROOT / "build" / "acc_tests.txt").write_text(line); print(json.dumps(res["quant"], indent=1)); print(line, end="")

if __name__ == "__main__":
    {"gen": gen, "check": check}[sys.argv[1]]()
