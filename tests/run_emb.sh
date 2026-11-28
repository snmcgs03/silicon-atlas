#!/usr/bin/env bash
# Volume 14: the Atlas RTOS on QEMU virt and on the RTL SoC (Verilator), plus the device-tree check.
# Writes build/rtos/{qemu,rtl,dts}.txt, build/emb_tests.txt and book/data/vol14.json. The RTL run takes minutes.
cd "$(dirname "$0")/.."; mkdir -p build/rtos
CC="clang --target=riscv32 -march=rv32ima_zicsr_zifencei -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax"
$CC -O2 -g -ffreestanding -fno-builtin -Wno-empty-body -DNHARTS=1 -Isw/mp -T sw/mp/link.ld sw/mp/crt0.S sw/mp/runtime.c \
  sw/rtos/atlas_rtos.c -o build/rtos/rtos_q.elf || exit 1
timeout 120 qemu-system-riscv32 -M virt -bios none -nographic -kernel build/rtos/rtos_q.elf > build/rtos/qemu.txt 2>&1
[ -n "${SKIP_RTL:-}" ] || bash tests/run_soc.sh sw/rtos/atlas_rtos.c 2 dram +max=60000000 > build/rtos/rtl.txt 2>&1
# device tree: generate for 2 harts, compile, decompile, count the nodes Linux needs
python3 tools/opensbi/gen_dts.py 2 > build/rtos/atlas.dts && dtc -q -I dts -O dtb -o build/rtos/atlas.dtb build/rtos/atlas.dts \
  && dtc -q -I dtb -O dts build/rtos/atlas.dtb > build/rtos/atlas_back.dts \
  && n=$(grep -cE "compatible = " build/rtos/atlas_back.dts) && b=$(stat -c %s build/rtos/atlas.dtb) \
  && echo "DTS PASS: $n compatible nodes, $b-byte DTB" > build/rtos/dts.txt || echo "DTS FAIL" > build/rtos/dts.txt
python3 tools/emb/emb.py
