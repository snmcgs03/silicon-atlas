#!/usr/bin/env bash
# Lock-step comparison of the multi-cycle core with Spike on every riscv-tests program built by
# tests/run_mc_tests.sh (p environment). Usage: tests/run_cosim.sh   (after run_mc_tests.sh)
cd "$(dirname "$0")/.."
iverilog -g2012 -Irtl/mc -Irtl/fpu -o build/sim_mc tb/tb_mc.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv 2>/dev/null
# Known, legal differences (both behaviours are allowed by the specification):
#   ma_fetch: Spike lets software clear misa.C (and then requires 4-byte alignment);
#             this core's misa is read-only, so the test takes a different (also passing) path.
KNOWN=" p-rv32mi-ma_fetch.elf "
p=0; f=0; k=0; insns=0
for e in build/mc/p-*.elf; do
  case "$KNOWN" in *" $(basename $e) "*) k=$((k+1)); continue;; esac
  r=$(python3 tools/cosim.py "$e" 2>&1 | tail -1)
  case "$r" in MATCH*) p=$((p+1)); insns=$((insns + $(echo "$r" | awk '{print $2}')));; *) f=$((f+1)); echo "$(basename $e): $r";; esac
done
echo "cosim            $p passed $f failed   ($insns instructions compared against Spike; $k known legal difference)"
