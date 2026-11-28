#!/usr/bin/env bash
# The SMP programs of Volume 5 (sw/mp) on the multi-core cluster and on QEMU. Each program is built for
# 1, 2 and 4 harts and must pass (exit code 0, printed results) on the RTL, with all testbench checkers
# running, and on qemu-system-riscv32 -M virt -smp N (an independent model of the same machine).
#   usage: tests/run_mp_programs.sh [harts ...]        (default: 1 2 4)
#   LAT=<n> (default 10): clocks per bus transaction, so misses and cache-to-cache transfers cost time.
#   QEMU's cycle counts are not cycles of any real machine: only its results are compared.
#   needs: clang/lld, Verilator 5, qemu-system-riscv32 8+
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; OUT=build/mp_sw; mkdir -p $OUT
HARTS=${*:-"1 2 4"}; LAT=${LAT:-10}
PROGS="sync msgpass ipi litmus sharing primes"
CC="clang --target=riscv32 -march=rv32ima_zicsr -mabi=ilp32 -O2 -nostdlib -ffreestanding -fno-builtin -static
    -fuse-ld=lld -Wl,--no-relax -Wno-empty-body -Isw/mp -T sw/mp/link.ld"
pass=0; fail=0
for n in $HARTS; do
  SIM=build/vmp_${n}_64/vsim
  [ -x $SIM ] || verilator --binary --timing -O3 -Wno-fatal -Wno-lint -Wno-style -Wno-MULTIDRIVEN -Wno-UNOPTFLAT \
    -Irtl/mc -Irtl/fpu -Irtl/vec -Irtl/mp --top-module tb_mp -Mdir build/vmp_${n}_64 -o vsim -DNHARTS=$n -DL1_SETS=64 \
    tb/tb_mp.sv rtl/mp/*.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv > build/vmp_${n}_64.log 2>&1 || { echo "Verilator build failed"; exit 1; }
  for p in $PROGS; do
    [ $p = litmus ] && [ $n -lt 2 ] && continue
    e=$OUT/${p}_$n
    $CC -DNHARTS=$n sw/mp/crt0.S sw/mp/runtime.c sw/mp/$p.c -o $e.elf || { echo "BUILD FAILED $p"; fail=$((fail+1)); continue; }
    llvm-objcopy -O binary $e.elf $e.bin && python3 tools/bin2hex.py $e.bin $e.hex
    $SIM +hex=$e.hex +stats +lat=$LAT +max=100000000 > $e.rtl.txt 2>&1
    timeout 120 qemu-system-riscv32 -M virt -smp $n -m 128M -bios none -kernel $e.elf -nographic > $e.qemu.txt 2>&1
    q=$?
    r=$(grep -E "^(PASS|FAIL|TIMEOUT|CHECK)" $e.rtl.txt | head -1)
    if [[ $r == PASS* ]] && [ $q -eq 0 ]; then pass=$((pass+1)); s=ok; else fail=$((fail+1)); s="FAILED (rtl: $r; qemu exit $q)"; fi
    echo "=== $p on $n harts: $s"
    grep -vE "^(STATS|PASS|- |CHECK)" $e.rtl.txt | sed 's/^/  rtl:  /'
    grep -E "^STATS (harts|reads)" $e.rtl.txt | sed 's/^/  rtl:  /'
    grep -v cycles $e.qemu.txt | sed 's/^/  qemu: /'
  done
done
echo "mp-programs      $pass passed $fail failed   (sw/mp programs on $HARTS harts, bus latency $LAT: RTL with all checkers, and QEMU virt)"
