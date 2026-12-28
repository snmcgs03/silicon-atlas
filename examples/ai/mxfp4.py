"""Block-scaled 4-bit floating point: FP4 E2M1 with an OCP MX style shared power-of-two scale (block 32)
and an NVFP4 style FP8-like scale (block 16). Measures the quantisation error (Silicon Atlas, Volume 8).
usage: python3 mxfp4.py      (needs numpy)"""
import numpy as np

E2M1 = np.array([0, 0.5, 1, 1.5, 2, 3, 4, 6], dtype=np.float64)   # magnitudes of FP4 E2M1
GRID = np.concatenate([-E2M1[:0:-1], E2M1])

def to_fp4(x):                                    # round to nearest representable E2M1 value
    return GRID[np.abs(x[..., None] - GRID).argmin(-1)]

def e4m3(s):                                      # round a positive scale to FP8 E4M3 (3 mantissa bits)
    e = np.floor(np.log2(s)); m = np.round(s / 2**e * 8) / 8
    return m * 2**e

def quant(x, block, scale_kind):
    xb = x.reshape(-1, block)
    amax = np.abs(xb).max(1, keepdims=True) + 1e-30
    if scale_kind == "pow2":                      # MX: shared exponent, E8M0
        s = 2.0 ** np.ceil(np.log2(amax / 6))
    else:                                         # NVFP4-like: E4M3 scale (per-tensor FP32 scale omitted here)
        s = e4m3(amax / 6)
    return (to_fp4(xb / s) * s).reshape(x.shape)

rng = np.random.default_rng(0)
x = rng.standard_normal(1 << 16)
x[rng.integers(0, x.size, 64)] *= 20               # a few outliers, as in real activations
def snr(q): return 10 * np.log10((x**2).sum() / ((x - q)**2).sum())
print(f"{'format':<34} {'bits/value':>10} {'SNR dB':>7}")
s = 2.0 ** np.ceil(np.log2(np.abs(x).max() / 6))
print(f"{'FP4, one scale for the tensor':<34} {4.0:10.2f} {snr(to_fp4(x / s) * s):7.1f}")
print(f"{'MXFP4 (block 32, E8M0 scale)':<34} {4 + 8 / 32:10.2f} {snr(quant(x, 32, 'pow2')):7.1f}")
print(f"{'NVFP4-like (block 16, E4M3 scale)':<34} {4 + 8 / 16:10.2f} {snr(quant(x, 16, 'e4m3')):7.1f}")
print(f"{'INT8, one scale for the tensor':<34} {8.0:10.2f} {snr(np.round(x / (np.abs(x).max() / 127)) * (np.abs(x).max() / 127)):7.1f}")
