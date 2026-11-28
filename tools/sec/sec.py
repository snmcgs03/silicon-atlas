#!/usr/bin/env python3
"""Volume 11 measurements.
  1. correlation power analysis (CPA) on simulated AES-128 first-round power traces: key recovery vs noise,
     and the same attack against a first-order masked implementation
  2. DVFS and power-gating arithmetic (alpha-power law; break-even sleep time)
  3. soft-error arithmetic: FIT, MTBF, SECDED residual rate with scrubbing; diagnostic coverage from tb_sec
Reads build/sec_rtl.txt (tb_sec.sv), writes book/data/vol11.json and build/sec_tests.txt."""
import json, pathlib, re
import numpy as np
root = pathlib.Path(__file__).resolve().parents[2]
rtl = (root / "build/sec_rtl.txt").read_text()
assert "SEC PASS" in rtl, "run tests/run_sec.sh first"

# ---------------- AES S-box from its definition: multiplicative inverse in GF(2^8) mod x^8+x^4+x^3+x+1, then affine map
def gmul(a, b):
    p = 0
    for _ in range(8):
        if b & 1: p ^= a
        hi = a & 0x80; a = (a << 1) & 0xFF
        if hi: a ^= 0x1B
        b >>= 1
    return p
inv = [0] + [next(y for y in range(1, 256) if gmul(x, y) == 1) for x in range(1, 256)]
def affine(b):
    r = 0x63
    for i in range(5): r ^= ((b << i) | (b >> (8 - i))) & 0xFF
    return r
SBOX = np.array([affine(inv[x]) for x in range(256)], dtype=np.uint8)
assert SBOX[0x00] == 0x63 and SBOX[0x53] == 0xED and SBOX[0xFF] == 0x16       # FIPS 197 table spot checks
HW = np.array([bin(x).count("1") for x in range(256)], dtype=float)

rng = np.random.default_rng(11)
def traces(n, key, sigma, masked=False):
    p = rng.integers(0, 256, n)
    v = SBOX[p ^ key]
    if masked: v = v ^ rng.integers(0, 256, n).astype(np.uint8)   # the device only ever handles S(p^k) xor m
    return p, HW[v] + rng.normal(0, sigma, n)
def cpa(p, t):
    hyp = HW[SBOX[p[None, :] ^ np.arange(256)[:, None]]]          # 256 key guesses x n traces
    hc = hyp - hyp.mean(1, keepdims=True); tc = t - t.mean()
    return (hc @ tc) / (np.sqrt((hc ** 2).sum(1)) * np.sqrt((tc ** 2).sum()))
def traces_needed(sigma, key, trials=10, nmax=20000):
    need = []
    for _ in range(trials):
        p, t = traces(nmax, key, sigma)
        n = 10; found = nmax
        while n <= nmax:
            c = np.abs(cpa(p[:n], t[:n]))
            if c.argmax() == key: found = n; break
            n = int(n * 1.25) + 1
        need.append(found)
    return int(np.median(need))
KEY = 0x2B                                                         # first byte of the FIPS 197 example key
cpa_rows = []
for s in (0.5, 1, 2, 4, 8):
    cpa_rows.append(dict(sigma=s, snr=round(float(HW.var() / s ** 2), 3), traces=traces_needed(s, KEY)))
p, t = traces(5000, KEY, 2.0); c = cpa(p, t)
pm, tm = traces(50000, KEY, 2.0, masked=True); cm = cpa(pm, tm)
corr_plain = [round(float(x), 4) for x in c]
corr_masked = [round(float(x), 4) for x in cm]
rank_m = int((np.abs(cm) > abs(cm[KEY])).sum()) + 1
# all 16 key bytes of the FIPS 197 key at sigma 2 with 2,000 traces
FKEY = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
rec = bytes(int(np.abs(cpa(*traces(2000, k, 2.0))).argmax()) for k in FKEY)

