#!/usr/bin/env bash
# Random multi-hart programs (tools/mp_random.py) on the cluster: every access checked by the testbench
# checkers. Small L1s (default 4 sets = 64 bytes) and a 256-byte shared region make evictions, write-backs,
# upgrades and cache-to-cache transfers constant.
#   usage: tests/run_mp_random.sh [seeds] [harts] [l1-sets] [ops-per-hart] [bus-latency]
set -u
S=${1:-100}; N=${2:-4}; SETS=${3:-4}; OPS=${4:-400}; LAT=${5:-0}
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; OUT=build/mp_random; mkdir -p $OUT
SIM=build/vmp_${N}_${SETS}/vsim
[ -x $SIM ] || verilator --binary --timing -O3 -Wno-fatal -Wno-lint -Wno-style -Wno-MULTIDRIVEN -Wno-UNOPTFLAT \
  -Irtl/mc -Irtl/fpu -Irtl/vec -Irtl/mp --top-module tb_mp -Mdir build/vmp_${N}_${SETS} -o vsim -DNHARTS=$N -DL1_SETS=$SETS \
  tb/tb_mp.sv rtl/mp/*.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv > build/vmp_${N}_${SETS}.log 2>&1 || { echo "Verilator build failed"; exit 1; }
one() {
  s=$1; f=$OUT/r${s}_${N}
  python3 tools/mp_random.py $s $N $OPS > $f.S
  clang --target=riscv32 -march=rv32ima_zicsr -mabi=ilp32 -nostdlib -static -fuse-ld=lld -Wl,--no-relax \
    -T sw/mp/link.ld $f.S -o $f.elf 2>$f.cc.log || { echo "seed $s: BUILD FAILED"; return; }
  llvm-objcopy -O binary $f.elf $f.bin && python3 tools/bin2hex.py $f.bin $f.hex
  r=$($SIM +hex=$f.hex +stats +lat=$LAT +max=2000000 | grep -E "^(PASS|FAIL|TIMEOUT|CHECK|STATS reads)")
  echo "seed $s: $(echo "$r" | grep -E '^(PASS|FAIL|TIMEOUT|CHECK)' | head -1) | $(echo "$r" | sed -n 's/STATS reads checked against the golden memory: \([0-9]*\), atomic operations checked: \([0-9]*\)/\1 \2/p')"
}
export -f one; export OUT N OPS SIM LAT
seq 1 $S | xargs -P "$(nproc)" -I{} bash -c 'one {}' | sort -t' ' -k2 -n > $OUT/results_${N}_${SETS}_${LAT}.txt
grep -v ": PASS" $OUT/results_${N}_${SETS}_${LAT}.txt
p=$(grep -c ": PASS" $OUT/results_${N}_${SETS}_${LAT}.txt)
rd=$(awk -F'|' '{split($2,a," "); r+=a[1]; t+=a[2]} END{print r+0, t+0}' $OUT/results_${N}_${SETS}_${LAT}.txt)
echo "mp-random-${N}h-${SETS}s-lat${LAT}   $p passed $((S - p)) failed   ($S random programs, $N harts x $OPS operations, L1 $((SETS * 16)) bytes, bus latency $LAT; reads and atomics checked: $rd)"
