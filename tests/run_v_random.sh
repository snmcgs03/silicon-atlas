#!/usr/bin/env bash
# Random vector programs (tools/v_random.py), each run on the core and on Spike (as Zve32f, VLEN = 128)
# in lock-step; the whole vector register file is read back into x registers every few instructions.
#   usage: tests/run_v_random.sh [seeds] [vector-instructions-per-program] [vm /path/to/riscv-tests]
#   vm: the programs run in U mode under Sv32 with demand paging (riscv-tests env/v), so vector
#       accesses take page faults part-way through and resume at vstart.
set -u
N=${1:-20}; LEN=${2:-300}; MODE=${3:-bare}; RT=${4:-../ext/riscv-tests}
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; OUT=build/vrand; mkdir -p $OUT
ISA=rv32imafdc_zicsr_zicntr_zifencei_zve32f_zvl128b
CA="--target=riscv32 -march=rv32gcv -mabi=ilp32"
if command -v verilator >/dev/null; then
  verilator --binary --timing -O3 -Wno-fatal -Wno-lint -Wno-style -Wno-MULTIDRIVEN -Wno-UNOPTFLAT \
    -Irtl/mc -Irtl/fpu -Irtl/vec --top-module tb_mc -Mdir build/vl -o vsim \
    tb/tb_mc.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv >build/vl.log 2>&1 || { echo "Verilator build failed"; exit 1; }
  export COSIM_SIM=build/vl/vsim
else
  iverilog -g2012 -Irtl/mc -Irtl/fpu -o build/sim_mc tb/tb_mc.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv 2>/dev/null
fi
if [ "$MODE" = vm ]; then
  RT=$(cd "$RT" && pwd); OUT=build/vrand_vm; mkdir -p $OUT
  VINC="-I$RT/env/v -I$RT/env -I$ROOT/tests/include"
  # The environment is built without V, so the kernel never touches vector state. It also delegates
  # illegal-instruction and misaligned traps to its S-mode handler, where the test's FILTER_TRAP records
  # and skips them (env/v sends them to M mode, which ends the test).
  sed 's/(1 << CAUSE_USER_ECALL) |/(1 << CAUSE_USER_ECALL) | (1 << CAUSE_ILLEGAL_INSTRUCTION) | (1 << CAUSE_MISALIGNED_LOAD) | (1 << CAUSE_MISALIGNED_STORE) |/' \
    $RT/env/v/vm.c > $OUT/vm.c
  for f in $OUT/vm.c $RT/env/v/string.c $RT/env/v/entry.S; do
    b=$(basename $f); clang --target=riscv32 -march=rv32imafdc_zicsr_zifencei -mabi=ilp32 -mcmodel=medany -O2 \
      -fno-builtin -ffreestanding -std=gnu99 -DENTROPY=0x5eed $VINC -c $f -o $OUT/env_${b%.*}.o || exit 1
  done
fi
one() {
  s=$1
  if [ "$MODE" = vm ]; then
    python3 tools/v_random.py $s $LEN vm > $OUT/r$s.S
    python3 tools/vasm_fix.py $OUT/r$s.S $OUT/r$s.fixed.S $CA $VINC
    clang $CA $VINC -nostdlib -static -fuse-ld=lld -Wl,--no-relax -T tests/link_v.ld $OUT/r$s.fixed.S \
      $OUT/env_vm.o $OUT/env_string.o $OUT/env_entry.o -o $OUT/r$s.elf 2>$OUT/r$s.log || { echo "seed $s: BUILD"; return; }
  else
    python3 tools/v_random.py $s $LEN > $OUT/r$s.S
    python3 tools/vasm_fix.py $OUT/r$s.S $OUT/r$s.fixed.S $CA                # illegal register choices as .word
    clang $CA -nostdlib -static -fuse-ld=lld -Wl,--no-relax -T tests/link.ld $OUT/r$s.fixed.S -o $OUT/r$s.elf \
      || { echo "seed $s: BUILD"; return; }
  fi
  r=$(python3 tools/cosim.py $OUT/r$s.elf $ISA)
  echo "seed $s: $(echo "$r" | tail -1)"; case "$r" in MATCH*) ;; *) echo "$r" | head -14;; esac
}
export -f one; export OUT LEN CA ISA MODE VINC=${VINC:-}
seq 1 $N | xargs -P "$(nproc)" -I{} bash -c 'one {}' > $OUT/results.txt
grep -v "MATCH" $OUT/results.txt
p=$(grep -c "MATCH" $OUT/results.txt); f=$((N - p))
n=$(awk '/MATCH/{s+=$4} END{print s+0}' $OUT/results.txt)
echo "v-random$( [ $MODE = vm ] && echo '-vm' || echo '   ')      $p passed $f failed   ($n instructions compared against Spike)"
