#!/usr/bin/env bash
# The 217 official riscv-tests on the multi-core cluster (rtl/mp, Volume 5). Hart 0 runs each test while
# the other harts park in the test environment's own loop (env/p: RISCV_MULTICORE_DISABLE) or, in the paging
# environment (env/v), run riscv-tests' coherence_torture: no-op AMOs and loads on random lines. Every
# access goes through the coherent L1s, and the testbench checkers (golden memory, single writer,
# data value) run on every clock.
#   usage: tests/run_mp_tests.sh /path/to/riscv-tests [harts] [l1-sets] [bus-latency]
#   needs: the images built by tests/run_mc_tests.sh (build/mc/*.hex), Verilator 5
set -u
RT=${1:?usage: run_mp_tests.sh /path/to/riscv-tests [harts] [l1-sets]}; N=${2:-2}; SETS=${3:-64}; LAT=${4:-0}
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
[ -f build/mc/p-rv32ui-add.hex ] || bash tests/run_mc_tests.sh "$RT" > /dev/null
SIM=build/vmp_${N}_${SETS}/vsim
[ -x $SIM ] || verilator --binary --timing -O3 -Wno-fatal -Wno-lint -Wno-style -Wno-MULTIDRIVEN -Wno-UNOPTFLAT \
  -Irtl/mc -Irtl/fpu -Irtl/vec -Irtl/mp --top-module tb_mp -Mdir build/vmp_${N}_${SETS} -o vsim \
  -DNHARTS=$N -DL1_SETS=$SETS tb/tb_mp.sv rtl/mp/*.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv > build/vmp_${N}_${SETS}.log 2>&1 \
  || { echo "Verilator build failed (build/vmp_${N}_${SETS}.log)"; exit 1; }
one() {
  h=$1; th=$(llvm-nm "${h%.hex}.elf" | awk '$3=="tohost"{print $1}')
  r=$($SIM +hex=$h +max=20000000 +tohost=$th +stats +lat=$LAT | grep -E "^(PASS|FAIL|TIMEOUT|CHECK|STATS reads)")
  echo "$(basename $h .hex) $(echo "$r" | grep -E '^(PASS|FAIL|TIMEOUT|CHECK)' | head -1 | cut -c1-120) | $(echo "$r" | sed -n 's/STATS reads checked against the golden memory: \([0-9]*\).*/\1/p')"
}
export -f one; export SIM LAT
ls build/mc/*.hex | xargs -P "$(nproc)" -I{} bash -c 'one {}' | sort > build/mp_tests_${N}_${SETS}_${LAT}.log
grep -v " PASS" build/mp_tests_${N}_${SETS}_${LAT}.log
p=$(grep -c " PASS" build/mp_tests_${N}_${SETS}_${LAT}.log); n=$(wc -l < build/mp_tests_${N}_${SETS}_${LAT}.log)
r=$(awk -F'|' '{s+=$NF} END{print s+0}' build/mp_tests_${N}_${SETS}_${LAT}.log)
echo "mp-tests-${N}h-${SETS}s-lat${LAT}   $p passed $((n - p)) failed   (riscv-tests on $N harts, L1 $((SETS * 16)) bytes each, bus latency $LAT; $r reads checked against the golden memory)"
