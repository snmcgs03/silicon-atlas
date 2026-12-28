#!/usr/bin/env bash
# Run one DSLX file through Google XLS: test, lower, optimise, generate Verilog (Silicon Atlas, Volume 25).
# usage:  XLS=$HOME/xls bash run_xls.sh crc32.x crc32_byte [extra codegen_main flags]
#   XLS is the folder the XLS release was unpacked into (it holds interpreter_main, ir_converter_main, ...).
# examples:
#   XLS=$HOME/xls bash run_xls.sh crc32.x crc32_byte --generator=combinational
#   XLS=$HOME/xls bash run_xls.sh crc32.x crc32_byte --generator=pipeline --delay_model=sky130 --clock_period_ps=800 --reset=rst
#   XLS=$HOME/xls bash run_xls.sh accum.x Accum --generator=pipeline --pipeline_stages=1 --delay_model=unit --reset=rst
set -euo pipefail
: "${XLS:?set XLS to the unpacked XLS release folder, e.g. XLS=\$HOME/xls}"
src=$1; top=$2; shift 2
lib="$XLS/xls/dslx/stdlib"
mkdir -p out
"$XLS/interpreter_main" "$src" --dslx_stdlib_path="$lib" --compare=jit
"$XLS/ir_converter_main" "$src" --top="$top" --dslx_stdlib_path="$lib" > "out/$top.ir"
"$XLS/opt_main" "out/$top.ir" > "out/$top.opt.ir"
mod=$(echo "$top" | tr 'A-Z' 'a-z')
"$XLS/codegen_main" "out/$top.opt.ir" --module_name="$mod" --use_system_verilog=false \
  --output_verilog_path="out/$mod.v" "${@:---generator=combinational}"
echo "wrote out/$top.ir, out/$top.opt.ir, out/$mod.v"
