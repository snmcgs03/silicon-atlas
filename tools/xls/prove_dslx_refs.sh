#!/usr/bin/env bash
# Prove every DSLX-to-RTL reference in book/lab_problems6.py equal to the Verilog XLS generated from the same DSLX.
# The XLS output is kept in tools/xls/dslx_problems/xls_<top>.v (regenerate with: XLS=$HOME/xls bash tools/xls/prove_dslx_refs.sh --regen).
# usage, from the repository root:  bash tools/xls/prove_dslx_refs.sh        (needs yosys, or YOSYS=yowasp-yosys)
set -euo pipefail
cd "$(dirname "$0")/../.."
Y=${YOSYS:-yosys}
D=tools/xls/dslx_problems
W=build/xls_prove; rm -rf $W; mkdir -p $W   # inside the repository (yowasp-yosys only sees the current folder)
tops=$(python3 -c "import sys; sys.path.insert(0,'book'); import lab_problems6 as m; print(' '.join(p['top'] for p in m.PROBLEMS6))")
if [ "${1:-}" = "--regen" ]; then
  : "${XLS:?set XLS to the unpacked XLS release folder}"
  for t in $tops; do
    "$XLS/ir_converter_main" $D/problems.x --top=$t --dslx_stdlib_path="$XLS/xls/dslx/stdlib" > $W/$t.ir
    "$XLS/opt_main" $W/$t.ir > $W/$t.opt.ir
    "$XLS/codegen_main" $W/$t.opt.ir --generator=combinational --module_name=xls_$t --use_system_verilog=false --output_verilog_path=$D/xls_$t.v
  done
fi
python3 -c "
import sys; sys.path.insert(0,'book'); import lab_problems6 as m
for p in m.PROBLEMS6: open('$W/' + p['top'] + '.sv', 'w').write(p['ref'])"
pass=0; fail=0
for t in $tops; do
  if $Y -q -p "read_verilog -sv $W/$t.sv; read_verilog $D/xls_$t.v; prep; miter -equiv -flatten -make_assert $t xls_$t miter; hierarchy -top miter; sat -verify -prove-asserts miter" > $W/$t.log 2>&1; then
    echo "PROVED  $t"; pass=$((pass+1))
  else
    echo "FAILED  $t (log: $W/$t.log)"; fail=$((fail+1))
  fi
done
echo "$pass proved, $fail failed"
[ $fail -eq 0 ]
