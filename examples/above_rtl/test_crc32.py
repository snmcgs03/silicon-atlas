"""cocotb test: the XLS-generated crc32_byte.v against Python's zlib.crc32 (Silicon Atlas, Volume 25).
Run:  python3 test_crc32.py      (needs cocotb 2.x and Icarus Verilog)"""
import random, zlib
from pathlib import Path
import cocotb
from cocotb.triggers import Timer

@cocotb.test()
async def matches_zlib(dut):
    rng = random.Random(1)
    for n in range(200):
        msg = bytes(rng.randrange(256) for _ in range(rng.randrange(1, 40)))
        crc = 0xFFFFFFFF
        for b in msg:                      # feed the combinational block one byte at a time
            dut.crc.value, dut.data.value = crc, b
            await Timer(1, unit="ns")
            crc = int(dut.out.value)
        assert crc ^ 0xFFFFFFFF == zlib.crc32(msg), f"message {n}: {msg.hex()}"
    dut._log.info("200 random messages match zlib.crc32")

@cocotb.test()
async def check_value(dut):
    crc = 0xFFFFFFFF
    for b in b"123456789":
        dut.crc.value, dut.data.value = crc, b
        await Timer(1, unit="ns")
        crc = int(dut.out.value)
    assert crc ^ 0xFFFFFFFF == 0xCBF43926

if __name__ == "__main__":
    from cocotb_tools.runner import get_runner
    here = Path(__file__).parent
    r = get_runner("icarus")
    r.build(sources=[here / "crc32_byte.v"], hdl_toplevel="crc32_byte", build_dir=here / "sim_build_crc32", always=True, timescale=("1ns", "1ps"))
    r.test(hdl_toplevel="crc32_byte", test_module="test_crc32", test_dir=here, build_dir=here / "sim_build_crc32")
