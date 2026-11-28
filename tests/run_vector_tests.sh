#!/usr/bin/env bash
# Run the riscv-vector-tests suite (built by tests/gen_vector_tests.sh) on the multi-cycle core with
# its vector unit (Zve32f, VLEN = 128). Every test is self-checking: Spike's results are compiled into it.
#   usage: tests/run_vector_tests.sh [regex]          e.g.  tests/run_vector_tests.sh '^vf'
# Uses Verilator when it is installed (about 40x faster than Icarus), Icarus Verilog otherwise.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
PAT=${1:-.}
BIN=build/vtests/bin; OUT=build/vrun; mkdir -p $OUT
[ -d $BIN ] || { echo "no tests: run tests/gen_vector_tests.sh first"; exit 1; }
SRC="tb/tb_mc.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv"
if command -v verilator >/dev/null; then
  verilator --binary --timing -O3 -DBIGMEM -Wno-fatal -Wno-lint -Wno-style -Wno-MULTIDRIVEN -Wno-UNOPTFLAT \
    -Irtl/mc -Irtl/fpu -Irtl/vec --top-module tb_mc -Mdir build/vl_big -o vsim $SRC >build/vl_big.log 2>&1 \
    || { echo "Verilator build failed (build/vl_big.log)"; exit 1; }
  SIM="build/vl_big/vsim"
else
  iverilog -g2012 -DBIGMEM -Irtl/mc -Irtl/fpu -o $OUT/sim $SRC 2>/dev/null || { echo "RTL does not compile"; exit 1; }
  SIM="vvp -n $OUT/sim"
fi

run1() {   # one test: prints "PASS name" or "FAIL name: reason"
  t=$1
  llvm-objcopy -O binary $BIN/$t $OUT/$t.bin && python3 tools/bin2hex.py $OUT/$t.bin $OUT/$t.hex || { echo "FAIL $t: no image"; return; }
  th=$(llvm-nm $BIN/$t | awk '$3=="tohost"{print $1}')
  r=$($SIM +hex=$OUT/$t.hex +tohost=$th +max=60000000 | grep -E "^(PASS|FAIL|TIMEOUT)" | tail -1)
  rm -f $OUT/$t.bin $OUT/$t.hex
  case "$r" in PASS*) echo "PASS $t $r";; *) echo "FAIL $t: $r";; esac
}
export -f run1; export BIN OUT SIM
ls $BIN | grep -E -e "$PAT" | sort | xargs -P "$(nproc)" -I{} bash -c 'run1 {}' > $OUT/results.txt
grep FAIL $OUT/results.txt | sort
p=$(grep -c ^PASS $OUT/results.txt); f=$(grep -c ^FAIL $OUT/results.txt)
fam=$(sed 's/^[A-Z]* \([^ :]*\)-[0-9]*.*/\1/' $OUT/results.txt | sort -u | wc -l)
cyc=$(awk '/^PASS/{gsub(/\(/,"",$4); s+=$4} END{print s+0}' $OUT/results.txt)
echo "vector-tests  $p passed $f failed   ($fam instruction families, $cyc cycles simulated)"
