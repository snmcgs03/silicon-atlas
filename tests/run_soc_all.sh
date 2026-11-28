#!/usr/bin/env bash
# Every SoC check of Volume 6. Writes build/soc_tests.txt (one result line per campaign, read by the book).
#   usage: tests/run_soc_all.sh /path/to/riscv-tests
#   needs: Verilator 5, clang/lld; the riscv-tests images from tests/run_mc_tests.sh (build/mc/*.hex)
set -u
RT=$(cd "${1:?usage: run_soc_all.sh /path/to/riscv-tests}" && pwd)
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; OUT=build/soc; mkdir -p $OUT
[ -f build/mc/p-rv32ui-add.hex ] || bash tests/run_mc_tests.sh "$RT" > /dev/null
# PART=rt2|rt4|rnd4|rnd2|prog runs one campaign only (each fits in a 30-minute job); its line replaces the old one
PART=${PART:-all}
RES=build/soc_tests.txt; [ "$PART" = all ] && : > $RES; touch $RES
res() { k=${1%% *}; grep -v "^$k " $RES > $RES.tmp; echo "$1" >> $RES.tmp; mv $RES.tmp $RES; echo "$1"; }
on() { [ "$PART" = all ] || [ "$PART" = "$1" ]; }

# 1. riscv-tests, direct DRAM boot: hart 0 runs the test, the other harts park or run coherence_torture.
#    Small L1s and a small L2 force evictions, back-invalidations and DRAM write-backs.
rt() {   # harts l1 l2 sb label
  export L1_SETS=$2 L2_SETS=$3 SB_DEPTH=$4
  NO_REBUILD= bash tests/run_soc.sh build/mc/p-rv32ui-add.hex $1 dram +max=10 > /dev/null 2>&1      # builds the model
  ls build/mc/*.hex | NO_REBUILD=1 xargs -P "$(nproc)" -I{} bash -c '
    h={}; th=$(llvm-nm ${h%.hex}.elf | awk '"'"'$3=="tohost"{print $1}'"'"')
    r=$(bash tests/run_soc.sh $h '$1' dram +tohost=$th +max=20000000 +stats | grep -E "^(PASS|FAIL|TIMEOUT|CHECK|STATS reads)")
    echo "$(basename $h .hex) $(echo "$r" | grep -E "^(PASS|FAIL|TIMEOUT|CHECK)" | head -1 | cut -c1-110) | $(echo "$r" | sed -n "s/STATS reads checked against the golden memory: \([0-9]*\).*/\1/p")"' \
    | sort > $OUT/rt_$5.log
  grep -v " PASS" $OUT/rt_$5.log
  p=$(grep -c " PASS" $OUT/rt_$5.log); n=$(wc -l < $OUT/rt_$5.log); r=$(awk -F'|' '{s+=$NF} END{print s+0}' $OUT/rt_$5.log)
  res "soc-rt-$5   $p passed $((n - p)) failed   (riscv-tests on the SoC: $1 harts, L1 $(( $2 * 16 )) B, L2 $(( $3 * 16 )) B, store buffer $4; $r reads checked)"
}
on rt2 && rt 2 64 256 4 2h
on rt4 && rt 4 4 16 4 4h-tiny

# 2. random multi-hart programs (tools/mp_random.py), direct DRAM boot
rnd() {  # seeds harts l1 l2 sb ops label
  export L1_SETS=$3 L2_SETS=$4 SB_DEPTH=$5
  NO_REBUILD= bash tests/run_soc.sh build/mc/p-rv32ui-add.hex $2 dram +max=10 > /dev/null 2>&1
  seq 1 $1 | NO_REBUILD=1 xargs -P "$(nproc)" -I{} bash -c '
    s={}; f='$OUT'/rnd_'$7'_$s
    python3 tools/mp_random.py $s '$2' '$6' > $f.S
    clang --target=riscv32 -march=rv32ima_zicsr -mabi=ilp32 -nostdlib -static -fuse-ld=lld -Wl,--no-relax -T sw/mp/link.ld $f.S -o $f.elf 2>/dev/null
    llvm-objcopy -O binary $f.elf $f.bin; python3 tools/bin2hex.py $f.bin $f.hex
    r=$(bash tests/run_soc.sh $f.hex '$2' dram +max=3000000 +stats | grep -E "^(PASS|FAIL|TIMEOUT|CHECK|STATS reads)")
    echo "seed $s: $(echo "$r" | grep -E "^(PASS|FAIL|TIMEOUT|CHECK)" | head -1 | cut -c1-110) | $(echo "$r" | sed -n "s/STATS reads checked against the golden memory: \([0-9]*\), atomic operations checked: \([0-9]*\)/\1 \2/p")"' \
    | sort -t" " -k2 -n > $OUT/rnd_$7.log
  grep -v ": PASS" $OUT/rnd_$7.log
  p=$(grep -c ": PASS" $OUT/rnd_$7.log); rd=$(awk -F'|' '{split($2,a," "); r+=a[1]; t+=a[2]} END{print r+0, t+0}' $OUT/rnd_$7.log)
  res "soc-random-$7   $p passed $(( $1 - p )) failed   ($1 random programs, $2 harts x $6 ops, L1 $(( $3 * 16 )) B, L2 $(( $4 * 16 )) B, store buffer $5; reads and atomics checked: $rd)"
}
on rnd4 && rnd 300 4 4 16 4 400 4h-tiny
on rnd2 && rnd 150 2 64 64 8 600 2h

# 3. programs, booted from flash by the boot ROM (DMA copy, checksum, IPIs)
on prog || { cat $RES; exit 0; }
export L1_SETS=64 L2_SETS=256 SB_DEPTH=4
pp=0; pf=0
for n in 2 4; do
  for p in sw/soc/hello.c sw/soc/dma.c sw/soc/uart.c sw/soc/uart_lb.c sw/soc/spi.c sw/soc/wdt.c sw/soc/gpio.c sw/soc/periph.c sw/soc/dbg.c sw/soc/hpm.c \
           sw/mp/sync.c sw/mp/msgpass.c sw/mp/ipi.c sw/mp/litmus.c sw/mp/sharing.c sw/mp/primes.c; do
    b=$(basename $p .c); extra=""
    [ $b = wdt ] && extra=+wdt_expect          # passes only if the watchdog resets the SoC
    [ $b = dbg ] && extra=+jtag_test           # the JTAG debugger model drives the Debug Module
    bash tests/run_soc.sh $p $n flash +stats $extra +uart_rx=hello_atlas +rx_after=\> +rx_gap=700 > $OUT/prog_${b}_$n.txt 2>&1
    if grep -q "^PASS" $OUT/prog_${b}_$n.txt; then pp=$((pp+1)); s=ok; else pf=$((pf+1)); s=FAILED; fi
    echo "=== $b on $n harts: $s"; grep -vE "^(STATS|PASS|- )" $OUT/prog_${b}_$n.txt | sed 's/^/  /'
  done
done
res "soc-programs   $pp passed $pf failed   (boot from SPI flash + hello, DMA, UART (interrupts, 16550 loopback), SPI NOR (erase, program, XIP), watchdog reset, GPIO, peripheral subsystem (timer, PWM on pads, I2C EEPROM, RTC across clocks), JTAG debug, sync, message passing, IPI, litmus, false sharing, primes on 2 and 4 harts)"
cat $RES
