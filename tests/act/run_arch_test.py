#!/usr/bin/env python3
"""run_arch_test.py : the RISC-V architectural compliance tests (riscv-arch-test 3.x) on the reference core,
with the Sail golden model as the reference, the way RISCOF runs them.

For every test whose conditions this core meets:
  1. compile it once (clang) with this core's model macros (tests/act/v3/model_test.h);
  2. run it on Sail, configured for this core (config/atlas/atlas-mc/sail.json from make_config.py),
     which writes the reference signature;
  3. run it on the RTL (tb/tb_mc.sv), which writes the same region of memory;
  4. the test passes if the two signatures are identical, word for word.

usage: run_arch_test.py ARCH_TEST_3X SAIL_BIN SAIL_JSON SIM [suites...]
  suites: folder names under riscv-test-suite/rv32i_m (default: all that apply to this core)
"""
import os, re, subprocess, sys, concurrent.futures as cf

ACT, SAIL, SAIL_JSON, SIM = (os.path.abspath(a) if i < 3 else a for i, a in enumerate(sys.argv[1:5]))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# pmp32 is left out: in 3.10.0 those tests are unfinished (they use an undefined Vmode symbol and do not
# assemble with any toolchain); PMP is covered by riscv-tests rv32mi and the privileged tests here.
SUITES = sys.argv[5:] or ["I", "M", "A", "C", "F", "D", "B", "Zicond", "Zifencei", "privilege"]
OUT = os.path.join(ROOT, "build", "arch_test"); os.makedirs(OUT, exist_ok=True)
CC = os.environ.get("ACT_CC", "clang-20")

# The ISA string the tests' "check ISA:=regex(...)" conditions are matched against (as in RISCOF's ISA yaml)
ISA = "RV32IMAFDCZicsr_Zifencei_Zicond_Zba_Zbb_Zbc_Zbs"
DUT = {"hw_data_misaligned_support": "False"}
MARCH = "rv32imafdc_zicsr_zifencei_zicond_zba_zbb_zbc_zbs"

def selected(src):
    """macros (-D...) for the first RVTEST_CASE whose checks all hold, or None"""
    for body in re.findall(r'RVTEST_CASE\(\s*\d+\s*,\s*"([^"]*)"', src):
        ok, defs = True, []
        for part in body.replace("//", "").split(";"):
            part = part.strip()
            m = re.match(r"check ISA:=regex\((.*)\)$", part)
            if m:
                ok &= re.match(m.group(1), ISA) is not None
                continue
            m = re.match(r"check (\w+):=(\w+)$", part)
            if m:
                ok &= DUT.get(m.group(1)) == m.group(2)
                continue
            m = re.match(r"def (\w+)=(\w+)$", part)
            if m: defs.append(f"-D{m.group(1)}={m.group(2)}")
        if ok: return defs
    return None

def run(item):
    suite, test = item
    name = os.path.splitext(os.path.basename(test))[0].rstrip(".")
    d = os.path.join(OUT, suite); os.makedirs(d, exist_ok=True)
    elf, ref, dut = (os.path.join(d, name + x) for x in (".elf", ".ref.sig", ".dut.sig"))
    defs = selected(open(test).read())
    if defs is None: return (suite, name, "skip", "")
    env = os.path.join(ACT, "riscv-test-suite", "env")
    cc = [CC, "--target=riscv32", f"-march={MARCH}", "-mabi=ilp32", "-static", "-nostdlib", "-nostartfiles",
          "-fuse-ld=lld", "-mno-relax", "-Wl,--no-relax", "-mcmodel=medany", "-DXLEN=32", "-DFLEN=64",
          f"-I{env}", f"-I{os.path.join(ROOT, 'tests/act/v3')}", "-T", os.path.join(ROOT, "tests/act/v3/link.ld"),
          *defs, test, "-o", elf]
    r = subprocess.run(cc, capture_output=True, text=True)
    if r.returncode: return (suite, name, "build", r.stderr[:300])
    r = subprocess.run([SAIL, "--config", SAIL_JSON, "--test-signature", ref, "--signature-granularity", "4", elf],
                       capture_output=True, text=True, timeout=600)
    if not os.path.exists(ref): return (suite, name, "sail", r.stdout[-300:] + r.stderr[-300:])
    nm = subprocess.run(["llvm-nm", elf], capture_output=True, text=True).stdout
    sym = {l.split()[2]: l.split()[0] for l in nm.splitlines() if len(l.split()) == 3}
    hexf = elf + ".hex"
    subprocess.run(["llvm-objcopy", "-O", "binary", elf, elf + ".bin"], check=True)
    subprocess.run(["python3", os.path.join(ROOT, "tools/bin2hex.py"), elf + ".bin", hexf], check=True)
    out = subprocess.run(SIM.split() + [f"+hex={hexf}", f"+tohost={sym['tohost']}", "+max=20000000",
                                        f"+sig_begin={sym['begin_signature']}", f"+sig_end={sym['end_signature']}",
                                        f"+sig_file={dut}"], capture_output=True, text=True, timeout=1200).stdout
    for f in (elf + ".bin", hexf): os.remove(f)
    if "PASS" not in out: return (suite, name, "dut", out[-200:])
    a, b = open(ref).read().split(), open(dut).read().split()
    if a != b:
        n = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        return (suite, name, "mismatch", f"first differing word {n}: sail {a[n] if n < len(a) else '-'} rtl {b[n] if n < len(b) else '-'} ({len(a)} words)")
    return (suite, name, "pass", f"{len(a)} words")

def folder(s):
    d = os.path.join(ACT, "riscv-test-suite/rv32i_m", s)
    return os.path.join(d, "src") if os.path.isdir(os.path.join(d, "src")) else d
tests = sorted((s, os.path.join(folder(s), f)) for s in SUITES for f in os.listdir(folder(s)) if f.endswith(".S"))
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    res = list(ex.map(run, tests))
summary = {}
for suite, name, st, msg in res:
    summary.setdefault(suite, {}).setdefault(st, 0); summary[suite][st] += 1
    if st not in ("pass", "skip"): print(f"{st.upper():8s} {suite}/{name}: {msg}")
tp = sum(v.get("pass", 0) for v in summary.values()); tf = sum(sum(c for k, c in v.items() if k not in ("pass", "skip")) for v in summary.values())
for s in SUITES:
    v = summary.get(s, {})
    print(f"arch-test {s:10s} {v.get('pass', 0):4d} passed {sum(c for k, c in v.items() if k not in ('pass', 'skip')):3d} failed {v.get('skip', 0):4d} not applicable")
print(f"arch-test        {tp} passed {tf} failed   (riscv-arch-test 3.10.0 against the Sail reference model)")
