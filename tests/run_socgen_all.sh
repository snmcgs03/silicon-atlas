#!/usr/bin/env bash
# SoC generator regression (Volume 6, chapter "An SoC generator") -> build/socgen_tests.txt
#   1. schema: the 3 product configurations validate; every bad_*.yaml is rejected
#   2. decode: generated mask decode = hand-written decode for all 2^32 addresses (SAT); a wrong mask is caught
#   3. views: device trees compile (dtc), IP-XACT is well-formed (xmllint), the reference configuration's device
#      tree has the hand-written one's nodes, and its soc_map.h compiles every program to the same bytes
#   4. silicon behaviour: each generated SoC boots its way (flash via DMA, flash via CPU copy, RAM) and runs the
#      programs its device set supports; the reference configuration runs the full SoC program list
#   usage: tests/run_socgen_all.sh [configs...]       (default: the three in configs/socgen)
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
OUT=build/socgen; mkdir -p $OUT; LOG=$OUT/regress.log; : > $LOG
CFGS=${*:-configs/socgen/atlas_lite.yaml configs/socgen/atlas_meter.yaml configs/socgen/atlas.yaml}
pass=0; fail=0
ok()  { pass=$((pass+1)); echo "ok    $*" | tee -a $LOG; }
bad() { fail=$((fail+1)); echo "FAIL  $*" | tee -a $LOG; }

# 1. schema
for f in $CFGS; do python3 tools/socgen/socgen.py --check $f > /dev/null && ok "valid: $f" || bad "valid: $f"; done
for f in configs/socgen/bad_*.yaml; do
  python3 tools/socgen/socgen.py --check $f > $OUT/$(basename $f .yaml).txt 2>&1 && bad "rejected: $f" || ok "rejected: $f ($(sed -n 2p $OUT/$(basename $f .yaml).txt | sed 's/^ *//'))"
done
python3 tools/socgen/socgen.py $CFGS > /dev/null || bad "generate"
cmp -s rtl/soc/soc_top.sv build/socgen/atlas/rtl/soc_top.sv && ok "rtl/soc/soc_top.sv is the generated reference (configs/socgen/atlas.yaml)" \
  || bad "rtl/soc/soc_top.sv differs from the generator's output: run socgen.py --install configs/socgen/atlas.yaml"

# 2. decode equivalence
bash tools/socgen/prove_decode.sh build/socgen/atlas/rtl/soc_top.sv > /dev/null && ok "decode = reference decode, all 2^32 addresses (SAT)" || bad "decode proof"
MUTATE=1 bash tools/socgen/prove_decode.sh build/socgen/atlas/rtl/soc_top.sv > /dev/null && bad "decode mutant not caught" || ok "decode mutant caught (counterexample)"
bash tools/socgen/prove_plic.sh > /dev/null && ok "PLIC tree arbiter = source-by-source chain, all 2^158 inputs (SAT)" || bad "PLIC arbiter proof"
MUTATE=1 bash tools/socgen/prove_plic.sh > /dev/null && bad "PLIC arbiter mutant not caught" || ok "PLIC arbiter mutant caught (ties to the higher source)"

# 3. views
for f in $CFGS; do
  n=$(python3 -c "import yaml,sys;print(yaml.safe_load(open(sys.argv[1]))['name'])" $f); G=$OUT/$n
  dtc -q -I dts -O dtb -o $G/sw/$n.dtb $G/sw/$n.dts && ok "$n: device tree compiles" || bad "$n: dtc"
  xmllint --noout $G/ipxact/$n.xml && ok "$n: IP-XACT well-formed" || bad "$n: xmllint"
