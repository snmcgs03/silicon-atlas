#!/usr/bin/env bash
# Build OpenSBI 1.5.1 and Linux 6.12 for RV32, with a one-file initramfs, and boot them on QEMU's virt machine.
# Then build this folder's two drivers as modules against that kernel. Silicon Atlas, Volume 31.
# Tested on Ubuntu 24.04 (x86-64), also inside WSL. Needs about 6 GB of disk and 30 to 60 minutes on 2 cores.
#   sudo apt install -y gcc-riscv64-linux-gnu qemu-system-misc device-tree-compiler flex bison bc libssl-dev libelf-dev git curl make
#   bash examples/linux/build_and_boot.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
W="$HOME/rv32linux"; mkdir -p "$W"; cd "$W"
X="ARCH=riscv CROSS_COMPILE=riscv64-linux-gnu-"

# 1. OpenSBI for RV32 (QEMU ships only the 64-bit firmware)
[ -d opensbi ] || git clone -q --depth 1 --branch v1.5.1 https://github.com/riscv-software-src/opensbi.git
make -C opensbi -j"$(nproc)" CROSS_COMPILE=riscv64-linux-gnu- PLATFORM=generic PLATFORM_RISCV_XLEN=32 \
     PLATFORM_RISCV_ISA=rv32imac_zicsr_zifencei PLATFORM_RISCV_ABI=ilp32 > opensbi.log

# 2. the kernel source and a tiny init built with the kernel's own nolibc
[ -d linux ] || git clone -q --depth 1 --branch v6.12 https://github.com/torvalds/linux.git
mkdir -p initramfs
riscv64-linux-gnu-gcc -Os -march=rv32ima -mabi=ilp32 -static -nostdlib -fno-stack-protector -fno-asynchronous-unwind-tables \
     -I linux/tools/include/nolibc -include nolibc.h -o initramfs/init "$HERE/init.c"
printf 'dir /dev 755 0 0\nnod /dev/console 600 0 0 c 5 1\ndir /proc 755 0 0\nfile /init %s 755 0 0\n' "$W/initramfs/init" > initramfs/list

# 3. configure and build
make -C linux $X rv32_defconfig > /dev/null
linux/scripts/config --file linux/.config --set-str INITRAMFS_SOURCE "$W/initramfs/list"
make -C linux $X olddefconfig > /dev/null
make -C linux $X -j"$(nproc)" Image > kernel.log
make -C linux $X modules_prepare > /dev/null
cp linux/vmlinux.symvers linux/Module.symvers

# 4. boot: two harts, 128 MiB; init prints the CPU and memory, then powers off
qemu-system-riscv32 -M virt -smp 2 -m 128M -nographic \
     -bios opensbi/build/platform/generic/firmware/fw_dynamic.bin \
     -kernel linux/arch/riscv/boot/Image -append "console=ttyS0 earlycon=sbi" | tee boot.log

# 5. the drivers, as modules
rm -rf mod && cp -r "$HERE" mod
make -C linux $X M="$W/mod" W=1 modules
ls -l mod/*.ko
