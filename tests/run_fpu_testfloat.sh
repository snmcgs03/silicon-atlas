#!/usr/bin/env bash
# Verify rtl/fpu against Berkeley TestFloat (the standard reference for IEEE 754 hardware).
#   usage: tests/run_fpu_testfloat.sh /path/to/testfloat_gen [quick]
# For every operation and every rounding mode, TestFloat's level-1 vectors (all combinations
# of its interesting operand patterns, built with RISC-V's NaN and conversion rules) are run
# through the RTL. Three-operand fused multiply-add has 6.1 million level-1 cases per mode;
# the first 100,000 plus 100,000 random level-2 cases are used. 'quick' caps every list.
set -u
GEN=${1:?usage: run_fpu_testfloat.sh /path/to/testfloat_gen [quick]}; QUICK=${2:-}
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; OUT=build/fpu; mkdir -p $OUT
FSRC="tb/tb_fpu.sv rtl/fpu/fpu.sv rtl/fpu/fpu_unpack.sv rtl/fpu/fpu_round.sv"
if command -v verilator >/dev/null; then                 # about 40x faster than Icarus
  verilator --binary --timing -O3 -Wno-fatal -Wno-lint -Wno-style -Irtl/fpu --top-module tb_fpu -Mdir $OUT/vl -o vsim \
    $FSRC > $OUT/vl.log 2>&1 || { echo "Verilator build failed"; exit 1; }
  FSIM=$OUT/vl/vsim
else
  iverilog -g2012 -Irtl/fpu -o $OUT/sim $FSRC 2>/dev/null; FSIM="vvp -n $OUT/sim"
fi
RMS=(rnear_even rminMag rmin rmax rnear_maxMag)
# function  op fmt nops ires iin uns w64 [rounding-mode dependent]
TESTS="
f32_add 0 0 2 0 0 0 0 1
f32_sub 1 0 2 0 0 0 0 1
f32_mul 2 0 2 0 0 0 0 1
f32_div 3 0 2 0 0 0 0 1
f32_sqrt 4 0 1 0 0 0 0 1
f32_mulAdd 5 0 3 0 0 0 0 1
f64_add 0 1 2 0 0 0 0 1
f64_sub 1 1 2 0 0 0 0 1
f64_mul 2 1 2 0 0 0 0 1
f64_div 3 1 2 0 0 0 0 1
f64_sqrt 4 1 1 0 0 0 0 1
f64_mulAdd 5 1 3 0 0 0 0 1
f32_eq 14 0 2 1 0 0 0 0
f32_lt 15 0 2 1 0 0 0 0
f32_le 16 0 2 1 0 0 0 0
f64_eq 14 1 2 1 0 0 0 0
f64_lt 15 1 2 1 0 0 0 0
f64_le 16 1 2 1 0 0 0 0
f32_to_i32 18 0 1 1 0 0 0 1
f32_to_ui32 18 0 1 1 0 1 0 1
f64_to_i32 18 1 1 1 0 0 0 1
f64_to_ui32 18 1 1 1 0 1 0 1
f32_to_i64 18 0 1 1 0 0 1 1
f32_to_ui64 18 0 1 1 0 1 1 1
f64_to_i64 18 1 1 1 0 0 1 1
f64_to_ui64 18 1 1 1 0 1 1 1
i32_to_f32 19 0 1 0 1 0 0 1
ui32_to_f32 19 0 1 0 1 1 0 1
i32_to_f64 19 1 1 0 1 0 0 0
ui32_to_f64 19 1 1 0 1 1 0 0
i64_to_f32 19 0 1 0 1 0 1 1
ui64_to_f32 19 0 1 0 1 1 1 1
i64_to_f64 19 1 1 0 1 0 1 1
ui64_to_f64 19 1 1 0 1 1 1 1
f64_to_f32 20 0 1 0 0 0 0 1
f32_to_f64 20 1 1 0 0 0 0 0
"
total=0; totbad=0
while read -r f op fmt nops ires iin uns w64 rmdep; do
  [ -z "$f" ] && continue
  modes="0 1 2 3 4"; [ "$rmdep" = 0 ] && modes=0
  for m in $modes; do
    v=$OUT/$f.$m.txt
    # RISC-V's float-to-integer conversions raise inexact (softfloat's exact = true): ask TestFloat for that.
    ex=""; [ "$ires" = 1 ] && [ "$op" = 18 ] && ex=-exact
    if [ "$nops" = 3 ] || [ -n "$QUICK" ]; then
      { $GEN $ex -${RMS[$m]} $f | head -100000; $GEN $ex -${RMS[$m]} -seed $((m+7)) -forever $f | head -100000; } > $v
    else
      $GEN $ex -${RMS[$m]} $f > $v
    fi
    r=$($FSIM +vec=$v +op=$op +fmt=$fmt +rm=$m +nops=$nops +ires=$ires +iin=$iin +uns=$uns +w64=$w64 | tee $OUT/$f.$m.log | grep RESULT)
    cnt=$(echo "$r" | sed -E 's/.*: ([0-9]+) vectors, ([0-9]+) mismatches/\1 \2/')
    set -- $cnt; total=$((total+$1)); totbad=$((totbad+$2))
    printf "%-14s %-13s %8d vectors %6d mismatches\n" $f ${RMS[$m]} $1 $2
    rm -f $v
  done
done <<< "$TESTS"
echo "testfloat        $((total-totbad)) passed $totbad failed   (vectors)"