done
python3 tools/opensbi/gen_dts.py 2 > $OUT/ref.dts
k() { dtc -q -I dts -O dts $1 | sed 's/"atlas,atlas", //' | grep -o 'reg = <[^>]*>\|interrupts = <[^>]*>\|interrupts-extended = <[^>]*>\|compatible = [^;]*' | sort; }
diff <(k $OUT/ref.dts) <(k $OUT/atlas/sw/atlas.dts) > $OUT/dt_diff.txt && ok "atlas: device tree nodes = hand-written device tree" || bad "atlas: device tree differs ($OUT/dt_diff.txt)"
CC="clang --target=riscv32 -march=rv32ima_zicsr_zifencei -mabi=ilp32 -static -nostdlib -fuse-ld=lld -Wl,--no-relax"
same=0; diffn=0
for p in $(ls sw/soc/*.c | grep -v coremark_main) sw/mp/sync.c sw/mp/msgpass.c sw/mp/ipi.c sw/mp/litmus.c sw/mp/sharing.c sw/mp/primes.c; do
  rm -f $OUT/hdr.bin $OUT/hdr_gen.bin
  for inc in "" "-include $OUT/atlas/sw/soc_map.h"; do
    $CC -O2 -ffreestanding -fno-builtin -Wno-empty-body $inc -DNHARTS=2 -Isw/mp -Isw/include -T sw/mp/link.ld sw/mp/crt0.S sw/mp/runtime.c $p -o $OUT/hdr.elf 2>/dev/null \
      && llvm-objcopy -O binary $OUT/hdr.elf $OUT/hdr${inc:+_gen}.bin
  done
  cmp -s $OUT/hdr.bin $OUT/hdr_gen.bin && same=$((same+1)) || { diffn=$((diffn+1)); echo "  differs: $p" >> $LOG; }
done
[ $diffn = 0 ] && ok "atlas: soc_map.h = soc.h defaults ($same programs byte-identical)" || bad "atlas: soc_map.h changes $diffn programs"
for f in $CFGS; do
  n=$(python3 -c "import yaml,sys;print(yaml.safe_load(open(sys.argv[1]))['name'])" $f)
  $CC -include $OUT/$n/sw/soc_map.h -T sw/soc/bootrom.ld sw/soc/bootrom.S -o $OUT/$n/bootrom.elf && ok "$n: boot ROM builds ($(llvm-size $OUT/$n/bootrom.elf | awk 'NR==2{print $1}') bytes)" || bad "$n: boot ROM"
done

# 4. programs on each generated SoC
for f in $CFGS; do
  n=$(python3 -c "import yaml,sys;print(yaml.safe_load(open(sys.argv[1]))['name'])" $f); . $OUT/$n/build.env
  progs="sw/soc/hello.c sw/soc/uart.c sw/soc/uart_lb.c sw/soc/hpm.c sw/soc/irqlat.c sw/soc/dbg.c sw/mp/sync.c sw/mp/primes.c"
  [ $HARTS -gt 1 ] && progs="$progs sw/mp/msgpass.c sw/mp/ipi.c sw/mp/litmus.c sw/mp/sharing.c"
  [ $HAS_GPIO = 1 ] && progs="$progs sw/soc/gpio.c"
  [ $HAS_DMA = 1 ] && progs="$progs sw/soc/dma.c"
  [ $HAS_SPI = 1 ] && progs="$progs sw/soc/spi.c"
  [ $HAS_WDT = 1 ] && progs="$progs sw/soc/wdt.c"
  [ $HAS_PERIPH = 1 ] && progs="$progs sw/soc/periph.c"
  first=1
  for p in $progs; do
    b=$(basename $p .c); extra=""
    [ $b = wdt ] && extra=+wdt_expect
    [ $b = dbg ] && extra=+jtag_test
    if [ $first = 1 ]; then nr=""; first=0; else nr=1; fi
    NO_REBUILD=$nr timeout 1800 bash tests/run_socgen.sh $f $p +stats $extra +uart_rx=hello_atlas +rx_after=\> +rx_gap=700 > $OUT/${n}_$b.txt 2>&1
    if grep -q "^PASS" $OUT/${n}_$b.txt; then ok "$n ($BOOT boot, $HARTS hart(s)): $b"; else bad "$n: $b ($OUT/${n}_$b.txt)"; fi
  done
done
echo "socgen           $pass passed $fail failed   (schema + 5 rejected configs, decode and PLIC proofs + mutants, dt/IP-XACT/headers, programs on $(echo $CFGS | wc -w) generated SoCs)" > build/socgen_tests.txt
cat build/socgen_tests.txt
