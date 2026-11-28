#!/usr/bin/env bash
# Volume 6: clock/reset unit and APB clock-domain crossing in real time, then the structural CDC check on the
# bridge (must pass) and on a design with planted mistakes (must fail). Writes build/clkrst_tests.txt.
cd "$(dirname "$0")/.."; mkdir -p build
for t in cr_rst_sync cr_clk_gate cr_clk_div cr_clk_mux cr_rst_seq cr_apb_cdc; do
  n=$(verilator --lint-only -Wall -Wno-DECLFILENAME rtl/soc/soc_clkrst.sv --top-module $t 2>&1 | grep -c "^%Warning")
  [ "$n" != 0 ] && { echo "lint: $t"; exit 1; }
done
verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style --top-module tb_clkrst -Mdir build/clkrst \
  rtl/soc/soc_clkrst.sv tb/tb_clkrst.sv > build/clkrst_build.log 2>&1 || { echo "build failed"; exit 1; }
build/clkrst/Vtb_clkrst | grep CLKRST > build/clkrst_rtl.txt
python3 tools/cdc/cdc_check.py cdc_demo "a_clk=A,b_clk=B" rtl/soc/soc_clkrst.sv rtl/cdc/cdc_examples.sv > build/cdc_demo.txt
python3 tools/cdc/cdc_check.py cdc_bad "a_clk=A,b_clk=B" rtl/cdc/cdc_examples.sv > build/cdc_bad.txt
cat build/clkrst_rtl.txt; tail -1 build/cdc_demo.txt; tail -1 build/cdc_bad.txt
ok=1; grep -q "CLKRST PASS" build/clkrst_rtl.txt || ok=0; grep -q "PASS" build/cdc_demo.txt || ok=0
grep -q "LOGIC 1, UNSYNC 8; FAIL" build/cdc_bad.txt || ok=0
c=$(grep -o "[0-9]* checks" build/clkrst_rtl.txt)
echo "clkrst           $ok passed $((1-ok)) failed   (reset sync, ICG, divider, glitch-free mux, reset sequencer, APB CDC: $c; CDC check: bridge clean, 3 planted mistakes found)" > build/clkrst_tests.txt
cat build/clkrst_tests.txt
