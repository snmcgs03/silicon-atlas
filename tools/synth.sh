#!/usr/bin/env bash
# Synthesise every core in the repository with Yosys for a Xilinx 7-series FPGA and report
# LUTs, flip-flops, carry chains, DSPs and distributed RAM. Usage: tools/synth.sh > build/synth.txt
set -u
cd "$(dirname "$0")/.."
V1="rtl/rv_decode.sv rtl/rv_alu.sv rtl/rv_regfile.sv rtl/rv_lsu.sv rtl/rv_csr.sv"
FPU="rtl/fpu/fpu_unpack.sv rtl/fpu/fpu_round.sv rtl/fpu/fpu.sv"
VEC="rtl/vec/vec_est7.sv rtl/vec/mc_vec.sv"
MC="rtl/mc/mc_alu.sv rtl/mc/mc_div.sv rtl/mc/mc_csr.sv rtl/mc/mc_pmp.sv rtl/mc/rvc_expand.sv $FPU $VEC rtl/mc/mc_core.sv"
run() {  # name top params files...
  local name=$1 top=$2 params=$3; shift 3
  local log="build/synth_$(echo $name | tr -cd "a-z0-9-").log"
  yosys -q -p "read_verilog -sv -Irtl/mc -Irtl/fpu $*; ${params:+chparam $params $top;} synth_xilinx -top $top -flatten; tee -o $log.stat stat" > "$log" 2>&1 || { echo "$name: synthesis failed"; return; }
  awk -v n="$name" '
    /LUT[1-6] /{lut+=$2} /FD[A-Z]* /{ff+=$2} /CARRY4/{c+=$2} /DSP48/{d+=$2} /RAM(32|64|128|256)[A-Z0-9]* /{r+=$2}
    END{printf "%-28s LUT %6d   FF %5d   CARRY4 %4d   DSP %2d   LUTRAM %3d\n", n, lut, ff, c, d, r}' "$log.stat"
}
mkdir -p build
run single-cycle      rv_core_single ""            $V1 rtl/rv_core_single.sv
run pipeline-vol1     rv_core_pipe   ""            $V1 rtl/rv_core_pipe.sv
run p5-bp0            p5_core        "-set BP 0"   $V1 rtl/p5/p5_core.sv
run p5-bp2-bimodal    p5_core        "-set BP 2"   $V1 rtl/p5/p5_core.sv
run p5-bp3-gshare-ras p5_core        "-set BP 3"   $V1 rtl/p5/p5_core.sv
run multicycle        mc_core        ""            $MC
run multicycle-tlb8   mc_core        "-set TLB_N 8" $MC
run cache-1KiB-dm     mc_cache       ""            rtl/mc/mc_cache.sv
# pieces of the multi-cycle core, to see where its area goes
run "  mc_alu (M mul, B, Zbc)" mc_alu    ""            rtl/mc/mc_alu.sv
run "  mc_div"           mc_div         ""            rtl/mc/mc_div.sv
run "  mc_csr (M/S/U)"   mc_csr         ""            rtl/mc/mc_csr.sv
run "  mc_pmp (16 entries)" mc_pmp      ""            rtl/mc/mc_pmp.sv
run "  rvc_expand"       rvc_expand     ""            rtl/mc/rvc_expand.sv
run "  fpu (F, D)"       fpu            ""            $FPU
run "  mc_vec (Zve32f)"  mc_vec         ""            rtl/mc/mc_div.sv $VEC
