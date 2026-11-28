#!/usr/bin/env bash
# prove_plic.sh : SAT proof that the PLIC's tree arbiter (rtl/soc/soc_plic_arb.sv) equals the source-by-source chain
# for all 2^158 inputs (formal/fv_plic_arb.sv); MUTATE=1 makes ties go to the higher source number: must fail.
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd); cd "$ROOT"; OUT=build/socgen/fv; mkdir -p $OUT
SV2V=${SV2V:-$ROOT/../ext/sv2v-Linux/sv2v}; SRC=rtl/soc/soc_plic_arb.sv
[ -n "${MUTATE:-}" ] && { sed 's/if (p\[k + s\] > p\[k\])/if (p[k + s] >= p[k])/' $SRC > $OUT/arb_mut.sv; SRC=$OUT/arb_mut.sv; }
$SV2V $SRC formal/fv_plic_arb.sv --top fv_plic_arb > $OUT/fv_plic_arb.v || exit 1
yosys -p "read_verilog $OUT/fv_plic_arb.v; hierarchy -top fv_plic_arb; proc; flatten; opt; sat -prove ok 1 -verify" > $OUT/plic_sat.log 2>&1
rc=$?; grep -E "SUCCESS|proof did fail" $OUT/plic_sat.log | head -2; exit $rc
