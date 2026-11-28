#!/usr/bin/env bash
# Volume 8: lint the systolic array, run 200 INT8 tiles (tb/tb_acc.sv) and compare with numpy (tools/acc/acc.py),
# plus the quantisation study and roofline numbers. Writes build/acc_tests.txt and book/data/vol8.json.
cd "$(dirname "$0")/.."; mkdir -p build/acc
n=$(verilator --lint-only -Wall lint/acc.vlt rtl/acc/acc_systolic.sv --top-module acc_systolic 2>&1 | grep -E "^%(Warning|Error)" | grep -vc Exiting)
[ "$n" != 0 ] && { verilator --lint-only -Wall lint/acc.vlt rtl/acc/acc_systolic.sv --top-module acc_systolic 2>&1 | head; exit 1; }
python3 tools/acc/acc.py gen
verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style --top-module tb_acc -Mdir build/accsim \
  rtl/acc/acc_systolic.sv tb/tb_acc.sv > build/acc_build.log 2>&1 || { echo "build failed"; tail build/acc_build.log; exit 1; }
build/accsim/Vtb_acc | tail -1 && python3 tools/acc/acc.py check | tail -1
