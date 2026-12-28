# cocotb Makefile flow for the Volume 25 examples (Silicon Atlas).
# usage:  make            runs test_crc32 on crc32_byte.v with Icarus
#         make clean && make TOPLEVEL=accum COCOTB_TEST_MODULES=test_accum VERILOG_SOURCES=$PWD/accum.v
SIM ?= icarus
TOPLEVEL_LANG ?= verilog
VERILOG_SOURCES ?= $(PWD)/crc32_byte.v
TOPLEVEL ?= crc32_byte
COCOTB_TEST_MODULES ?= test_crc32
COCOTB_HDL_TIMEUNIT = 1ns
COCOTB_HDL_TIMEPRECISION = 1ps
include $(shell cocotb-config --makefiles)/Makefile.sim
