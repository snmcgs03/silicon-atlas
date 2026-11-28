#!/usr/bin/env bash
# Volume 0: lint every RTL block with Verilator -Wall, then run tb/vol0/tb_v0.sv (every block against a
# reference model). Writes build/vol0_tests.txt and build/vol0_lint.txt.
cd "$(dirname "$0")/.."; mkdir -p build
TOPS="v0_rca v0_cla v0_ks v0_booth v0_prio v0_barrel v0_lfsr v0_seqdet v0_secded_enc v0_secded_dec v0_rr_arb v0_sync_fifo v0_async_fifo v0_rst_sync v0_atlas8"
nw=0
for t in $TOPS; do
  w=$(verilator --lint-only -Wall lint/vol0.vlt rtl/vol0/*.sv --top-module $t 2>&1 | grep -E "^%(Warning|Error)" | grep -vc Exiting)
  [ "$w" != 0 ] && { echo "lint: $t has $w findings"; verilator --lint-only -Wall lint/vol0.vlt rtl/vol0/*.sv --top-module $t 2>&1 | head; }
  nw=$((nw + w))
done
nt=$(echo $TOPS | wc -w)
if [ $nw = 0 ]; then r="$nt passed 0 failed"; else r="0 passed $nt failed"; fi
echo "vol0-lint        $r   (Verilator -Wall on every Volume 0 module: $nw findings after lint/vol0.vlt)" | tee build/vol0_lint.txt
verilator --binary --timing -Wno-fatal -Wno-lint -Wno-UNOPTFLAT -O2 --top-module tb_v0 -Mdir build/vol0 \
  rtl/vol0/*.sv tb/vol0/tb_v0.sv > build/vol0_build.log 2>&1 || { echo "build failed"; tail build/vol0_build.log; exit 1; }
build/vol0/Vtb_v0 | tee build/vol0_run.log | grep -E "^(PASS|FAIL)"
p=$(grep -c "^PASS" build/vol0_run.log); f=$(grep -c "^FAIL" build/vol0_run.log)
n=$(awk '/^(PASS|FAIL)/{s+=$3} END{print s}' build/vol0_run.log)
echo "vol0-rtl         $p passed $f failed   (Volume 0 blocks against reference models: adders, Booth, priority encoder, barrel shifter, SECDED, LFSR, FSM, arbiter, FIFOs, async FIFO, Atlas-8; $n checks)" | tee build/vol0_tests.txt
