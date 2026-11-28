#!/usr/bin/env bash
# Run the official riscv-tests on the multi-cycle core (rtl/mc).
#   usage: tests/run_mc_tests.sh /path/to/riscv-tests [suite ...]
# Suites: rv32ui rv32um rv32ua rv32uc rv32uf rv32ud rv32uzba rv32uzbb rv32uzbc rv32uzbs rv32uzicond rv32mi rv32si
#         v-rv32ui v-rv32um v-rv32ua v-rv32uc v-rv32uf v-rv32ud  (same tests, run in U mode under Sv32 paging: env/v)
# Needs: clang + ld.lld + llvm-objcopy + llvm-nm (LLVM 15+), iverilog, python3.
set -u
RT=${1:?usage: run_mc_tests.sh /path/to/riscv-tests [suite ...]}; shift
SUITES=${*:-"rv32ui rv32um rv32ua rv32uc rv32uf rv32ud rv32uzba rv32uzbb rv32uzbc rv32uzbs rv32uzicond rv32mi rv32si v-rv32ui v-rv32um v-rv32ua v-rv32uc v-rv32uf v-rv32ud"}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=$ROOT/build/mc; mkdir -p "$OUT"
cd "$ROOT"
iverilog -g2012 -Irtl/mc -Irtl/fpu -o "$OUT/sim" tb/tb_mc.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv 2>/dev/null || { echo "RTL does not compile"; exit 1; }
ARCH=rv32imafdc_zicsr_zifencei_zba_zbb_zbc_zbs_zicond
CC="clang --target=riscv32 -march=$ARCH -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax"

# LLVM rejects '.weak x' followed by '.global x' (GNU as allows it). Tests that define their
# own trap handler are built against a copy of the environment without those weak lines.
for e in p v; do
  mkdir -p "$OUT/env_strong/$e"; cp "$RT"/env/$e/* "$OUT/env_strong/$e/"
  sed -i -e 's/\.weak mtvec_handler;//' -e 's/\.weak stvec_handler;//' "$OUT/env_strong/$e/riscv_test.h"
done
cp "$RT"/env/encoding.h "$OUT/env_strong/"

# Tests that cannot pass here, and why.
#   ma_data      expects misaligned loads/stores to work; this core traps on them (allowed by the spec)
#   breakpoint   needs the Sdtrig trigger module (tselect/tdata1), not implemented
SKIP=" ma_data breakpoint "

list() { sed -n "/_sc_tests = /,/^\$/p" "$RT/isa/$1/Makefrag" | grep -v "sc_tests =" | tr -d '\\\n'; }

pass=0; fail=0; skip=0; patched=0
for suite in $SUITES; do
  env=p; s=$suite
  case $suite in v-*) env=v; s=${suite#v-};; esac
  sp=0; sf=0
  for t in $(list "$s"); do
    case "$SKIP" in *" $t "*) skip=$((skip+1)); continue;; esac
    n="$env-$s-$t"; src="$RT/isa/$s/$t.S"
    envdir="$RT/env/$env"; extra=""
    inc=$(sed -n 's/#include "\(\.\.\/.*\)"/\1/p' "$src" | head -1)
    if grep -qs "tvec_handler" "$src" ${inc:+"$(dirname "$src")/$inc"}; then envdir="$OUT/env_strong/$env"; extra="-Wl,--unresolved-symbols=ignore-all"; fi
    files="$src"
    if [ $env = v ]; then
      files="$src $RT/env/v/entry.S $RT/env/v/vm.c $RT/env/v/string.c"
      # vm.c contains an 'fssr' that only runs when misa says F exists; it must still assemble.
      extra="$extra -march=rv32imafdc_zicsr_zifencei -O2 -mcmodel=medany -fno-builtin -ffreestanding -I$ROOT/tests/include -DENTROPY=0x$(echo -n $n | md5sum | cut -c1-6) -std=gnu99"
    fi
    build() { $CC $extra -I"$envdir" -I"$RT/env" -I"$RT/isa/macros/scalar" -I"$(dirname "$src")" -T"$( [ $env = v ] && echo $ROOT/tests/link_v.ld || echo $RT/env/p/link.ld )" $files -o "$OUT/$n.elf" >"$OUT/$n.log" 2>&1; }
    if ! build; then
      # A few rv32 tests reuse rv64 sources with 64-bit constants; GNU as truncates them
      # to 32 bits, LLVM refuses. Retry with the constants truncated explicitly.
      if grep -q "immediate must be an integer" "$OUT/$n.log"; then
        inc=$(sed -n 's/#include "\(\.\.\/.*\)"/\1/p' "$src" | head -1)
        mkdir -p "$OUT/patched/$s" "$OUT/patched/$(dirname "${inc#../}")"
        cp "$src" "$OUT/patched/$s/$t.S"
        python3 tools/trunc64.py "$(dirname "$src")/$inc" > "$OUT/patched/${inc#../}"
        files="${files/$src/$OUT/patched/$s/$t.S}"; src2=$src; src="$OUT/patched/$s/$t.S"
        build || { echo "BUILD-FAIL $n"; fail=$((fail+1)); sf=$((sf+1)); continue; }
        src=$src2; patched=$((patched+1))
      else echo "BUILD-FAIL $n"; fail=$((fail+1)); sf=$((sf+1)); continue; fi
    fi
    llvm-objcopy -O binary "$OUT/$n.elf" "$OUT/$n.bin"
    python3 tools/bin2hex.py "$OUT/$n.bin" "$OUT/$n.hex"
    th=$(llvm-nm "$OUT/$n.elf" | awk '$3=="tohost"{print $1}')
    r=$(vvp -n "$OUT/sim" +hex="$OUT/$n.hex" +max=3000000 +tohost=$th | grep -E "^(PASS|FAIL|TIMEOUT)" | tail -1)
    case "$r" in PASS*) pass=$((pass+1)); sp=$((sp+1));; *) fail=$((fail+1)); sf=$((sf+1)); echo "FAIL $n: $r";; esac
  done
  printf "%-14s %3d passed %3d failed\n" "$suite" "$sp" "$sf"
done
echo "TOTAL passed $pass, failed $fail, skipped $skip (built from 32-bit-truncated copies: $patched)"
