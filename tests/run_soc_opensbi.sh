#!/usr/bin/env bash
# Boot OpenSBI on the SoC (Volume 6): device tree from tools/opensbi/gen_dts.py, OpenSBI's generic platform built
# as fw_payload with clang, the S-mode SBI test program sw/opensbi/payload.c as the payload. The SoC boots it from
# DRAM (strap) by default, or from SPI flash with BOOT=flash (the boot ROM copies 400 KB through XIP: slower).
#   usage: tests/run_soc_opensbi.sh [harts (1 or 2)]      needs: ../ext/opensbi (v1.5.1), dtc, clang/lld
set -u
N=${1:-2}; BOOT=${BOOT:-dram}
cd "$(dirname "$0")/.."; ROOT=$PWD; OUT=build/opensbi; mkdir -p $OUT
OSBI=${OPENSBI_DIR:-$ROOT/../ext/opensbi}
CC="clang --target=riscv32 -march=rv32ima_zicsr_zifencei -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax -O2 -ffreestanding"
$CC -DNHARTS=$N -T sw/opensbi/payload.ld sw/opensbi/payload.S sw/opensbi/payload.c -o $OUT/payload_$N.elf || exit 1
llvm-objcopy -O binary $OUT/payload_$N.elf $OUT/payload_$N.bin
python3 tools/opensbi/gen_dts.py $N > $OUT/atlas_$N.dts && dtc -q -I dts -O dtb -o $OUT/atlas_$N.dtb $OUT/atlas_$N.dts || exit 1
rm -rf $OUT/o$N
make -s -C $OSBI -j2 LLVM=1 PLATFORM=generic PLATFORM_RISCV_XLEN=32 PLATFORM_RISCV_ISA=rv32ima_zicsr_zifencei \
  PLATFORM_RISCV_ABI=ilp32 FW_TEXT_START=0x80000000 FW_PAYLOAD=y FW_PAYLOAD_OFFSET=0x60000 \
  FW_PAYLOAD_FDT_ADDR=0x800F0000 FW_PAYLOAD_PATH=$ROOT/$OUT/payload_$N.bin FW_FDT_PATH=$ROOT/$OUT/atlas_$N.dtb \
  FW_JUMP=n FW_DYNAMIC=n O=$ROOT/$OUT/o$N > $OUT/build_$N.log 2>&1 || { echo "OpenSBI build failed ($OUT/build_$N.log)"; exit 1; }
F=$OUT/o$N/platform/generic/firmware/fw_payload
cp $F.elf $OUT/fw_payload_$N.elf; llvm-objcopy -O binary $F.elf $OUT/fw_payload_$N.bin
python3 tools/bin2hex.py $OUT/fw_payload_$N.bin $OUT/fw_payload_$N.hex
bash tests/run_soc.sh $OUT/fw_payload_$N.hex $N $BOOT +max=200000000 +stats > $OUT/run_$N.txt 2>&1
cat $OUT/run_$N.txt | grep -v "^BUSCHECK\|^STATS\|^- "
if grep -q "^PASS" $OUT/run_$N.txt && grep -q "all SBI checks passed" $OUT/run_$N.txt; then r="1 passed 0 failed"; else r="0 passed 1 failed"; fi
c=$(grep -o "^PASS ([0-9]* cycles" $OUT/run_$N.txt | grep -o "[0-9]*")
echo "soc-opensbi-${N}h    $r   (OpenSBI 1.5.1 generic platform + S-mode payload: BASE DBCN TIME IPI HSM SRST, $N hart(s), boot from $BOOT, ${c:-?} cycles)"