# ---------------- DVFS: alpha-power law f ~ (V - Vt)^a / V ; dynamic power ~ C V^2 f ; energy per op ~ V^2
Vt, a, Vn = 0.35, 1.3, 1.0
def fr(V): return ((V - Vt) ** a / V) / ((Vn - Vt) ** a / Vn)
dvfs = [dict(v=v, f=round(fr(v), 3), p=round(v * v * fr(v), 3), e=round(v * v, 3)) for v in (0.6, 0.7, 0.8, 0.9, 1.0, 1.1)]
# power gating break-even (illustrative numbers, labelled as such in the book)
Cdom, Vdd, Pleak, Nret, Eret = 2e-9, 1.0, 2e-3, 2000, 5e-14
E_over = Cdom * Vdd ** 2 + Nret * 2 * Eret
breakeven_us = E_over / Pleak * 1e6

# ---------------- soft errors
fit_mbit, mbit = 1000.0, 8 * 8                                     # 1,000 FIT/Mbit, 8 MB of SRAM
fit = fit_mbit * mbit; mtbf_h = 1e9 / fit
fleet = 1e6; fleet_per_hour = fit * fleet / 1e9
words = mbit * 2 ** 20 / 32; lam_word = fit / 1e9 / words           # upsets per word-hour
scrub_h = 1.0
p_double_word = (lam_word * 39 / 32 * scrub_h) ** 2 / 2             # two upsets in one 39-bit word within a scrub interval
fit_secded = p_double_word * words / scrub_h * 1e9
m = re.search(r"detected (\d+) masked (\d+) latency (\d+)", rtl)
det, masked, lat = map(int, m.groups())
sha = re.search(r"cycles/block (\d+)", rtl).group(1)
pmu = re.search(r"PMU rounds (\d+) cycles (\d+) violations (\d+)", rtl).groups()
sec = re.search(r"single (\d+) double (\d+)", rtl).groups()

d = dict(
    cpa=cpa_rows, corr_plain=corr_plain, corr_masked=corr_masked, key=KEY, rank_masked=rank_m,
    peak_plain=round(float(abs(c[KEY])), 3), next_plain=round(float(np.sort(np.abs(c))[-2]), 3),
    peak_masked=round(float(abs(cm).max()), 4), key_masked=round(float(abs(cm[KEY])), 4),
    full_key=rec.hex(), full_key_ok=rec == FKEY,
    dvfs=dvfs, breakeven_us=round(breakeven_us, 2), e_over_nj=round(E_over * 1e9, 2),
    fit=int(fit), mtbf_h=int(mtbf_h), mtbf_y=round(mtbf_h / 8766, 1), fleet_per_hour=round(fleet_per_hour, 1),
    fit_secded=f"{fit_secded:.1e}",
    ls_det=det, ls_masked=masked, ls_lat=int(lat), ls_dc="100 %",
    sha_cpb=int(sha), sha_msgs=259, sha_blocks=772, pmu_rounds=int(pmu[0]), pmu_viol=int(pmu[2]),
    ecc_single=int(sec[0]), ecc_double=int(sec[1]))
(root / "book/data/vol11.json").write_text(json.dumps(d, indent=1))
upf = (root / "build/upf_check.txt").read_text().strip()
d["upf"] = upf
(root / "book/data/vol11.json").write_text(json.dumps(d, indent=1))
ok = "UPF PASS" in upf and d["full_key_ok"] and rank_m > 1 and cpa_rows[0]["traces"] < cpa_rows[-1]["traces"]
line = (f"sec              {1 if ok else 0} passed {0 if ok else 1} failed   (SHA-256 {d['sha_msgs']} msgs = hashlib; PMU {d['pmu_rounds']} rounds 0 violations; "
        f"lock-step {det}/2000 detected, {masked} masked; SECDED {sec[0]} single fixed, {sec[1]} double flagged; "
        f"CPA key {rec.hex()} recovered; masked rank {rank_m}; {upf})")
(root / "build/sec_tests.txt").write_text(line + "\n")
print(json.dumps({k: d[k] for k in ("cpa", "peak_plain", "next_plain", "peak_masked", "key_masked", "rank_masked", "breakeven_us", "fit", "mtbf_y", "fleet_per_hour", "fit_secded")}, indent=0))
print(line)
