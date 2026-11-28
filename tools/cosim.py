#!/usr/bin/env python3
"""cosim.py : compare the reference core's retirement trace with Spike's commit log.

For every retired instruction both must agree on the pc, the instruction bits and the value
written to the destination register. The first difference is reported with context; this is
how a co-simulation flow finds a bug in the first instruction that goes wrong, rather than
thousands of instructions later when a test fails.

usage: cosim.py program.elf [isa]       (needs spike on PATH or in ../ext/spike/bin, and build/sim_mc)
"""
import re, subprocess, sys, os, shutil
elf = sys.argv[1]
isa = sys.argv[2] if len(sys.argv) > 2 else "rv32imafdc_zicsr_zicntr_zifencei_zba_zbb_zbc_zbs_zicond"
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spike = shutil.which("spike") or os.path.join(root, "..", "ext", "spike", "bin", "spike")

# --- reference: Spike (it starts in a boot ROM at 0x1000; keep only 0x8000_0000 onwards) ---
log = subprocess.run([spike, "-l", f"--isa={isa}", "-m0x80000000:0x100000", "--log-commits", elf],
                     capture_output=True, text=True, timeout=600).stderr
ref = []
epat = re.compile(r"core\s+0: exception \S+, epc 0x([0-9a-f]+)")
last_commit = False                        # the previous log event was a commit (not an exception)
pat = re.compile(r"core\s+0: (\d) 0x([0-9a-f]+) \(0x([0-9a-f]+)\)")
wpat = re.compile(r"\b([xf])(\d+) +0x([0-9a-f]+)")
started = False                            # Spike runs a boot ROM at 0x1000 first: skip until 0x8000_0000
for line in log.splitlines():
    m = pat.match(line)
    if m and int(m.group(2), 16) == 0x80000000: started = True
    if m and started:
        w = wpat.search(line, m.end())
        rd = (w.group(1) + w.group(2)) if w and w.group(2) != "0" or (w and w.group(1) == "f") else None
        ref.append((int(m.group(2), 16), int(m.group(3), 16), rd, int(w.group(3), 16) if rd else None))
        last_commit = True
        continue
    # A vector instruction that traps part-way has already written vstart, so Spike logs it as a commit
    # and then reports the exception on that same pc. It did not retire: drop it.
    e = epat.match(line)
    if e:
        if last_commit and ref and ref[-1][0] == int(e.group(1), 16): ref.pop()
        last_commit = False

# --- device under test: the RTL, same ELF (converted to a memory image) ---
tmp = f"/tmp/cosim{os.getpid()}"
subprocess.run(["llvm-objcopy", "-O", "binary", elf, tmp + ".bin"], check=True)
subprocess.run(["python3", os.path.join(root, "tools", "bin2hex.py"), tmp + ".bin", tmp + ".hex"], check=True)
# COSIM_SIM: another simulator binary with tb_mc's plusargs (e.g. a Verilator build); default Icarus
sim = os.environ.get("COSIM_SIM", "").split() or ["vvp", "-n", os.path.join(root, "build", "sim_mc")]
th = [l.split()[0] for l in subprocess.run(["llvm-nm", elf], capture_output=True, text=True).stdout.splitlines() if l.endswith(" tohost")]
out = subprocess.run(sim + [f"+hex={tmp}.hex", "+trace", "+max=20000000"]
                     + ([f"+tohost={th[0]}"] if th else []), capture_output=True, text=True).stdout
for x in (".bin", ".hex"): os.remove(tmp + x)
dut = []
tpat = re.compile(r"([0-9a-f]{8}) ([0-9a-f]{8}) p\d(?: ([xf]\d+) ([0-9a-f]{8,16}))?")
for line in out.splitlines():
    for m in tpat.finditer(line):
        rd = m.group(3)
        dut.append((int(m.group(1), 16), int(m.group(2), 16), rd, int(m.group(4), 16) if rd else None))

# Counter, time and identification CSRs legitimately differ between a model and real hardware: compare
# everything about those instructions except the value read.
COUNTERS = {0xB00, 0xB02, 0xB80, 0xB82, 0xC00, 0xC01, 0xC02, 0xC80, 0xC81, 0xC82, 0x344,
            0xF11, 0xF12, 0xF13}          # ... and the implementation ids (vendor, architecture, version)
def is_counter_read(insn):
    return insn & 0x7F == 0x73 and (insn >> 12) & 3 and (insn >> 20) in COUNTERS
n = min(len(ref), len(dut))
for i in range(n):
    r, d = ref[i], dut[i]
    if is_counter_read(r[1]) and r[:3] == d[:3]: continue
    if r != d:
        print(f"DIVERGE at instruction {i}:")
        for j in range(max(0, i - 3), min(n, i + 2)):
            fmt = lambda t: f"pc {t[0]:08x} insn {t[1]:08x}" + (f" {t[2]} = {t[3]:x}" if t[2] else "")
            print(f"  {'>>' if j == i else '  '} spike: {fmt(ref[j])}\n     rtl:   {fmt(dut[j])}")
        sys.exit(1)
# Spike notices the tohost write a few thousand instructions late (it polls), so its trace is
# longer; the RTL must have stopped on its own tohost write and not before Spike's trace ends.
if "TIMEOUT" in out or "PASS" not in out or len(dut) > len(ref):
    print(f"LENGTH: the RTL did not pass, or did not stop (spike {len(ref)}, rtl {len(dut)} instructions)"); sys.exit(1)
print(f"MATCH: {n} instructions identical (pc, instruction, register write)")
