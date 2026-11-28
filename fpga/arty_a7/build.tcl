# build.tcl : Vivado non-project build of the SoC for the Arty A7-100T (Volume 6).
#   cd fpga/arty_a7 && vivado -mode batch -source build.tcl
# Produces atlas.bit, atlas_timing.rpt, atlas_util.rpt, and atlas.mcs: the bitstream at flash address 0 and the
# boot image (../../build/fpga/app.flash.bin, from tools/mkflash.py) at 4 MiB, where the boot ROM's XIP window starts.
set part xc7a100tcsg324-1
set root ../..
read_verilog -sv [list $root/ip/pulp/riscv-dbg/src/dm_pkg.sv]
foreach f [split [exec grep -v {^//\|^+incdir} $root/rtl/soc/soc.f] "\n"] { if {$f ne ""} { read_verilog -sv $root/$f } }
read_verilog -sv [list $root/rtl/fpga/axi_bram.sv $root/rtl/fpga/atlas_arty_top.sv]
read_xdc atlas.xdc
file copy -force $root/build/soc/bootrom.hex bootrom.hex
synth_design -top atlas_arty_top -part $part \
  -include_dirs [list $root/rtl/mc $root/rtl/fpu $root/rtl/vec $root/rtl/mp $root/rtl/soc $root/ip/pulp/common_cells/include]
opt_design
place_design
phys_opt_design
route_design
report_timing_summary -file atlas_timing.rpt
report_utilization -file atlas_util.rpt
write_bitstream -force atlas.bit
if {[file exists $root/build/fpga/app.flash.bin]} {
  write_cfgmem -force -format mcs -size 16 -interface SPIx4 \
    -loadbit "up 0x0 atlas.bit" -loaddata "up 0x400000 $root/build/fpga/app.flash.bin" atlas.mcs
}
