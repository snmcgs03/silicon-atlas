"""An 8-bit enable counter in Amaranth (Python), turned into Verilog (Silicon Atlas, Volume 25).
Run:  python3 counter_amaranth.py   -> writes counter_amaranth.v   (needs: pip install amaranth)"""
from amaranth import Module, Signal, Elaboratable
from amaranth.back import verilog

class Counter(Elaboratable):
    def __init__(self, width):
        self.en = Signal()
        self.out = Signal(width)

    def elaborate(self, platform):
        m = Module()
        with m.If(self.en):
            m.d.sync += self.out.eq(self.out + 1)   # a register on the default clock domain
        return m

if __name__ == "__main__":
    c = Counter(8)
    open("counter_amaranth.v", "w").write(verilog.convert(c, name="counter", ports=[c.en, c.out]))
    print("wrote counter_amaranth.v")
