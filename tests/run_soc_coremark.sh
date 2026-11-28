#!/usr/bin/env bash
# CoreMark on the Volume 6 SoC, 1 hart, booted from DRAM, under several memory-system configurations.
# Iterations/Sec printed by CoreMark = CoreMark/MHz (CLINT mtime counts one per clock; see sw/coremark/core_portme.c).
# Short runs (ITER iterations): not certifiable scores. Writes build/soc_coremark.txt.
#   usage: tests/run_soc_coremark.sh [ITER]
set -u
ITER=${1:-1}; ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; OUT=build/soc; mkdir -p $OUT
CM=${CM:-../ext/coremark}
CC="clang --target=riscv32 -march=rv32ima_zicsr_zifencei -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax"
ELF=$OUT/coremark_1.elf
$CC -O2 -ffreestanding -fno-builtin -Wno-empty-body -DNHARTS=1 -Isw/mp -Isw/coremark -I$CM \
  -DPERFORMANCE_RUN=1 -DITERATIONS=$ITER -DFLAGS_STR='"-O2 rv32ima"' -DMAIN_HAS_NOARGC=1 -Dmain=cm_main -DUART_WAIT \
  -T sw/mp/link.ld sw/mp/crt0.S sw/mp/runtime.c sw/soc/coremark_main.c \
  $CM/core_list_join.c $CM/core_main.c $CM/core_matrix.c $CM/core_state.c $CM/core_util.c \
  sw/coremark/core_portme.c sw/coremark/ee_printf.c sw/coremark/libc.c -o $ELF || exit 1
llvm-objcopy -O binary $ELF ${ELF%.elf}.bin; python3 tools/bin2hex.py ${ELF%.elf}.bin ${ELF%.elf}.hex
res=""; pass=0; fail=0
for cfg in "64 256 20" "64 256 60" "16 256 20" "64 64 20"; do
  set -- $cfg
  log=$OUT/coremark_l1_$1_l2_$2_lat_$3.log
  [ -n "${PARSE_ONLY:-}" ] || L1_SETS=$1 L2_SETS=$2 LAT=$3 bash tests/run_soc.sh ${ELF%.elf}.hex 1 dram > $log 2>&1
  # CoreMark/MHz = iterations / (ticks / 10^6); ticks = clocks (CLINT mtime). The only error CoreMark reports on a
  # short run is "Must execute for at least 10 secs"; the result is valid when the three CRCs equal the
  # performance-run reference values (list e714, matrix 1fd7, state 8e3a) and the testbench reports PASS.
  t=$(grep -m1 "Total ticks" $log | awk '{print $NF}')
  s=$(awk -v t="${t:-0}" -v i="$ITER" 'BEGIN { if (t > 0) printf "%.3f", i * 1e6 / t; else print "?" }')
  ok=$(( $(grep -c "crclist       : 0xe714\|crcmatrix     : 0x1fd7\|crcstate      : 0x8e3a" $log) == 3 && $(grep -c "^PASS" $log) == 1 ))
  grep -m1 "^HPM" $log
  echo "L1 $(( $1 * 16 )) B, L2 $(( $2 * 16 )) B, DRAM latency $3: CoreMark/MHz ${s:-?}  ($t clocks) $( [ "$ok" = 1 ] && echo valid || echo INVALID)"
  [ "$ok" = 1 ] && pass=$((pass+1)) || fail=$((fail+1))
  res="$res L1 $(( $1 * 16 ))B/L2 $(( $2 * 16 ))B/lat $3: ${s:-?};"
done
echo "soc-coremark     $pass passed $fail failed   (CoreMark/MHz, 1 hart, $ITER iteration(s), checksums validated:$res)" | tee build/soc_coremark.txt
