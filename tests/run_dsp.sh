#!/usr/bin/env bash
# Volume 7 RTL: lint, generate vectors (tools/dsp/gen.py), simulate tb/tb_dsp.sv, compare with numpy / zlib.
# Writes build/dsp_tests.txt and book/data/vol7_rtl.json. Then the communication-system measurements
# (tools/dsp/comms.py: BER curves, OFDM, FIR response) -> book/data/vol7_comms.json.
cd "$(dirname "$0")/.."; mkdir -p build/dsp
for t in dsp_fft_sdf dsp_fir dsp_cordic dsp_crc32; do
  n=$(verilator --lint-only -Wall lint/dsp.vlt rtl/dsp/*.sv --top-module $t 2>&1 | grep -E "^%(Warning|Error)" | grep -vc Exiting)
  [ "$n" != 0 ] && { echo "lint: $t has $n findings"; exit 1; }
done
python3 tools/dsp/gen.py gen 2>/dev/null
verilator --binary --timing -O2 -Wno-fatal -Wno-lint -Wno-style -Wno-UNOPTFLAT --top-module tb_dsp -Mdir build/dspsim \
  rtl/dsp/*.sv tb/tb_dsp.sv > build/dsp_build.log 2>&1 || { echo "build failed"; exit 1; }
build/dspsim/Vtb_dsp > build/dsp_run.log && python3 tools/dsp/gen.py check | tail -1
[ -f tools/dsp/comms.py ] && python3 tools/dsp/comms.py | tail -1
