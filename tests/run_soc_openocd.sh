#!/usr/bin/env bash
# End-to-end debug of the SoC with the real tools (Volume 6): the Verilator model (1 hart, booted from SPI
# flash) <- JTAG over remote_bitbang (TCP 9823) <- OpenOCD 0.12 (tools/openocd/soc.cfg) <- GDB (port 3333).
# GDB, in batch mode: reads registers, sets a software breakpoint on tick(), continues to it, prints and
# changes a variable, single-steps, reads memory through the system bus, removes the breakpoint, detaches.
# Writes build/soc_openocd.txt; passes when every expected line appears.
#   needs: openocd, gdb-multiarch (apt install openocd gdb-multiarch)
cd "$(dirname "$0")/.."
OUT=build/soc; mkdir -p $OUT
pkill -f "v_1_64_256_4_ocd/vsim" 2>/dev/null; pkill openocd 2>/dev/null
# build the model and the program (the run itself is started below, in the background)
OPENOCD=1 BUILD_ONLY=1 bash tests/run_soc.sh sw/soc/gdb_demo.c 1 flash > /dev/null 2>&1
M=$OUT/v_1_64_256_4_ocd/vsim
[ -x $M ] || { echo "model build failed"; exit 1; }
$M +rom=$OUT/bootrom.hex +flash=$OUT/gdb_demo_1.flash.hex +max=2000000000 > $OUT/ocd_sim.log 2>&1 &
SIM=$!
sleep 2
openocd -f tools/openocd/soc.cfg > $OUT/ocd_openocd.log 2>&1 &
OCD=$!
for i in $(seq 1 600); do grep -q "Ready for Remote Connections" $OUT/ocd_openocd.log && break; sleep 1; done
cat > $OUT/ocd.gdb <<'G'
set pagination off
set confirm off
set remotetimeout 600
set architecture riscv:rv32
file build/soc/gdb_demo_1.elf
target extended-remote :3333
printf "GDB: connected, pc in %s\n", ($pc >= 0x80000000 ? "DRAM" : "ROM/DM")
info registers ra sp
break tick
continue
printf "GDB: stopped in tick (software breakpoint: EBREAK written through system bus access)\n"
print counter
set var counter = 5000
print counter
stepi
stepi
printf "GDB: after 2 stepi, pc = 0x%x\n", $pc
x/4wx 0x80000000
delete
hbreak tick
continue
printf "GDB: stopped by the hardware breakpoint (Sdtrig execute trigger)\n"
delete
watch seen
continue
printf "GDB: stopped by the watchpoint (Sdtrig store trigger), seen = %d\n", seen
delete
monitor reg pc
detach
quit
G
timeout 1800 gdb-multiarch -batch -x $OUT/ocd.gdb > $OUT/ocd_gdb.log 2>&1
kill $OCD $SIM 2>/dev/null; wait 2>/dev/null
pass=1
for want in "GDB: connected" "Breakpoint 1, tick" "\$2 = 5000" "GDB: after 2 stepi" "0x80000000 <_start>:" "Breakpoint 2, " "Hardware watchpoint 3: seen" "New value = 50"; do
  if grep -q "$want" $OUT/ocd_gdb.log; then echo "  ok   $want"; else echo "  MISSING $want"; pass=0; fi
done
{ echo "=== GDB session"; cat $OUT/ocd_gdb.log; echo "=== OpenOCD (last lines)"; tail -15 $OUT/ocd_openocd.log; } > build/soc_openocd_session.txt
if [ $pass = 1 ]; then r="1 passed 0 failed"; else r="0 passed 1 failed"; fi
echo "soc-openocd      $r   (GDB -> OpenOCD 0.12 -> JTAG remote_bitbang -> riscv-dbg -> hart: registers, software and hardware breakpoints, watchpoint, variables, stepi, memory)" | tee build/soc_openocd.txt
