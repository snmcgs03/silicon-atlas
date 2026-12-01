#!/usr/bin/env bash
# Volume 17 (Design Verification): run every example. Writes build/dv_tests.txt.
#   executed : simulated with Verilator 5 and must print PASS
#   bugcatch : the layered testbench must FAIL on the FIFO with a planted bug (-DDV_BUG)
#   formal   : the FIFO properties must be proved by Yosys for 20 cycles from reset, and refuted on the buggy FIFO
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; mkdir -p build/dv
OUT=build/dv_tests.txt; : > $OUT
V="verilator --binary --timing -Wno-fatal -Wno-lint -Wno-style"
pass=0; total=0
run() {  # name, top, files...
  local n=$1 top=$2; shift 2; total=$((total+1))
  if $V "$@" --top-module $top -Mdir build/dv/$n -o sim > build/dv/$n.log 2>&1 && build/dv/$n/sim > build/dv/$n.out 2>&1 && grep -q "^PASS" build/dv/$n.out; then
    pass=$((pass+1)); echo "executed $n PASS" >> $OUT; else echo "executed $n FAIL" >> $OUT; fi
}
run types dv_types tb/dv/dv_types.sv
run oop dv_oop tb/dv/dv_oop.sv
run threads dv_threads tb/dv/dv_threads.sv
run tb_fifo dv_tb_fifo rtl/dv/dv_fifo.sv tb/dv/dv_tb_fifo.sv
for s in 2 3 4 5; do build/dv/tb_fifo/sim +seed=$s | grep -q "^PASS" && pass=$((pass+1)); total=$((total+1)); done
cyc=$(grep -o 'checked [0-9]*' build/dv/tb_fifo.out | awk '{print $2}')
# the same testbench against the planted bug must fail
total=$((total+1))
if $V -DDV_BUG rtl/dv/dv_fifo.sv tb/dv/dv_tb_fifo.sv --top-module dv_tb_fifo -Mdir build/dv/bug -o sim > build/dv/bug.log 2>&1; then
  build/dv/bug/sim > build/dv/bug.out 2>&1
  if grep -q "^FAIL" build/dv/bug.out; then pass=$((pass+1)); echo "bugcatch PASS $(grep -c ERROR build/dv/bug.out) mismatches" >> $OUT; else echo "bugcatch FAIL" >> $OUT; fi
fi
# formal: prove on the good FIFO, refute on the buggy one
fp() { yosys -q -p "read_verilog -sv -formal $1 rtl/dv/dv_fifo.sv tb/dv/dv_fifo_props.sv; prep -top dv_fifo_formal -flatten; async2sync; sat -verify -prove-asserts -seq 20 -set-at 1 rst 1 -prove-skip 1 -set-init-zero dv_fifo_formal" > build/dv/formal$2.log 2>&1; }
total=$((total+2))
fp "" good && { pass=$((pass+1)); echo "formal good PROVED 20" >> $OUT; } || echo "formal good FAIL" >> $OUT
if ! fp "-DDV_BUG" bug && grep -q "proof did fail" build/dv/formalbug.log; then pass=$((pass+1)); echo "formal bug REFUTED" >> $OUT; else echo "formal bug FAIL" >> $OUT; fi
echo "cycles $cyc" >> $OUT
echo "pass $pass" >> $OUT; echo "total $total" >> $OUT
cat $OUT
