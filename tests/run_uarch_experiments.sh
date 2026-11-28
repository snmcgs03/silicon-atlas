#!/usr/bin/env bash
# Volume 4 measurements. Writes build/exp/*.txt, which the book quotes.
#   predictors.txt  the p5 pipeline with each branch predictor (hello, CoreMark RV32I)
#   caches.txt      the multi-cycle core with a 10-cycle memory and different caches
#   tlb.txt         the mini kernel on the multi-cycle core with and without a TLB
#   model.txt       trace-driven superscalar / out-of-order models on the same programs
# Needs build/hello.hex, build/coremark1/cm-rv32im_zicsr.hex (ITER=1),
# build/coremark/cm-rv32i_zicsr.hex (ITER=2) and build/kernel/kernel.hex.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; mkdir -p build/exp
MC="-Irtl/fpu rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv"
P5="tb/tb_p5.sv rtl/p5/p5_core.sv rtl/rv_csr.sv rtl/rv_decode.sv rtl/rv_alu.sv rtl/rv_regfile.sv rtl/rv_lsu.sv"

# ---- branch predictors on the pipeline ----
for bp in 0 1 2 3; do
  iverilog -g2012 -DBP=$bp -o build/exp/p5_$bp $P5 2>/dev/null
  for prog in hello:build/hello.hex coremark:build/coremark/cm-rv32i_zicsr.hex; do
    echo "$prog ${prog%%:*}: $(vvp -n build/exp/p5_$bp +hex=${prog#*:} +max=20000000 | grep '^BP=')"
  done
done > build/exp/predictors.txt

# ---- caches on the multi-cycle core, memory latency 10 clocks ----
for cfg in "none" "16 1" "64 1" "256 1" "128 2"; do
  set -- $cfg
  if [ "$1" = none ]; then def=""; name="no-cache"; else def="-DCACHE_SETS=$1 -DCACHE_WAYS=$2"; name="sets$1-ways$2"; fi
  iverilog -g2012 -Irtl/mc $def -o build/exp/mc_$name tb/tb_mc.sv $MC 2>/dev/null
  progs="hello:build/hello.hex"
  [ "$name" != no-cache ] && progs="$progs coremark:build/coremark1/cm-rv32im_zicsr.hex"
  for prog in $progs; do
    r=$(vvp -n build/exp/mc_$name +hex=${prog#*:} +lat=10 +max=60000000 | grep -E "^(PASS|FAIL|memory reads)" | tr '\n' ' ')
    echo "cache $name ${prog%%:*}: $r"
  done
done > build/exp/caches.txt

# ---- TLB: the mini kernel (every S/U access is translated) ----
for n in 0 4 8 16; do
  iverilog -g2012 -Irtl/mc -DTLB=$n -o build/exp/mc_tlb$n tb/tb_mc.sv $MC 2>/dev/null
  echo "tlb $n: $(vvp -n build/exp/mc_tlb$n +hex=build/kernel/kernel.hex +max=20000000 | grep -E '^(PASS|FAIL)')"
done > build/exp/tlb.txt

# ---- trace-driven superscalar / out-of-order models ----
iverilog -g2012 -Irtl/mc -o build/sim_mc tb/tb_mc.sv $MC 2>/dev/null
{ for prog in hello:build/hello.hex coremark:build/coremark1/cm-rv32im_zicsr.hex; do
    vvp -n build/sim_mc +hex=${prog#*:} +trace +max=60000000 > build/exp/trace_${prog%%:*}.txt
    echo "== ${prog%%:*}"; python3 tools/uarch_model.py build/exp/trace_${prog%%:*}.txt
  done; } > build/exp/model.txt
cat build/exp/*.txt
