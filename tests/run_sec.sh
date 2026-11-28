#!/usr/bin/env bash
# Volume 11: lint the security/power/safety RTL, test it against hashlib and fault injection, then the
# side-channel, power and reliability numbers. Writes build/sec_rtl.txt, build/sec_tests.txt, book/data/vol11.json.
cd "$(dirname "$0")/.."; mkdir -p build
for t in sec_sha256 sec_pmu sec_lockstep sec_secded; do
  n=$(verilator --lint-only -Wall lint/sec.vlt rtl/vol0/v0_atlas8.sv rtl/sec/sec_blocks.sv --top-module $t 2>&1 | grep -E "^%(Warning|Error)" | grep -vc Exiting)
  [ "$n" != 0 ] && { echo "lint: $t"; exit 1; }
done
python3 tools/sec/sha_vectors.py
verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style --top-module tb_sec -Mdir build/sec \
  rtl/vol0/v0_atlas8.sv rtl/sec/sec_blocks.sv tb/tb_sec.sv > build/sec_build.log 2>&1 || { echo "build failed"; exit 1; }
build/sec/Vtb_sec | grep -E "SHA|PMU|LOCKSTEP|SECDED|SEC " | tee build/sec_rtl.txt
python3 tools/sec/upf_check.py | tee build/upf_check.txt || exit 1
python3 tools/sec/sec.py | tail -1
