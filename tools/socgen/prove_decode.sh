#!/usr/bin/env bash
# prove_decode.sh [generated top] : SAT proof that the generated mask decode equals the hand-written decode for all
# 2^32 addresses (formal/fv_decode.sv). A deliberately wrong mask (MUTATE=1) must give a counterexample.
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd); cd "$ROOT"
TOP=${1:-build/socgen/atlas/rtl/soc_top.sv}; OUT=build/socgen/fv; mkdir -p $OUT
grep -E "localparam logic \[(NS-1:0|NS\*32-1:0)\] +(SEN|SBASE|SMASK)" $TOP | sed 's/NS\*32-1/12*32-1/; s/NS-1/11/; s/^ *//' > $OUT/decode_params.svh
[ -n "${MUTATE:-}" ] && sed -i "0,/32'h0000_0FFF/s//32'h0000_1FFF/" $OUT/decode_params.svh    # debug slot one bit too wide
SV2V=${SV2V:-$ROOT/../ext/sv2v-Linux/sv2v}
$SV2V -I$OUT rtl/soc/soc_apb_decode.sv formal/fv_decode.sv --top fv_decode > $OUT/fv_decode.v || exit 1
yosys -p "read_verilog $OUT/fv_decode.v; hierarchy -top fv_decode; proc; flatten; opt; sat -prove ok 1 -show-inputs -verify" > $OUT/sat.log 2>&1
rc=$?; grep -E "SUCCESS|proof did fail|\\\\a +" $OUT/sat.log | head -4
exit $rc
