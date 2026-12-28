"""cocotb test: the XLS-generated accum.v (a proc with ready/valid channels) as a stream (Silicon Atlas, Volume 25).
Run:  python3 test_accum.py      (needs cocotb 2.x and Icarus Verilog)"""
import random
from pathlib import Path
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, ReadOnly

@cocotb.test()
async def running_sum_with_backpressure(dut):
    # XLS names channel ports with a leading underscore; cocotb reaches those through _id()
    in_d, in_v, in_r = (dut._id(n, extended=False) for n in ('_in_ch', '_in_ch_vld', '_in_ch_rdy'))
    out_d, out_v, out_r = (dut._id(n, extended=False) for n in ('_out_ch', '_out_ch_vld', '_out_ch_rdy'))
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 1; in_v.value = 0; out_r.value = 0
    for _ in range(3): await RisingEdge(dut.clk)
    dut.rst.value = 0
    rng = random.Random(7)
    values = [rng.randrange(1 << 16) for _ in range(100)]
    expect, total = [], 0
    for v in values: total = (total + v) & 0xFFFFFFFF; expect.append(total)
    got, i = [], 0
    while len(got) < len(values):
        # drive the input channel; randomly stall the output channel
        in_v.value = 1 if i < len(values) else 0
        in_d.value = values[i] if i < len(values) else 0
        out_r.value = 1 if rng.random() < 0.6 else 0
        await ReadOnly()                                   # settled values just before the clock edge
        took = i < len(values) and int(in_r.value) == 1
        gave = int(out_v.value) == 1 and int(out_r.value) == 1
        if gave: got.append(int(out_d.value))
        await RisingEdge(dut.clk)                          # transfers happen on this edge
        if took: i += 1
    assert got == expect
    dut._log.info("100 values summed correctly under random back-pressure")

if __name__ == "__main__":
    from cocotb_tools.runner import get_runner
    here = Path(__file__).parent
    r = get_runner("icarus")
    r.build(sources=[here / "accum.v"], hdl_toplevel="accum", build_dir=here / "sim_build_accum", always=True, timescale=("1ns", "1ps"))
    r.test(hdl_toplevel="accum", test_module="test_accum", test_dir=here, build_dir=here / "sim_build_accum")
