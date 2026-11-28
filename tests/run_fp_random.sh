#!/usr/bin/env bash
# Random floating-point programs, each run on the reference core and on Spike in lock-step.
#   usage: tests/run_fp_random.sh [seeds] [instructions-per-program]
set -u
N=${1:-20}; LEN=${2:-2000}
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; OUT=build/fprand; mkdir -p $OUT
iverilog -g2012 -Irtl/mc -Irtl/fpu -o build/sim_mc tb/tb_mc.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv 2>/dev/null
p=0; f=0; insns=0
for s in $(seq 1 $N); do
  python3 tools/fp_random.py $s $LEN > $OUT/r$s.S
  clang --target=riscv32 -march=rv32imafd_zicsr -mabi=ilp32 -nostdlib -static -fuse-ld=lld -Wl,--no-relax \
        -T tests/link.ld $OUT/r$s.S -o $OUT/r$s.elf || { f=$((f+1)); continue; }
  r=$(python3 tools/cosim.py $OUT/r$s.elf | tail -1)
  case "$r" in MATCH*) p=$((p+1)); insns=$((insns + $(echo "$r" | awk '{print $2}')));; *) f=$((f+1)); echo "seed $s:"; python3 tools/cosim.py $OUT/r$s.elf | head -12;; esac
done
echo "fp-random        $p passed $f failed   ($insns instructions compared against Spike)"
