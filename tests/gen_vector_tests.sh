#!/usr/bin/env bash
# Build the riscv-vector-tests suite (chipsalliance) for RV32 + Zve32f, VLEN = 128, machine mode,
# using clang instead of GCC. Stages: generate -> compile -> run on (patched) Spike to record the
# reference results -> merge them into self-checking tests -> compile.
#   usage: tests/gen_vector_tests.sh /path/to/riscv-vector-tests /path/to/spike-install [regex]
set -u
RVT=$(cd "${1:?}" && pwd); SPK=$(cd "${2:?}" && pwd); PAT=${3:-'.*'}
ROOT=$(cd "$(dirname "$0")/.." && pwd); OUT=$ROOT/build/vtests; rm -rf $OUT; mkdir -p $OUT/s1 $OUT/b1 $OUT/patch $OUT/s2 $OUT/bin
export LD_LIBRARY_PATH=$SPK/lib
ISA=rv32imafdc_zicsr_zifencei_zve32f_zvl128b
CC="$ROOT/tools/vgcc -march=rv32gcv -mabi=ilp32f -static -mcmodel=medany -nostdlib -nostartfiles -DENTROPY=0xdeadbeef -DLFSR_BITS=9"
ENV=$RVT/env/riscv-test-env/p
cd $RVT
[ -x build/pspike ] || g++ -std=c++17 -I$SPK/include -L$SPK/lib pspike/pspike.cc -lriscv -lfesvr -o build/pspike
build/generator -VLEN 128 -XLEN 32 -split=10000 -pattern="$PAT" -stage1output $OUT/s1/ -configs configs/ -march rv32gcv > $OUT/gen.log 2>&1
n=0
for s in $OUT/s1/*.S; do
  t=$(basename $s .S)
  ( $CC -I$ENV -Imacros/general -T$ENV/link.ld $s -o $OUT/b1/$t 2>>$OUT/cc1.log &&
    build/pspike --isa=$ISA $OUT/b1/$t > $OUT/patch/$t.patch 2>>$OUT/spike.log ) &
  n=$((n+1)); [ $((n % 4)) = 0 ] && wait
done; wait
build/merger -stage1output $OUT/s1/ -stage2output $OUT/s2/ -stage2patch $OUT/patch/ > $OUT/merge.log 2>&1
for s in $OUT/s2/*.S; do
  t=$(basename $s .S)
  $CC -I$ENV -Imacros/general -T$ENV/link.ld $s -o $OUT/bin/$t 2>>$OUT/cc2.log &
  n=$((n+1)); [ $((n % 4)) = 0 ] && wait
done; wait
echo "generated $(ls $OUT/bin | wc -l) self-checking tests in $OUT/bin"
