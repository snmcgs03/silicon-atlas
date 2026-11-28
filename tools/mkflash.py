#!/usr/bin/env python3
"""mkflash.py : make the SoC's flash image from a program (Volume 6).

The boot ROM (sw/soc/bootrom.S) expects at 0x2000_0000:
  +0  magic 0x534C5441 ("ATLS")   +4  payload length in bytes (multiple of 4)
  +8  sum of the payload's 32-bit words (mod 2^32)   +12 0
  +16 the payload: the program's bytes for 0x8000_0000 onwards
Output: one 8-digit hex word per line, for $readmemh.
usage: mkflash.py program.bin flash.hex
"""
import struct, sys
data = open(sys.argv[1], "rb").read()
data += b"\0" * (-len(data) % 4)
words = list(struct.unpack("<%dI" % (len(data) // 4), data))
hdr = [0x534C5441, len(data), sum(words) & 0xFFFFFFFF, 0]
with open(sys.argv[2], "w") as f:
    for w in hdr + words: f.write("%08x\n" % w)
