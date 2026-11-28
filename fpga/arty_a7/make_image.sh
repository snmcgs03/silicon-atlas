#!/usr/bin/env bash
# make_image.sh program.c : build a program for the Arty A7 SoC (1 hart, 256 KiB RAM, UART at 115200 baud with a
# 50 MHz clock) and its flash image (build/fpga/app.flash.bin) for build.tcl's write_cfgmem (flash offset 4 MiB).
set -e
cd "$(dirname "$0")/../.."; mkdir -p build/fpga
P=${1:?usage: make_image.sh program.c}
clang --target=riscv32 -march=rv32ima_zicsr_zifencei -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax \
  -O2 -ffreestanding -fno-builtin -Wno-empty-body -DNHARTS=1 -DUART_DIV=27 -Isw/mp -Isw/soc -T sw/fpga/link_256k.ld \
  sw/mp/crt0.S sw/mp/runtime.c $P -o build/fpga/app.elf
llvm-objcopy -O binary build/fpga/app.elf build/fpga/app.bin
python3 tools/mkflash.py build/fpga/app.bin build/fpga/app.flash.hex
python3 - <<'P'
import struct
words = [int(l, 16) for l in open("build/fpga/app.flash.hex") if l.strip()]
open("build/fpga/app.flash.bin", "wb").write(b"".join(struct.pack("<I", w) for w in words))
P
mkdir -p build/soc
clang --target=riscv32 -march=rv32ima_zicsr_zifencei -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax \
  -T sw/soc/bootrom.ld sw/soc/bootrom.S -o build/soc/bootrom.elf
llvm-objcopy -O binary build/soc/bootrom.elf build/soc/bootrom.bin && python3 tools/bin2hex.py build/soc/bootrom.bin build/soc/bootrom.hex
echo "build/fpga/app.flash.bin: $(stat -c %s build/fpga/app.flash.bin) bytes, for flash offset 0x400000"
