"""Proving Ground problem set, part 6: DSLX to RTL (Volume 25).

Each problem shows a DSLX function and asks for the Verilog module that Google XLS would generate from it:
the same ports (one input per DSLX parameter, the result on `out`) and the same function for every input.
Each reference was proved equivalent to the module XLS v0.0.0-11580-ga4435354f generated from the DSLX shown,
with a Yosys miter and SAT (tools/xls/prove_dslx_refs.sh).
"""
import html
from lab_problems3 import Q, T

def D(src, extra=""):
    """The spec: the DSLX source and a note."""
    return ('<p>Write the Verilog module that XLS generates from this DSLX function: one input per parameter, '
            'the result on <code>out</code>, the same value for every input.</p>'
            f'<pre class="code">{html.escape(src.strip())}</pre>' + extra)

CH = "vol25.html#dslx"
PROBLEMS6 = [
Q("dx_popcount", "DSLX to RTL: population count", "HLS", "DSLX to RTL", 1, "popcount8",
  "  input  logic [7:0] x,\n  output logic [3:0] out",
  "  always_comb begin\n    out = 4'd0;\n    for (int i = 0; i < 8; i++) out = out + {3'd0, x[i]};\n  end",
  D("""fn popcount8(x: u8) -> u4 {
  for (i, n): (u32, u4) in u32:0..u32:8 { n + ((x >> i) as u4 & u4:1) }(u4:0)
}""", "<p>The loop is unrolled: eight 1-bit additions into a 4-bit accumulator.</p>"),
  "A DSLX for loop is unrolled; in Verilog a for loop in always_comb does the same.", CH),

Q("dx_satadd", "DSLX to RTL: saturating add", "HLS", "DSLX to RTL", 1, "sat_add8",
  "  input  logic [7:0] a, b,\n  output logic [7:0] out",
  "  wire [8:0] s = {1'b0, a} + {1'b0, b};\n  assign out = s[8] ? 8'hff : s[7:0];",
  D("""fn sat_add8(a: u8, b: u8) -> u8 {
  let s = (a as u9) + (b as u9);
  if s[8+:u1] == u1:1 { u8:0xff } else { s as u8 }
}""", "<p><code>s[8+:u1]</code> is the 1-bit slice starting at bit 8: the carry.</p>"),
  "Widen to 9 bits; the carry selects all ones.", CH),

Q("dx_clz", "DSLX to RTL: count leading zeros", "HLS", "DSLX to RTL", 2, "clz8",
  "  input  logic [7:0] x,\n  output logic [3:0] out",
  "  always_comb begin\n    out = 4'd8;\n    for (int i = 0; i < 8; i++) if (x[i]) out = 4'(7 - i);\n  end",
  D("""fn clz8(x: u8) -> u4 {
  let (n, _) = for (i, (n, done)): (u32, (u4, bool)) in u32:0..u32:8 {
    let bit = (x >> (u32:7 - i)) as u1;
    if done || bit == u1:1 { (n, true) } else { (n + u4:1, false) }
  }((u4:0, false));
  n
}""", "<p>The accumulator is a tuple: the count and a flag that stops counting after the first 1. Zero gives 8.</p>"),
  "Scan from bit 0 upward and let the highest set bit win; or a priority encoder from the top.", CH),

Q("dx_absdiff", "DSLX to RTL: absolute difference", "HLS", "DSLX to RTL", 1, "abs_diff8",
  "  input  logic [7:0] a, b,\n  output logic [7:0] out",
  "  assign out = a > b ? a - b : b - a;",
  D("""fn abs_diff8(a: u8, b: u8) -> u8 { if a > b { a - b } else { b - a } }"""),
  "An if expression is a multiplexer.", CH),

Q("dx_graydec", "DSLX to RTL: Gray-code decoder", "HLS", "DSLX to RTL", 2, "gray_dec8",
  "  input  logic [7:0] g,\n  output logic [7:0] out",
  "  always_comb begin\n    out[7] = g[7];\n    for (int i = 6; i >= 0; i--) out[i] = out[i+1] ^ g[i];\n  end",
  D("""fn gray_dec8(g: u8) -> u8 {
  for (i, b): (u32, u8) in u32:0..u32:8 { b ^ (g >> i) }(u8:0)
}""", "<p>XOR of all right shifts of g: each output bit is the XOR of g's bits from that position up to bit 7.</p>"),
  "out[i] is the XOR of g[7:i]; build it from the top bit down.", CH),

Q("dx_bitrev", "DSLX to RTL: bit reverse", "HLS", "DSLX to RTL", 1, "bitrev8",
  "  input  logic [7:0] x,\n  output logic [7:0] out",
  "  always_comb for (int i = 0; i < 8; i++) out[i] = x[7 - i];",
  D("""fn bitrev8(x: u8) -> u8 { rev(x) }""", "<p><code>rev</code> is a DSLX built-in: bit 0 swaps with bit 7 and so on. It costs only wires.</p>"),
  "No gates at all: just wiring.", CH),

Q("dx_max3", "DSLX to RTL: maximum of three", "HLS", "DSLX to RTL", 1, "max3",
  "  input  logic [7:0] a, b, c,\n  output logic [7:0] out",
  "  wire [7:0] m = a > b ? a : b;\n  assign out = m > c ? m : c;",
  D("""fn max3(a: u8, b: u8, c: u8) -> u8 {
  let m = if a > b { a } else { b };
  if m > c { m } else { c }
}"""),
  "Two comparators and two multiplexers in series.", CH),

Q("dx_parity", "DSLX to RTL: parity of a word", "HLS", "DSLX to RTL", 1, "parity32",
  "  input  logic [31:0] x,\n  output logic        out",
  "  assign out = ^x;",
  D("""fn parity32(x: u32) -> u1 { xor_reduce(x) }""", "<p><code>xor_reduce</code> is a DSLX built-in: the XOR of every bit.</p>"),
  "Verilog has a reduction XOR operator.", CH),

Q("dx_alu", "DSLX to RTL: ALU from an enum and match", "HLS", "DSLX to RTL", 2, "alu8",
  "  input  logic [1:0] op,\n  input  logic [7:0] a, b,\n  output logic [7:0] out",
  "  always_comb case (op)\n    2'd0: out = a + b;\n    2'd1: out = a - b;\n    2'd2: out = a & b;\n    default: out = a | b;\n  endcase",
  D("""enum Op : u2 { ADD = 0, SUB = 1, AND = 2, OR = 3 }
fn alu8(op: Op, a: u8, b: u8) -> u8 {
  match op { Op::ADD => a + b, Op::SUB => a - b, Op::AND => a & b, Op::OR => a | b }
}""", "<p>An enum becomes its underlying bits on the port: <code>op</code> is 2 bits. Arithmetic wraps modulo 256.</p>"),
  "A match on every enum value is a case statement.", CH),

Q("dx_crc8", "DSLX to RTL: CRC-8 byte update", "HLS", "DSLX to RTL", 2, "crc8_byte",
  "  input  logic [7:0] crc, data,\n  output logic [7:0] out",
  "  always_comb begin\n    out = crc ^ data;\n    for (int i = 0; i < 8; i++) out = out[7] ? (out << 1) ^ 8'h07 : out << 1;\n  end",
  D("""fn crc8_byte(crc: u8, data: u8) -> u8 {
  for (_, c): (u32, u8) in u32:0..u32:8 {
    let mask = -((c >> u8:7) & u8:1);
    (c << u8:1) ^ (u8:0x07 & mask)
  }(crc ^ data)
}""", "<p>CRC-8 with polynomial x<sup>8</sup>+x<sup>2</sup>+x+1 (0x07), MSB first. From 0, the bytes of \"123456789\" give 0xF4. Compare with the CRC-32 example in Volume 25.</p>"),
  "mask is all ones when the top bit is 1, so the XOR happens only then.", "vol25.html#xlscrc"),

Q("dx_luma", "DSLX to RTL: luma from a struct", "HLS", "DSLX to RTL", 2, "luma",
  "  input  logic [23:0] p,\n  output logic [7:0]  out",
  "  wire [15:0] y = p[23:16] * 16'd77 + p[15:8] * 16'd150 + p[7:0] * 16'd29;\n  assign out = y[15:8];",
  D("""struct Pixel { r: u8, g: u8, b: u8 }
fn luma(p: Pixel) -> u8 {
  (((p.r as u16) * u16:77 + (p.g as u16) * u16:150 + (p.b as u16) * u16:29) >> u16:8) as u8
}""", "<p>A struct is flattened into one port with the first field in the most significant bits: r is <code>p[23:16]</code>, g <code>p[15:8]</code>, b <code>p[7:0]</code>. The weights add to 256, so white stays 255.</p>"),
  "Three constant multiplies in 16 bits, then keep the top byte.", CH),
]
