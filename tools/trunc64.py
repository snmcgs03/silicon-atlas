#!/usr/bin/env python3
"""trunc64.py : print an assembly test with every 64-bit hex constant cut to its low 32 bits.
Some rv32 riscv-tests include the rv64 source; GNU as silently truncates those constants
on RV32, LLVM refuses them. Usage: trunc64.py file.S > out.S"""
import re, sys
src = open(sys.argv[1]).read()
print(re.sub(r'0x([0-9a-fA-F]{9,16})\b', lambda m: "0x%08x" % (int(m.group(1), 16) & 0xFFFFFFFF), src))
