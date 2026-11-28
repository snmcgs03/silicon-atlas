#!/usr/bin/env bash
# Official rv32ui and rv32mi tests on the Volume 4 pipeline (rtl/p5), once per branch predictor.
#   usage: tests/run_p5_tests.sh /path/to/riscv-tests
set -u
RT=${1:?usage: run_p5_tests.sh /path/to/riscv-tests}
ROOT=$(cd "$(dirname "$0")/.." && pwd); OUT=$ROOT/build/p5; mkdir -p "$OUT"; cd "$ROOT"
SRC="tb/tb_p5.sv rtl/p5/p5_core.sv rtl/rv_csr.sv rtl/rv_decode.sv rtl/rv_alu.sv rtl/rv_regfile.sv rtl/rv_lsu.sv"
CC="clang --target=riscv32 -march=rv32i_zicsr -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax"
UI="simple add addi and andi auipc beq bge bgeu blt bltu bne jal jalr lb lbu lh lhu lw ld_st lui or ori sb sh sw st_ld sll slli slt slti sltiu sltu sra srai srl srli sub xor xori"
MI="csr mcsr illegal ma_addr ma_fetch sbreak scall"
mkdir -p "$OUT/env_strong/p"; cp "$RT"/env/p/* "$OUT/env_strong/p/"; cp "$RT"/env/encoding.h "$OUT/env_strong/"
sed -i -e 's/\.weak mtvec_handler;//' -e 's/\.weak stvec_handler;//' "$OUT/env_strong/p/riscv_test.h"
build() {  # name source
  local env="$RT/env/p" extra=""
  if grep -qs "tvec_handler" "$2" "$RT/isa/rv64mi/$(basename $2)" "$RT/isa/rv64si/$(basename $2)"; then
    env="$OUT/env_strong/p"; extra="-Wl,--unresolved-symbols=ignore-all"; fi
  $CC $extra -I"$env" -I"$RT/isa/macros/scalar" -T"$RT/env/p/link.ld" "$2" -o "$OUT/$1.elf" 2>/dev/null || return 1
  llvm-objcopy -O binary "$OUT/$1.elf" "$OUT/$1.bin"; python3 tools/bin2hex.py "$OUT/$1.bin" "$OUT/$1.hex"
}
for t in $UI; do build "ui-$t" "$RT/isa/rv32ui/$t.S"; done
for t in $MI; do build "mi-$t" "$RT/isa/rv32mi/$t.S"; done
total_p=0; total_f=0
for bp in 0 1 2 3; do
  iverilog -g2012 -DBP=$bp -o "$OUT/sim$bp" $SRC 2>/dev/null
  p=0; f=0
  for n in $(for t in $UI; do echo ui-$t; done; for t in $MI; do echo mi-$t; done); do
    th=$(llvm-nm "$OUT/$n.elf" | awk '$3=="tohost"{print $1}')
    r=$(vvp -n "$OUT/sim$bp" +hex="$OUT/$n.hex" +max=200000 +tohost=$th | grep -E "^(PASS|FAIL|TIMEOUT)" | tail -1)
    case "$r" in PASS*) p=$((p+1));; *) f=$((f+1)); echo "FAIL BP=$bp $n: $r";; esac
  done
  printf "p5-bp%d           %3d passed %3d failed\n" $bp $p $f
  total_p=$((total_p+p)); total_f=$((total_f+f))
done
echo "TOTAL passed $total_p, failed $total_f"
