#!/usr/bin/env bash
# AXI4 crossbar (rtl/soc/soc_xbar.sv): lint, then 2x2 random traffic for several seeds (tb/tb_xbar.sv).
# Writes build/xbar.txt.
cd "$(dirname "$0")/.."; mkdir -p build
w=$(verilator --lint-only -Wall lint/waivers.vlt rtl/soc/soc_xbar.sv --top-module soc_xbar 2>&1 | grep -E "^%(Warning|Error)" | grep -vc Exiting)
rm -rf build/xbar
verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style -Wno-UNOPTFLAT --top-module tb_xbar -Mdir build/xbar \
  rtl/soc/soc_xbar.sv tb/bus_checkers.sv tb/tb_xbar.sv > build/xbar_build.log 2>&1 || { echo "build failed"; exit 1; }
p=0; f=0; tot=0
for seed in 1 2 3 4 5; do
  out=$(build/xbar/Vtb_xbar +verilator+seed+$seed 2>&1)
  line=$(echo "$out" | grep "^XBAR"); echo "seed $seed: $line"
  if echo "$line" | grep -q PASS && ! echo "$out" | grep -q "CHECK FAILED"; then p=$((p+1)); else f=$((f+1)); fi
  tot=$((tot + $(echo "$line" | sed 's/.*: \([0-9]*\) transactions.*/\1/')))
done
[ "$w" != 0 ] && f=$((f+1))
echo "xbar             $p passed $f failed   (AXI4 crossbar 2x2: $tot random transactions over 5 seeds, out-of-order and interleaved responses, AXI checkers on all 4 ports; lint $w findings)" | tee build/xbar.txt
