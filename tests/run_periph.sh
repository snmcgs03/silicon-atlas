#!/usr/bin/env bash
# Volume 6/4: peripheral subsystem. Generate registers, lint, run the class-based testbench with power-aware
# simulation and code coverage, then a negative run with the isolation cells removed (must fail).
# Writes build/periph_rtl.txt, build/periph_cov.txt, build/periph_tests.txt.
cd "$(dirname "$0")/.."; mkdir -p build
python3 tools/regs/regs.py
RTL="rtl/soc/soc_clkrst.sv rtl/periph/gen/timer_regs.sv rtl/periph/gen/i2c_regs.sv rtl/periph/gen/rtc_regs.sv rtl/periph/gen/pinmux_regs.sv rtl/periph/ps_periph.sv"
n=$(verilator --lint-only -Wall -Wno-DECLFILENAME $RTL --top-module ps_top 2>&1 | grep -c "^%Warning")
[ "$n" != 0 ] && { echo "lint: ps_top"; exit 1; }
F="tb/gen/periph_ral.sv rtl/vol0/v0_atlas8.sv rtl/sec/sec_blocks.sv $RTL tb/tb_periph.sv"
verilator --cc --exe --build --timing -O2 -DATLAS_PA_SIM --coverage-line --coverage-toggle -Wno-fatal -Wno-lint -Wno-style \
  --top-module tb_periph -Mdir build/periph $F $PWD/tb/cpp/cov_main.cpp > build/periph_build.log 2>&1 || { echo "build failed"; exit 1; }
rm -f build/coverage.dat build/logs/coverage.dat
(cd build && periph/Vtb_periph) | grep -E "PERIPH|PA |COV|FAIL" > build/periph_rtl.txt
mv build/coverage.dat build/periph_cov.dat
verilator_coverage --write-info build/periph_cov.info build/periph_cov.dat > /dev/null 2>&1
python3 - <<'PY' > build/periph_cov.txt
import re, collections
lf = collections.Counter(); lh = collections.Counter(); f = None
for l in open("build/periph_cov.info"):
    if l.startswith("SF:"): f = l[3:].strip()
    elif l.startswith("DA:") and f and "rtl/periph" in f:
        n, h = l[3:].split(",")[:2]; lf[f] += 1; lh[f] += int(h) > 0
T = sum(lf.values()); H = sum(lh.values())
for k in sorted(lf): print(f"  {k.split('rtl/periph/')[-1]:24s} {lh[k]:4d} / {lf[k]:4d} points  {100*lh[k]/lf[k]:5.1f} %")
print(f"CODE coverage rtl/periph (line + toggle points): {H} / {T} = {100*H/T:.1f} %")
PY
verilator --binary --timing -O2 -DATLAS_PA_SIM -DATLAS_NO_ISO -Wno-fatal -Wno-lint -Wno-style --top-module tb_periph -Mdir build/periph_noiso $F > /dev/null 2>&1
build/periph_noiso/Vtb_periph | grep -E "PA |isolation held" > build/periph_noiso.txt
cat build/periph_rtl.txt build/periph_cov.txt build/periph_noiso.txt
ok=1; grep -q "PERIPH PASS" build/periph_rtl.txt || ok=0; grep -q "isolation held" build/periph_noiso.txt || ok=0
chk=$(grep -o "[0-9]* checks" build/periph_rtl.txt); cov=$(grep -o "([0-9.]* %)" build/periph_rtl.txt | head -1); code=$(grep -o "= [0-9.]* %" build/periph_cov.txt)
echo "periph           $ok passed $((1-ok)) failed   (timer/PWM, I2C+EEPROM, RTC across clocks, pin mux; class-based env $chk, functional coverage $cov, code coverage ${code#= }; isolation removed -> caught)" > build/periph_tests.txt
cat build/periph_tests.txt
