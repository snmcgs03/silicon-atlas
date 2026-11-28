#!/usr/bin/env python3
"""gen.py : test vectors and ROMs for the Volume 7 RTL (tb/tb_dsp.sv), and the checks on its outputs.

  python3 tools/dsp/gen.py gen      write build/dsp/*.hex (twiddles, FIR taps, stimulus, CRC messages)
  python3 tools/dsp/gen.py check    read build/dsp/*_out.txt from the simulation, compare with numpy / zlib,
                                    write build/dsp_tests.txt and book/data/vol7_rtl.json
"""
import sys, json, zlib, pathlib
import numpy as np
from scipy import signal

ROOT = pathlib.Path(__file__).resolve().parents[2]
B = ROOT / "build" / "dsp"; B.mkdir(parents=True, exist_ok=True)
N, W, TW = 64, 16, 16
NFR = 40                                    # FFT frames
rng = np.random.default_rng(7)

def h16(v):  return f"{int(v) & 0xFFFF:04x}"

def gen():
    # twiddles: {cos, sin} of 2*pi*k/N in Q1.15, cos(0) = 1 saturates to 32767
    k = np.arange(N // 2)
    c = np.clip(np.round(np.cos(2 * np.pi * k / N) * 32768), -32768, 32767)
    s = np.clip(np.round(np.sin(2 * np.pi * k / N) * 32768), -32768, 32767)
    (B / "tw64.hex").write_text("".join(h16(a) + h16(b) + "\n" for a, b in zip(c, s)))
    # FFT stimulus: random complex frames at 1/4 of full scale, plus two tones
    x = (rng.uniform(-0.25, 0.25, (NFR, N)) + 1j * rng.uniform(-0.25, 0.25, (NFR, N)))
    x[0] = 0.5 * np.exp(2j * np.pi * 5 * np.arange(N) / N)                  # a pure tone in bin 5
    x[1] = 0.3 * np.cos(2 * np.pi * 9 * np.arange(N) / N) + 0.2j * np.sin(2 * np.pi * 20 * np.arange(N) / N)
    xi = np.round(x.real * 32768) + 1j * np.round(x.imag * 32768)
    np.save(B / "fft_in.npy", xi)
    (B / "fft_in.hex").write_text("".join(h16(int(v.real)) + h16(int(v.imag)) + "\n" for v in xi.reshape(-1)))
    # FIR: 16-tap low-pass (cut-off 0.2 of Nyquist), taps in Q1.15
    h = np.round(signal.firwin(16, 0.2) * 32768).astype(int)
    (B / "fir16.hex").write_text("".join(h16(v) + "\n" for v in h))
    fx = rng.integers(-32768, 32768, 3000)
    (B / "fir_x.hex").write_text("".join(h16(v) + "\n" for v in fx))
    np.save(B / "fir.npy", np.stack([np.pad(h, (0, 3000 - 16)), fx]))
    # CRC: 200 random messages of 1-64 bytes, as "len byte byte ..." lines
    msgs = [bytes(rng.integers(0, 256, rng.integers(1, 65)).tolist()) for _ in range(200)]
    msgs[0] = b"123456789"                                                  # the standard check value 0xCBF43926
    (B / "crc_in.txt").write_text("".join(f"{len(m)} " + " ".join(f"{b:02x}" for b in m) + f" {zlib.crc32(m):08x}\n" for m in msgs))

def check():
    res = {}
    # FFT: SQNR against the exact FFT / N (the RTL scales by 1/2 per stage)
    xi = np.load(B / "fft_in.npy")
    out = np.loadtxt(B / "fft_out.txt", dtype=int).reshape(-1, 3)
    got = np.zeros((NFR, N), complex)
    nfr = len(out) // N
    for f in range(nfr):
        for idx, re, im in out[f * N:(f + 1) * N]: got[f, idx] = complex(re, im)
    ref = np.fft.fft(xi[:nfr], axis=1) / N
    err = got[:nfr] - ref
    sqnr = 10 * np.log10(np.sum(np.abs(ref[2:]) ** 2) / np.sum(np.abs(err[2:]) ** 2))
    peak = np.unravel_index(np.argmax(np.abs(got[0])), got[0].shape)[0]
    res["fft"] = dict(frames=int(nfr), sqnr_db=round(float(sqnr), 1), max_err_lsb=round(float(np.max(np.abs(err))), 2),
                      tone_bin=int(peak), ok=bool(nfr == NFR and sqnr > 55 and np.max(np.abs(err)) < 4 and peak == 5))
    # CORDIC: error of cos/sin over every 16-bit phase
    co = np.loadtxt(B / "cordic_out.txt", dtype=int).reshape(-1, 3)
    ph = co[:, 0] / 65536 * 2 * np.pi
    amp = 19000 * np.prod([np.sqrt(1 + 2.0 ** (-2 * i)) for i in range(16)])
    e = np.maximum(np.abs(co[:, 1] - amp * np.cos(ph)), np.abs(co[:, 2] - amp * np.sin(ph)))
    res["cordic"] = dict(phases=int(len(co)), amplitude=round(float(amp), 1), max_err_lsb=round(float(e.max()), 2),
                         rms_err_lsb=round(float(np.sqrt(np.mean(e ** 2))), 3), ok=bool(len(co) == 65536 and e.max() < 4))
    # FIR and CRC: the testbench compares bit-exactly and reports counts
    for name in ("fir", "crc"):
        t = (B / f"{name}_out.txt").read_text().split()
        res[name] = dict(checked=int(t[0]), errors=int(t[1]), ok=int(t[1]) == 0 and int(t[0]) > 0)
    (ROOT / "book" / "data" / "vol7_rtl.json").write_text(json.dumps(res, indent=1))
    p = sum(1 for v in res.values() if v["ok"]); f = len(res) - p
    line = (f"dsp-rtl          {p} passed {f} failed   (FFT 64-pt R2SDF {res['fft']['frames']} frames SQNR {res['fft']['sqnr_db']} dB; "
            f"CORDIC all 65,536 phases max error {res['cordic']['max_err_lsb']} LSB; FIR {res['fir']['checked']} outputs bit-exact; "
            f"CRC-32 {res['crc']['checked']} messages vs zlib)\n")
    (ROOT / "build" / "dsp_tests.txt").write_text(line); print(json.dumps(res, indent=1)); print(line, end="")

if __name__ == "__main__":
    {"gen": gen, "check": check}[sys.argv[1]]()
