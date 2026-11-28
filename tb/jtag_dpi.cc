// jtag_dpi.cc : compiles PULP riscv-dbg's remote_bitbang server (C) into the Verilator model with C linkage, so
// the testbench's DPI import of jtag_tick() finds it (Verilator compiles every source as C++).
extern "C" {
#include "remote_bitbang.c"
#include "sim_jtag.c"
}
