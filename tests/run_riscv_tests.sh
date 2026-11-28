#!/usr/bin/env bash
# Build and run the official rv32ui tests on both cores.
#   usage: tests/run_riscv_tests.sh /path/to/riscv-tests
# Needs: clang + ld.lld + llvm-objcopy + llvm-nm (LLVM 15 or newer), iverilog, python3.
set -u
RT=${1:?usage: run_riscv_tests.sh /path/to/riscv-tests}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=$ROOT/build; mkdir -p "$OUT"
COMMON="rtl/rv_decode.sv rtl/rv_alu.sv rtl/rv_regfile.sv rtl/rv_lsu.sv"
cd "$ROOT"
iverilog -g2012        -o "$OUT/sim_single" tb/tb_top.sv rtl/rv_core_single.sv rtl/rv_csr.sv $COMMON 2>/dev/null
iverilog -g2012 -DPIPE -o "$OUT/sim_pipe"   tb/tb_top.sv rtl/rv_core_pipe.sv $COMMON 2>/dev/null
CC="clang --target=riscv32 -march=rv32i_zicsr -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax"
UI="simple add addi and andi auipc beq bge bgeu blt bltu bne jal jalr lb lbu lh lhu lw ld_st lui or ori sb sh sw st_ld sll slli slt slti sltiu sltu sra srai srl srli sub xor xori"
MI="csr mcsr illegal ma_addr ma_fetch sbreak scall"
# LLVM's assembler rejects ".weak x" followed by ".global x"; tests that define their own
# mtvec_handler are built against a copy of env/p without the weak declaration.
mkdir -p "$OUT/env_strong/p"; cp "$RT"/env/p/* "$OUT/env_strong/p/"; cp "$RT"/env/encoding.h "$OUT/env_strong/"
sed -i -e 's/\.weak mtvec_handler;//' -e 's/\.weak stvec_handler;//' "$OUT/env_strong/p/riscv_test.h"
pass=0; fail=0
run() {  # name source env-dir linker-script simulator
  local n=$1 src=$2 env=$3 ld=$4 sim=$5
  local extra=""; [ "$env" = "$OUT/env_strong/p" ] && extra="-Wl,--unresolved-symbols=ignore-all"
  if ! $CC $extra -I"$env" -I"$RT/isa/macros/scalar" -T"$ld" "$src" -o "$OUT/$n.elf" 2>"$OUT/$n.log"; then
    echo "BUILD-FAIL $n"; fail=$((fail+1)); return; fi
  llvm-objcopy -O binary "$OUT/$n.elf" "$OUT/$n.bin"
  python3 tools/bin2hex.py "$OUT/$n.bin" "$OUT/$n.hex"
  local th; th=$(llvm-nm "$OUT/$n.elf" | awk '$3=="tohost"{print $1}')
  local r; r=$(vvp -n "$OUT/$sim" +hex="$OUT/$n.hex" +max=200000 ${th:++tohost=$th} | grep -E "^(PASS|FAIL|TIMEOUT)" | tail -1)
  case "$r" in PASS*) pass=$((pass+1));; *) fail=$((fail+1)); echo "FAIL $n: $r";; esac
}
report() { printf "%-16s %3d passed %3d failed\n" "$1" $((pass-p0)) $((fail-f0)); p0=$pass; f0=$fail; }
p0=0; f0=0
for t in $UI; do run "single-p-$t"   "$RT/isa/rv32ui/$t.S" "$RT/env/p"      "$RT/env/p/link.ld" sim_single; done
for t in $MI; do
  env="$RT/env/p"; grep -qs "tvec_handler" "$RT/isa/rv64mi/$t.S" "$RT/isa/rv64si/$t.S" && env="$OUT/env_strong/p"
  run "single-mi-$t" "$RT/isa/rv32mi/$t.S" "$env" "$RT/env/p/link.ld" sim_single
done
for t in $UI; do run "single-bare-$t" "$RT/isa/rv32ui/$t.S" "$ROOT/tests/env_bare" "$ROOT/tests/link.ld" sim_single; done
report single-cycle
for t in $UI; do run "pipe-bare-$t"  "$RT/isa/rv32ui/$t.S" "$ROOT/tests/env_bare" "$ROOT/tests/link.ld" sim_pipe; done
report pipeline
echo "passed $pass, failed $fail"
