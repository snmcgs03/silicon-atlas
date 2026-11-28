#!/usr/bin/env bash
# Gate count and logic depth of the Volume 0 adders and the Booth multiplier, measured with Yosys + ABC
# mapped to Yosys generic gates (AND, OR, XOR, NOT, MUX) WITHOUT logic resynthesis, so the numbers
# show the structure as written (ABC would restructure a prefix adder back towards a ripple chain to save area).
# depth = longest path in gates (yosys ltp). Writes book/data/vol0_ppa.json.
cd "$(dirname "$0")/../.."; mkdir -p build/vol0_ppa
SV2V=${SV2V:-../ext/sv2v-Linux/sv2v}
$SV2V rtl/vol0/v0_adders.sv rtl/vol0/v0_booth.sv > build/vol0_ppa/all.v
echo "{" > book/data/vol0_ppa.json
first=1
for spec in "v0_rca 8" "v0_cla 8" "v0_ks 8" "v0_rca 16" "v0_cla 16" "v0_ks 16" "v0_rca 32" "v0_cla 32" "v0_ks 32" "v0_rca 64" "v0_cla 64" "v0_ks 64" "v0_booth 8" "v0_booth 16"; do
  set -- $spec
  log=build/vol0_ppa/$1_$2.log
  yosys -q -l $log -p "read_verilog build/vol0_ppa/all.v; chparam -set W $2 $1; hierarchy -top $1; proc; flatten; opt; techmap; opt -fast; opt_clean; stat; ltp -noff" > /dev/null 2>&1
  cells=$(grep -m1 "Number of cells:" $log | awk '{print $4}')
  depth=$(grep -m1 "Longest topological path" $log | sed 's/.*length=\([0-9]*\).*/\1/')
  [ $first = 0 ] && echo "," >> book/data/vol0_ppa.json; first=0
  printf '  "%s_%s": {"gates": %s, "depth": %s}' $1 $2 ${cells:-0} ${depth:-0} >> book/data/vol0_ppa.json
  echo "$1 W=$2: $cells gates, depth $depth"
done
echo "" >> book/data/vol0_ppa.json; echo "}" >> book/data/vol0_ppa.json
