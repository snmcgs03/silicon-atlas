#!/usr/bin/env bash
# Build the mini kernel, run it on QEMU 'virt' and on the reference core, and require
# both to print exactly the same console output and to exit with success.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT/sw/kernel"
make -s ../../build/kernel/kernel.hex >/dev/null
timeout 60 qemu-system-riscv32 -M virt -bios none -nographic -kernel ../../build/kernel/kernel.elf > ../../build/kernel/qemu.txt
cd "$ROOT"
iverilog -g2012 -Irtl/mc -Irtl/fpu -o build/sim_mc tb/tb_mc.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv 2>/dev/null
vvp -n build/sim_mc +hex=build/kernel/kernel.hex +max=20000000 | grep -v "WARNING\|\$finish" > build/kernel/rtl.txt
grep -q "^PASS" build/kernel/rtl.txt || { echo "kernel: RTL run failed"; exit 1; }
if diff <(grep -v "^PASS" build/kernel/rtl.txt) build/kernel/qemu.txt; then
  echo "kernel             1 passed   0 failed   (QEMU and RTL output identical; $(grep ^PASS build/kernel/rtl.txt))"
else echo "kernel             0 passed   1 failed"; exit 1; fi
