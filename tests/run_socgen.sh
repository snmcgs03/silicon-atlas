#!/usr/bin/env bash
# Run one program on a generated SoC (Volume 6, chapter "An SoC generator").
#   usage: tests/run_socgen.sh configs/socgen/NAME.yaml program.c [plusargs...]
# Generates build/socgen/NAME (tools/socgen/socgen.py), builds the model from its soc.f, the boot ROM and the
# program against its soc_map.h and link.ld, and boots the way the configuration says (flash or dram).
set -u
CFG=${1:?usage: run_socgen.sh config.yaml program.c [plusargs]}; P=${2:?program}; shift 2
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
python3 tools/socgen/socgen.py "$CFG" > /dev/null || { python3 tools/socgen/socgen.py "$CFG"; exit 1; }
NAME=$(python3 -c "import yaml,sys;print(yaml.safe_load(open(sys.argv[1]))['name'])" "$CFG")
G=build/socgen/$NAME; . $G/build.env
M=$G/model
# rebuild when the generated top, any RTL/IP/testbench source is newer than the model
[ -z "${NO_REBUILD:-}" ] && [ -x $M/vsim ] && [ -n "$(find rtl ip tb $G/rtl -newer $M/vsim -type f 2>/dev/null | head -1)" ] && rm -rf $M
[ -x $M/vsim ] || verilator --binary --timing -O3 --build-jobs 2 -Wno-fatal -Wno-lint -Wno-style -Wno-MULTIDRIVEN -Wno-UNOPTFLAT \
  --top-module tb_soc -Mdir $M -o vsim -DNHARTS=$HARTS -DL1_SETS=$L1_SETS -DL2_SETS=$L2_SETS -DSB_DEPTH=$SB_DEPTH \
  -f $G/soc.f tb/bus_checkers.sv tb/soc_models.sv tb/jtag_bfm.sv tb/i2c_eeprom.sv tb/tb_soc.sv > $M.log 2>&1 \
  || { echo "Verilator build failed ($M.log)"; exit 1; }
CC="clang --target=riscv32 -march=rv32ima_zicsr_zifencei -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax"
INC="-include $G/sw/soc_map.h"
$CC $INC -T sw/soc/bootrom.ld sw/soc/bootrom.S -o $G/bootrom.elf && llvm-objcopy -O binary $G/bootrom.elf $G/bootrom.bin &&
  python3 tools/bin2hex.py $G/bootrom.bin $G/bootrom.hex || exit 1
b=$(basename "$P" | sed 's/\.[cS]$//'); ELF=$G/$b.elf
$CC -O2 -g -ffreestanding -fno-builtin -Wno-empty-body $INC -DNHARTS=$HARTS -Isw/mp -Isw/include -T $G/sw/link.ld \
  sw/mp/crt0.S sw/mp/runtime.c "$P" -o $ELF || exit 1
llvm-objcopy -O binary $ELF ${ELF%.elf}.bin; IMG=${ELF%.elf}.hex; python3 tools/bin2hex.py ${ELF%.elf}.bin $IMG
if [ "$BOOT" = flash ]; then python3 tools/mkflash.py ${IMG%.hex}.bin ${IMG%.hex}.flash.hex; A="+flash=${IMG%.hex}.flash.hex"
else A="+dram=$IMG"; fi              # no flash: the boot ROM goes to RAM without the strap pin
MBOX=$(python3 -c "import json;c=json.load(open('$G/config.json'));print('%08x' % (int(c['ram_base'])+int(c['ram_size'])-0x10000))")
$M/vsim +rom=$G/bootrom.hex $A +lat=${LAT:-20} +mbox=$MBOX "$@"
