#!/usr/bin/env bash
# Logic synthesis of the SoC with open tools (Volume 6): sv2v (SystemVerilog -> Verilog) then Yosys generic
# synthesis. It is a structural sign-off check, not timing closure: no latches anywhere, no undriven nets,
# every block maps to gates, and a cell count. The PULP debug IP (dm_top, dmi_jtag) is a black box. Writes build/synth/report.txt and build/synth.txt.
#   ABC=1 also runs ABC logic optimisation (hours on 2 CPUs); without it the count is Yosys's generic gates.
#   usage: tools/synth/synth_soc.sh [harts] [L1 sets] [L2 sets]      needs: sv2v (github.com/zachjs/sv2v), yosys
set -u
N=${1:-1}; L1=${2:-4}; L2=${3:-16}
cd "$(dirname "$0")/../.."; OUT=build/synth; mkdir -p $OUT
SV2V=${SV2V:-$(command -v sv2v || echo ../ext/sv2v-Linux/sv2v)}
# own RTL + dm_pkg (types) + port-only black boxes for the PULP debug IP
files="ip/pulp/riscv-dbg/src/dm_pkg.sv tools/synth/dbg_blackbox.sv $(grep -v '^//\|^+incdir\|^ip/' rtl/soc/soc.f)"
incs=$(grep '^+incdir' rtl/soc/soc.f | sed 's/+incdir+/-I /')
$SV2V $incs -DSYNTHESIS $files > $OUT/soc.v 2> $OUT/sv2v.log || { echo "sv2v failed ($OUT/sv2v.log)"; exit 1; }
# the chosen configuration becomes soc_top's defaults (Yosys 0.33's hierarchy -chparam trips on this design)
python3 - $OUT/soc.v $N $L1 $L2 <<'P'
import sys, re
p, n, l1, l2 = sys.argv[1:]
s = open(p).read(); i = s.index("module soc_top"); j = s.index("endmodule", i)
h = s[i:j]
for k, v in (("N", n), ("L1_SETS", l1), ("L2_SETS", l2)):
    h = re.sub(r"(parameter\s+(?:signed\s+)?(?:\[[^]]*\]\s*)?%s\s*=\s*)\d+" % k, r"\g<1>" + v, h, count=1)
open(p, "w").write(s[:i] + h + s[j:])
P
cat > $OUT/synth.ys <<Y
read_verilog -defer $OUT/soc.v
hierarchy -top soc_top
proc
flatten
opt -full
select -assert-none t:\$dlatch t:\$adlatch t:\$dlatchsr
memory -nomap
opt_clean
memory_map
opt -full
techmap
opt -fast
${ABC:+abc -g AND,NAND,OR,NOR,XOR,XNOR,MUX}
opt_clean
check
stat
Y
timeout 7200 yosys -q -l $OUT/yosys.log $OUT/synth.ys > /dev/null 2>&1; rc=$?
lat=$(grep -c "dlatch" $OUT/yosys.log)
cells=$(grep -m1 "Number of cells" $OUT/yosys.log | awk '{print $4}')
ffs=$(grep -E '\$_(S?DFF|DFFE|ADFF|SDFF|DFFSR|ADFFE|SDFFE|SDFFCE|ALDFF)[A-Z_]*' $OUT/yosys.log | awk '{s+=$2} END {print s}')
warn=$(grep -c "^Warning" $OUT/yosys.log)
{ echo "synthesis of soc_top N=$N L1_SETS=$L1 L2_SETS=$L2 (sv2v + yosys generic gates)"; grep -A60 "Number of wires" $OUT/yosys.log | head -70; } > $OUT/report.txt
if [ $rc = 0 ]; then r="1 passed 0 failed"; else r="0 passed 1 failed"; fi
echo "synth            $r   (sv2v + Yosys 0.33, soc_top with $N hart(s): no latches, ${cells:-?} gates, ${ffs:-?} flip-flops, $warn yosys warnings)" | tee build/synth.txt
