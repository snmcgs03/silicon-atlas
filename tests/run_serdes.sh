#!/usr/bin/env bash
# Volume 10: lint and test the PCS RTL (8b/10b, PRBS), then the link measurements (tools/serdes/serdes.py).
# Writes build/serdes_rtl.txt, build/serdes_tests.txt, book/data/vol10.json.
cd "$(dirname "$0")/.."; mkdir -p build
for t in pcs_enc8b10b pcs_dec8b10b pcs_prbs; do
  n=$(verilator --lint-only -Wall lint/serdes.vlt rtl/serdes/serdes_pcs.sv --top-module $t 2>&1 | grep -E "^%(Warning|Error)" | grep -vc Exiting)
  [ "$n" != 0 ] && { echo "lint: $t"; exit 1; }
done
verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style --top-module tb_serdes -Mdir build/serdes \
  rtl/serdes/serdes_pcs.sv tb/tb_serdes.sv > build/serdes_build.log 2>&1 || { echo "build failed"; exit 1; }
build/serdes/Vtb_serdes | grep SERDES | tee build/serdes_rtl.txt
python3 tools/serdes/serdes.py | tail -1
