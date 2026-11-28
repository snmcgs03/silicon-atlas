#!/usr/bin/env bash
# Simulate the Arty A7 board top (rtl/fpga/atlas_arty_top.sv): MMCM, reset synchroniser, block-RAM main memory,
# QSPI flash through STARTUPE2 with the image at 4 MiB, UART at 115200 baud. Usage: tests/run_fpga_sim.sh program.c
set -e
cd "$(dirname "$0")/.."; P=${1:-sw/soc/hello.c}
bash fpga/arty_a7/make_image.sh $P > /dev/null
M=build/fpga/vsim
if [ ! -x $M/vsim ] || [ -n "$(find rtl ip tb -newer $M/vsim -type f | head -1)" ]; then
  rm -rf $M
  verilator --binary --timing -O3 --build-jobs 2 -Wno-fatal -Wno-lint -Wno-style -Wno-MULTIDRIVEN -Wno-UNOPTFLAT \
    --top-module tb_arty -Mdir $M -o vsim -f rtl/soc/soc.f rtl/fpga/axi_bram.sv rtl/fpga/atlas_arty_top.sv \
    tb/xilinx_stubs.sv tb/soc_models.sv tb/tb_arty.sv > build/fpga/vsim.log 2>&1 || { echo "build failed (build/fpga/vsim.log)"; exit 1; }
fi
cp build/soc/bootrom.hex bootrom.hex          # ROM_INIT("bootrom.hex"), as in Vivado
$M/vsim +flash=build/fpga/app.flash.hex "$@" | tee build/fpga/run.txt
rm -f bootrom.hex
grep -q "^PASS" build/fpga/run.txt && r="1 passed 0 failed" || r="0 passed 1 failed"
echo "fpga-sim         $r   (Arty A7 board top: MMCM, BRAM memory, QSPI flash boot at 4 MiB through STARTUPE2, UART 115200 baud: $(basename $P))" | tee build/fpga_sim.txt
