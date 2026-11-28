#!/usr/bin/env bash
# FPGA resource estimate of the Arty A7 build with open tools: sv2v + Yosys synth_xilinx (7-series cells: LUT6,
# FDRE, RAMB36, DSP48E1, CARRY4). The PULP debug IP is a port-only black box (Yosys cannot read it; Vivado can).
# Vivado's numbers differ (its optimisation and RAM/DSP inference are stronger): this is an estimate.
set -u
cd "$(dirname "$0")/../.."; OUT=build/fpga; mkdir -p $OUT
SV2V=${SV2V:-$(command -v sv2v || echo ../ext/sv2v-Linux/sv2v)}
files="ip/pulp/riscv-dbg/src/dm_pkg.sv tools/synth/dbg_blackbox.sv $(grep -v '^//\|^+incdir\|^ip/' rtl/soc/soc.f) rtl/fpga/axi_bram.sv rtl/fpga/atlas_arty_top.sv"
incs=$(grep '^+incdir' rtl/soc/soc.f | sed 's/+incdir+/-I /')
$SV2V $incs -DSYNTHESIS $files > $OUT/arty.v 2> $OUT/sv2v.log || { echo "sv2v failed"; exit 1; }
cp build/soc/bootrom.hex bootrom.hex 2>/dev/null || true
# synth_xilinx in stages, without its "share" pass (resource sharing: hours on the vector unit's wide muxes here;
# it would only lower the LUT count, so the estimate is an upper bound)
X="synth_xilinx -family xc7 -top atlas_arty_top -flatten"
timeout 7000 yosys -q -l $OUT/yosys_arty.log -p "read_verilog -defer $OUT/arty.v; $X -run begin:coarse; \
  techmap -map +/cmp2lut.v -map +/cmp2lcu.v -D LUT_WIDTH=6; alumacc; opt; memory -nomap; opt_clean; \
  $X -run map_memory:; stat" > /dev/null 2>&1
rc=$?; rm -f bootrom.hex
grep -A60 "=== atlas_arty_top ===" $OUT/yosys_arty.log | head -70 > $OUT/arty_util.txt
lut=$(grep -E '^\s+LUT[1-6] ' $OUT/arty_util.txt | awk '{s+=$2} END{print s+0}')
ff=$(grep -E '^\s+FD[A-Z]+ ' $OUT/arty_util.txt | awk '{s+=$2} END{print s+0}')
bram=$(grep -E '^\s+RAMB(36|18)E1 ' $OUT/arty_util.txt | awk '{s+=$2} END{print s+0}')
lram=$(grep -E '^\s+RAM(32|64|128|256)[A-Z0-9]* ' $OUT/arty_util.txt | awk '{s+=$2} END{print s+0}')
dsp=$(grep -E '^\s+DSP48E1 ' $OUT/arty_util.txt | awk '{s+=$2} END{print s+0}')
[ $rc = 0 ] && r="1 passed 0 failed" || r="0 passed 1 failed"
echo "fpga-yosys       $r   (Arty A7-100T estimate, 1 hart: $lut LUTs of 63400, $ff flip-flops of 126800, $bram block RAMs of 135 (RAMB36/18), $lram LUT-RAM cells, $dsp DSP48 of 240)" | tee build/fpga_yosys.txt
