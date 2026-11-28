#!/usr/bin/env bash
# Build the SoC model and run one program on it (Volume 6).
#   usage: tests/run_soc.sh program.c [harts] [boot: flash|dram] [extra plusargs...]
#   The program is built with the SMP runtime (sw/mp) for 0x8000_0000; with boot=flash it is packed into the
#   flash image (tools/mkflash.py) and the boot ROM copies it to DRAM with the DMA engine.
#   Environment: L1_SETS (64), L2_SETS (256), SB_DEPTH (4), LAT (20, DRAM latency).
set -u
P=${1:?usage: run_soc.sh program.c [harts] [flash|dram] [plusargs]}; N=${2:-2}; BOOT=${3:-flash}; shift $(( $# < 3 ? $# : 3 ))
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; OUT=build/soc; mkdir -p $OUT
L1=${L1_SETS:-64}; L2=${L2_SETS:-256}; SB=${SB_DEPTH:-4}; LAT=${LAT:-20}
M=$OUT/v_${N}_${L1}_${L2}_${SB}${OPENOCD:+_ocd}
# OPENOCD=1: JTAG pins driven by OpenOCD over remote_bitbang (TCP 9823) instead of the testbench's BFM
EXTRA=""; [ -n "${OPENOCD:-}" ] && EXTRA="-DOPENOCD $ROOT/tb/jtag_dpi.cc -CFLAGS -I$ROOT/ip/pulp/riscv-dbg/tb"
# rebuild when any RTL, IP or testbench source is newer than the model
# (NO_REBUILD=1: campaigns that run many simulations in parallel build once and then set it)
[ -z "${NO_REBUILD:-}" ] && [ -x $M/vsim ] && [ -n "$(find rtl ip tb -newer $M/vsim -type f 2>/dev/null | head -1)" ] && rm -rf $M
[ -x $M/vsim ] || verilator --binary --timing -O3 --build-jobs 2 -Wno-fatal -Wno-lint -Wno-style -Wno-MULTIDRIVEN -Wno-UNOPTFLAT \
  --top-module tb_soc -Mdir $M -o vsim -DNHARTS=$N -DL1_SETS=$L1 -DL2_SETS=$L2 -DSB_DEPTH=$SB \
  $EXTRA -f rtl/soc/soc.f tb/bus_checkers.sv tb/soc_models.sv tb/jtag_bfm.sv tb/i2c_eeprom.sv tb/tb_soc.sv > $M.log 2>&1 \
  || { echo "Verilator build failed ($M.log)"; exit 1; }
CC="clang --target=riscv32 -march=rv32ima_zicsr_zifencei -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax"
[ -f $OUT/bootrom.hex ] && [ $OUT/bootrom.hex -nt sw/soc/bootrom.S ] || {
  $CC -T sw/soc/bootrom.ld sw/soc/bootrom.S -o $OUT/bootrom.elf && llvm-objcopy -O binary $OUT/bootrom.elf $OUT/bootrom.bin &&
  python3 tools/bin2hex.py $OUT/bootrom.bin $OUT/bootrom.hex; }
case "$P" in
  *.hex) IMG=$P; ELF=${P%.hex}.elf;;
  *) b=$(basename "$P" | sed 's/\.[cS]$//'); ELF=$OUT/${b}_$N.elf
     $CC -O2 -g -ffreestanding -fno-builtin -Wno-empty-body -DNHARTS=$N -Isw/mp -Isw/include -T sw/mp/link.ld sw/mp/crt0.S sw/mp/runtime.c "$P" -o $ELF || exit 1
     llvm-objcopy -O binary $ELF ${ELF%.elf}.bin; IMG=${ELF%.elf}.hex; python3 tools/bin2hex.py ${ELF%.elf}.bin $IMG;;
esac
[ -n "${BUILD_ONLY:-}" ] && { [ "$BOOT" = flash ] && python3 tools/mkflash.py ${IMG%.hex}.bin ${IMG%.hex}.flash.hex; exit 0; }   # model and image only
if [ "$BOOT" = flash ]; then python3 tools/mkflash.py ${IMG%.hex}.bin ${IMG%.hex}.flash.hex; A="+flash=${IMG%.hex}.flash.hex"
else A="+dram=$IMG +boot=dram"; fi
$M/vsim +rom=$OUT/bootrom.hex $A +lat=$LAT "$@"
