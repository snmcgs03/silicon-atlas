"""Proving Ground problem set, part 3: sixty more designs across datapath, control, memory, protocols and RISC-V.

Each problem is written once: a port list shared by the starter and the reference, a body for the reference.
"""
R = ("rst", 1)

def T(rows):
    return "<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>" + "".join(
        f"<tr><td>{a}</td><td>{b}</td><td>{c}</td><td>{d}</td></tr>" for a, b, c, d in rows) + "</table>"

def Q(id, title, track, area, level, top, ports, body, spec, hint, ch, rst=None, cycles=None):
    return dict(id=id, title=title, track=track, area=area, kind="implement", level=level, top=top, rst=rst, cycles=cycles, ch=ch,
                spec=spec, hint=hint, starter=f"module {top} (\n{ports}\n);\nendmodule\n",
                ref=f"module {top} (\n{ports}\n);\n{body}\nendmodule\n")

PROBLEMS3 = [
# ================================================================ combinational datapath
Q("addsub8", "Adder-subtractor with flags", "RTL design", "Datapath", 1, "addsub8",
  "  input  logic [7:0] a, b,\n  input  logic       sub,\n  output logic [7:0] y,\n  output logic       c, v, z, n",
  "  wire [8:0] r = sub ? {1'b0, a} + {1'b0, ~b} + 9'd1 : {1'b0, a} + {1'b0, b};\n  assign y = r[7:0];\n  assign c = r[8];\n  assign v = (a[7] == (b[7] ^ sub)) && (y[7] != a[7]);\n  assign z = y == 0;\n  assign n = y[7];",
  "<p>One adder computes <code>a + b</code> (sub = 0) or <code>a - b</code> as <code>a + ~b + 1</code> (sub = 1), and sets the four ALU flags.</p>" + T([
   ("y", "out", "8", "result"), ("c", "out", "1", "carry out of bit 7 of the 9-bit sum (for subtract: 1 means no borrow)"),
   ("v", "out", "1", "signed overflow"), ("z", "out", "1", "result is zero"), ("n", "out", "1", "result bit 7")]),
  "Signed overflow: the operands (b inverted when subtracting) have the same sign and the result's sign differs.", "vol0.html#arith"),

Q("abs8", "Signed absolute value, saturating", "RTL design", "Datapath", 1, "abs8",
  "  input  logic signed [7:0] x,\n  output logic        [7:0] y",
  "  assign y = x == -128 ? 8'd127 : x[7] ? -x : x;",
  "<p><code>y = |x|</code> for signed 8-bit x. The one value with no positive counterpart, -128, saturates to 127.</p>",
  "Two's complement has one more negative value than positive ones.", "vol1.html#numbers"),

Q("minmax", "Minimum and maximum", "RTL design", "Combinational", 1, "minmax",
  "  input  logic [7:0] a, b,\n  input  logic       sgn,\n  output logic [7:0] mn, mx",
  "  wire lt = sgn ? $signed(a) < $signed(b) : a < b;\n  assign mn = lt ? a : b;\n  assign mx = lt ? b : a;",
  "<p>Output the smaller and larger of a and b, compared unsigned (<code>sgn</code> = 0) or signed (<code>sgn</code> = 1), as RISC-V Zbb's min/max/minu/maxu do. When equal, both outputs are that value.</p>",
  "One comparator, two muxes.", "vol2.html#bext"),

Q("max4", "Maximum of four", "RTL design", "Combinational", 1, "max4",
  "  input  logic [5:0] a, b, c, d,\n  output logic [5:0] m,\n  output logic [1:0] idx",
  "  wire [5:0] m1 = a >= b ? a : b;\n  wire [1:0] i1 = a >= b ? 2'd0 : 2'd1;\n  wire [5:0] m2 = c >= d ? c : d;\n  wire [1:0] i2 = c >= d ? 2'd2 : 2'd3;\n  assign m = m1 >= m2 ? m1 : m2;\n  assign idx = m1 >= m2 ? i1 : i2;",
  "<p>The maximum of four unsigned 6-bit values and its index (0 = a ... 3 = d). On ties, the <b>lowest</b> index wins.</p>",
  "A tree of two-input comparisons; '&gt;=' on the left side keeps the lowest index on ties.", "vol0.html#combo"),

Q("bin2bcd", "Binary to BCD", "RTL design", "Datapath", 2, "bin2bcd",
  "  input  logic [7:0]  b,\n  output logic [11:0] bcd",
  "  assign bcd = {4'(b / 100), 4'((b / 10) % 10), 4'(b % 10)};",
  "<p>Convert an 8-bit binary number (0..255) to three BCD digits: <code>bcd[11:8]</code> hundreds, <code>[7:4]</code> tens, <code>[3:0]</code> ones.</p>",
  "Double dabble: shift left, and before each shift add 3 to any digit that is 5 or more. Division and modulo by constants also synthesise.", "vol0.html#arith"),

Q("seg7", "Hex to seven-segment", "RTL design", "Combinational", 1, "seg7",
  "  input  logic [3:0] h,\n  output logic [6:0] seg",
  "  always_comb case (h)\n    4'h0: seg = 7'h3F; 4'h1: seg = 7'h06; 4'h2: seg = 7'h5B; 4'h3: seg = 7'h4F;\n    4'h4: seg = 7'h66; 4'h5: seg = 7'h6D; 4'h6: seg = 7'h7D; 4'h7: seg = 7'h07;\n    4'h8: seg = 7'h7F; 4'h9: seg = 7'h6F; 4'hA: seg = 7'h77; 4'hB: seg = 7'h7C;\n    4'hC: seg = 7'h39; 4'hD: seg = 7'h5E; 4'hE: seg = 7'h79; default: seg = 7'h71;\n  endcase",
  "<p>Drive an active-high seven-segment display, <code>seg = {g, f, e, d, c, b, a}</code>, for hex digits 0-F (lower-case b and d).</p><table><tr><th>h</th><th>seg</th><th>h</th><th>seg</th></tr><tr><td>0</td><td>3F</td><td>8</td><td>7F</td></tr><tr><td>1</td><td>06</td><td>9</td><td>6F</td></tr><tr><td>2</td><td>5B</td><td>A</td><td>77</td></tr><tr><td>3</td><td>4F</td><td>B</td><td>7C</td></tr><tr><td>4</td><td>66</td><td>C</td><td>39</td></tr><tr><td>5</td><td>6D</td><td>D</td><td>5E</td></tr><tr><td>6</td><td>7D</td><td>E</td><td>79</td></tr><tr><td>7</td><td>07</td><td>F</td><td>71</td></tr></table>",
  "A case statement is a ROM.", "vol0.html#combo"),

Q("thermo", "Binary to thermometer code", "RTL design", "Combinational", 1, "thermo",
  "  input  logic [2:0] n,\n  output logic [6:0] t",
  "  assign t = (7'd1 << n) - 7'd1;",
  "<p>Thermometer code: the lowest <code>n</code> bits of <code>t</code> are 1, the rest 0 (n = 0 gives 0000000, n = 7 gives 1111111). Flash ADCs produce it; DACs and FIFOs consume it.</p>",
  "(1 &lt;&lt; n) - 1.", "vol9.html#adc"),

Q("extend", "Sign and zero extension unit", "Architecture", "RISC-V datapath", 1, "extend",
  "  input  logic [15:0] x,\n  input  logic [1:0]  mode,\n  output logic [15:0] y",
  "  always_comb case (mode)\n    2'd0: y = {{8{x[7]}}, x[7:0]};\n    2'd1: y = {8'd0, x[7:0]};\n    2'd2: y = {{12{x[3]}}, x[3:0]};\n    default: y = x;\n  endcase",
  "<p>mode 0: sign-extend the low byte; 1: zero-extend the low byte; 2: sign-extend the low nibble; 3: pass x through.</p>",
  "Replicate the sign bit with {N{bit}}.", "vol1.html#numbers"),

Q("funnel", "Funnel shifter", "RTL design", "Datapath", 2, "funnel",
  "  input  logic [7:0] hi, lo,\n  input  logic [2:0] s,\n  output logic [7:0] y",
  "  wire [15:0] w = {hi, lo} >> s;\n  assign y = w[7:0];",
  "<p>Concatenate <code>{hi, lo}</code> into 16 bits, shift right by <code>s</code> (0..7), output the low 8 bits. Rotates and wide shifts are built from this block.</p>",
  "A rotate right is a funnel shift with hi = lo.", "vol2.html#bext"),

Q("asr8", "Arithmetic shift right", "RTL design", "Datapath", 1, "asr8",
  "  input  logic [7:0] x,\n  input  logic [2:0] s,\n  input  logic       arith,\n  output logic [7:0] y",
  "  assign y = arith ? 8'($signed(x) >>> s) : x >> s;",
  "<p>Shift x right by s: fill with copies of bit 7 when <code>arith</code> = 1 (sra), with zeros when 0 (srl).</p>",
  "&gt;&gt;&gt; only sign-fills when its left operand is signed.", "vol1.html#instructions"),

Q("bswap", "Byte and bit reordering", "RTL design", "Combinational", 1, "bswap",
  "  input  logic [31:0] x,\n  input  logic [1:0]  mode,\n  output logic [31:0] y",
  "  always_comb case (mode)\n    2'd0: y = x;\n    2'd1: y = {x[7:0], x[15:8], x[23:16], x[31:24]};\n    2'd2: y = {x[15:0], x[31:16]};\n    default: for (int i = 0; i < 32; i++) y[i] = x[31 - i];\n  endcase",
  "<p>mode 0: unchanged; 1: reverse the byte order (rev8, endianness swap); 2: swap the two halves; 3: reverse all 32 bits.</p>",
  "Wiring only: no gates are needed.", "vol2.html#bext"),

Q("ohmux", "One-hot multiplexer", "RTL design", "Combinational", 1, "ohmux",
  "  input  logic [3:0] sel,\n  input  logic [7:0] d0, d1, d2, d3,\n  output logic [7:0] y",
  "  assign y = ({8{sel[0]}} & d0) | ({8{sel[1]}} & d1) | ({8{sel[2]}} & d2) | ({8{sel[3]}} & d3);",
  "<p>An AND-OR multiplexer driven by a one-hot select: y is the OR of every input whose select bit is 1 (0 if none). This is the mux real data paths use after an arbiter.</p>",
  "Mask each input with its replicated select bit.", "vol4.html#caches"),

Q("isolate", "Isolate lowest and highest set bits", "RTL design", "Combinational", 2, "isolate",
  "  input  logic [7:0] x,\n  output logic [7:0] lo, hi",
  "  assign lo = x & (~x + 8'd1);\n  always_comb begin hi = 0; for (int i = 0; i < 8; i++) if (x[i]) hi = 8'd1 << i; end",
  "<p><code>lo</code>: only the lowest set bit of x kept; <code>hi</code>: only the highest. Both 0 when x = 0.</p>",
  "x &amp; -x isolates the lowest set bit.", "vol2.html#bext"),

Q("tzc8", "Trailing-zero count", "RTL design", "Combinational", 1, "tzc8",
  "  input  logic [7:0] x,\n  output logic [3:0] n",
  "  always_comb begin n = 8; for (int i = 7; i >= 0; i--) if (x[i]) n = 4'(i); end",
  "<p>Count the zeros below the lowest set bit (ctz in Zbb). x = 0 gives 8.</p>",
  "Scan from the top down so the last match is the lowest bit.", "vol2.html#bext"),

Q("inrange", "Range check", "RTL design", "Combinational", 1, "inrange",
  "  input  logic [7:0] x, lo, hi,\n  output logic       in",
  "  assign in = (x >= lo) && (x <= hi);",
  "<p><code>in</code> = 1 when lo &#8804; x &#8804; hi (unsigned, inclusive). If lo &gt; hi the range is empty.</p>",
  "Two comparators and an AND: the building block of PMP and address decoders.", "vol3.html#pmp"),

Q("mul4", "4-bit multiplier", "RTL design", "Datapath", 2, "mul4",
  "  input  logic [3:0] a, b,\n  input  logic       sgn,\n  output logic [7:0] p",
  "  assign p = sgn ? 8'($signed(a) * $signed(b)) : a * b;",
  "<p>Multiply two 4-bit numbers, unsigned (sgn = 0) or signed two's complement (sgn = 1), giving the full 8-bit product.</p>",
  "Sign-extend both operands to 8 bits for the signed case, then one unsigned 8-bit multiply's low byte is correct.", "vol2.html#mext"),

Q("hamdist", "Hamming distance", "RTL design", "Combinational", 1, "hamdist",
  "  input  logic [7:0] a, b,\n  output logic [3:0] d,\n  output logic       near",
  "  wire [7:0] x = a ^ b;\n  assign d = x[0]+x[1]+x[2]+x[3]+x[4]+x[5]+x[6]+x[7];\n  assign near = d <= 1;",
  "<p><code>d</code>: number of bit positions where a and b differ; <code>near</code>: 1 if they differ in at most one bit.</p>",
  "Popcount of the XOR.", "vol7.html#chcoding"),

Q("fp16cls", "Half-precision classifier", "Architecture", "Floating point", 2, "fp16cls",
  "  input  logic [15:0] f,\n  output logic [5:0]  cls",
  "  wire s = f[15]; wire [4:0] e = f[14:10]; wire [9:0] m = f[9:0];\n  assign cls[0] = e == 0 && m == 0;\n  assign cls[1] = e == 0 && m != 0;\n  assign cls[2] = e != 0 && e != 31;\n  assign cls[3] = e == 31 && m == 0;\n  assign cls[4] = e == 31 && m != 0;\n  assign cls[5] = s;",
  "<p>Classify an IEEE 754 half-precision value (1 sign, 5 exponent, 10 mantissa bits), like the RISC-V fclass instruction does.</p><table><tr><th>Bit</th><th>Meaning</th></tr><tr><td>cls[0]</td><td>zero (exp 0, mantissa 0)</td></tr><tr><td>cls[1]</td><td>subnormal (exp 0, mantissa &#8800; 0)</td></tr><tr><td>cls[2]</td><td>normal (exp 1..30)</td></tr><tr><td>cls[3]</td><td>infinity (exp 31, mantissa 0)</td></tr><tr><td>cls[4]</td><td>NaN (exp 31, mantissa &#8800; 0)</td></tr><tr><td>cls[5]</td><td>sign bit</td></tr></table>",
  "Decode the exponent field: all zeros, all ones, or in between.", "vol2.html#ieee754"),

Q("rvtype", "RISC-V format decoder", "Architecture", "RISC-V datapath", 2, "rvtype",
  "  input  logic [6:0] op,\n  output logic [5:0] fmt,\n  output logic       illegal",
  "  always_comb begin fmt = 0; illegal = 0;\n    case (op)\n      7'b0110011: fmt[0] = 1;\n      7'b0010011, 7'b0000011, 7'b1100111, 7'b1110011: fmt[1] = 1;\n      7'b0100011: fmt[2] = 1;\n      7'b1100011: fmt[3] = 1;\n      7'b0110111, 7'b0010111: fmt[4] = 1;\n      7'b1101111: fmt[5] = 1;\n      default: illegal = 1;\n    endcase\n  end",
  "<p>Decode the RV32I opcode (instr[6:0]) into a one-hot format: fmt[0] R (OP 0110011), [1] I (OP-IMM 0010011, LOAD 0000011, JALR 1100111, SYSTEM 1110011), [2] S (STORE 0100011), [3] B (BRANCH 1100011), [4] U (LUI 0110111, AUIPC 0010111), [5] J (JAL 1101111). Any other opcode: fmt = 0 and <code>illegal</code> = 1.</p>",
  "A case on the opcode with a default for illegal.", "vol1.html#formats"),

Q("jtarget", "Jump and branch target", "Architecture", "RISC-V datapath", 1, "jtarget",
  "  input  logic [15:0] pc, rs1, imm,\n  input  logic       jalr,\n  output logic [15:0] tgt,\n  output logic       misal",
  "  wire [15:0] s = jalr ? rs1 + imm : pc + imm;\n  assign tgt = jalr ? {s[15:1], 1'b0} : s;\n  assign misal = tgt[1];",
  "<p>Compute the target: <code>pc + imm</code> for jal and branches; <code>(rs1 + imm)</code> with bit 0 cleared for jalr. <code>misal</code> = 1 when the target is not 4-byte aligned (bit 1 set; an RV32I core without C raises an exception).</p>",
  "jalr clears bit 0; that is in the specification, not an optimisation.", "vol1.html#instructions"),

Q("adec", "Address decoder", "SoC", "Interconnect", 2, "adec",
  "  input  logic [15:0] a,\n  output logic [3:0]  sel,\n  output logic       err",
  "  assign sel[0] = a[15:12] == 4'h0;\n  assign sel[1] = a[15:12] == 4'h1;\n  assign sel[2] = a[15:8] == 8'h20;\n  assign sel[3] = a[15:14] == 2'b11;\n  assign err = sel == 0;",
  "<p>Decode a 16-bit address map (one-hot <code>sel</code>, <code>err</code> when no region matches, as a default slave would).</p><table><tr><th>Region</th><th>Range</th></tr><tr><td>0 ROM</td><td>0x0000-0x0FFF</td></tr><tr><td>1 RAM</td><td>0x1000-0x1FFF</td></tr><tr><td>2 UART</td><td>0x2000-0x20FF</td></tr><tr><td>3 DRAM window</td><td>0xC000-0xFFFF</td></tr></table>",
  "Size-aligned regions decode with a mask compare of the top bits.", "vol6.html#socgen"),

Q("cross4k", "AXI 4 KB boundary check", "Protocols", "AMBA", 2, "cross4k",
  "  input  logic [15:0] addr,\n  input  logic [3:0]  len,\n  input  logic [1:0]  size,\n  output logic       cross",
  "  wire [16:0] last = addr + ((len + 5'd1) << size) - 17'd1;\n  assign cross = last[16:12] != {1'b0, addr[15:12]};",
  "<p>An INCR burst of <code>len+1</code> beats of <code>2<sup>size</sup></code> bytes starting at <code>addr</code> must not cross a 4 KB boundary. <code>cross</code> = 1 when the burst's last byte lies in a different 4 KB page than its first byte.</p>",
  "Compute the address of the last byte (with one extra bit for overflow) and compare the page numbers.", "vol6.html#buses"),

Q("wrapaddr", "AXI WRAP burst addresses", "Protocols", "AMBA", 3, "wrapaddr",
  "  input  logic [7:0] addr,\n  input  logic [1:0] len,\n  output logic [7:0] nxt",
  "  wire [5:0] bytes = (len == 0) ? 6'd8 : (len == 1) ? 6'd16 : (len == 2) ? 6'd32 : 6'd64;\n  wire [7:0] mask = 8'(bytes - 1);\n  wire [7:0] inc = addr + 8'd4;\n  assign nxt = (addr & ~mask) | (inc & mask);",
  "<p>A WRAP burst of 4-byte beats wraps within an aligned block of 2, 4, 8 or 16 beats (<code>len</code> = 0..3, block 8, 16, 32 or 64 bytes). Given the current beat address, output the next one: add 4, and wrap to the start of the block when the end is passed.</p>",
  "Keep the block-aligned upper bits; increment only the bits inside the block.", "vol6.html#buses"),

Q("strbmerge", "Byte-strobe merge", "Protocols", "AMBA", 1, "strbmerge",
  "  input  logic [31:0] old, wdata,\n  input  logic [3:0]  strb,\n  output logic [31:0] merged",
  "  wire [31:0] m = {{8{strb[3]}}, {8{strb[2]}}, {8{strb[1]}}, {8{strb[0]}}};\n  assign merged = (wdata & m) | (old & ~m);",
  "<p>An AXI write with byte strobes updates only the strobed bytes: byte i of <code>merged</code> is byte i of <code>wdata</code> if <code>strb[i]</code>, else byte i of <code>old</code>.</p>",
  "Expand each strobe bit to a byte mask.", "vol6.html#buses"),

# ================================================================ sequential: counters, timers, shifters
Q("loadcnt", "Loadable counter", "RTL design", "Sequential", 1, "loadcnt",
  "  input  logic       clk, rst, en, load,\n  input  logic [3:0] d,\n  output logic [3:0] q,\n  output logic       tc",
  "  always_ff @(posedge clk) if (rst) q <= 0; else if (load) q <= d; else if (en) q <= q + 1'b1;\n  assign tc = q == 4'hF;",
  "<p>A 4-bit counter: reset to 0; <code>load</code> (priority over en) loads d; otherwise counts up when en. <code>tc</code> (combinational) is 1 at 15.</p>",
  "Priority order is part of the specification: reset, load, enable.", "vol0.html#seq", R, 20),

Q("ring4", "Ring counter", "RTL design", "Sequential", 1, "ring4",
  "  input  logic       clk, rst, en,\n  output logic [3:0] q",
  "  always_ff @(posedge clk) if (rst) q <= 4'b0001; else if (en) q <= {q[2:0], q[3]};",
  "<p>A one-hot ring counter: reset to 0001; each enabled cycle rotate left (0001, 0010, 0100, 1000, 0001...).</p>",
  "Rotate with a concatenation.", "vol0.html#seq", R, 14),

Q("pdiv", "Programmable clock-enable divider", "RTL design", "Sequential", 2, "pdiv",
  "  input  logic       clk, rst,\n  input  logic [3:0] n,\n  output logic       tick",
  "  logic [3:0] c;\n  always_ff @(posedge clk) if (rst) c <= 0; else if (c >= n) c <= 0; else c <= c + 1'b1;\n  assign tick = c >= n;",
  "<p>Generate a one-cycle <code>tick</code> every n+1 cycles: a counter runs 0..n and wraps; <code>tick</code> is 1 while the counter is at (or above) n. If n changes downwards below the counter, the counter wraps at the next cycle.</p>",
  "Compare with &gt;= so a smaller n written mid-count does not leave the counter running to 15.", "vol6.html#clkrst", R, 20),

Q("piso8", "Parallel-in, serial-out shifter", "RTL design", "Sequential", 1, "piso8",
  "  input  logic       clk, rst, load,\n  input  logic [7:0] d,\n  output logic       sout",
  "  logic [7:0] s;\n  always_ff @(posedge clk) if (rst) s <= 0; else if (load) s <= d; else s <= {s[6:0], 1'b0};\n  assign sout = s[7];",
  "<p>Load d on <code>load</code>; otherwise shift left each cycle, filling with 0. <code>sout</code> is the MSB (so data leaves MSB first).</p>",
  "The transmit half of an SPI shifter.", "vol6.html#periph", R, 16),

Q("deser8", "Deserialiser with byte valid", "Protocols", "Serial", 2, "deser8",
  "  input  logic       clk, rst, en, sin,\n  output logic [7:0] byte_o,\n  output logic       valid",
  "  logic [7:0] s; logic [2:0] n;\n  always_ff @(posedge clk)\n    if (rst) begin s <= 0; n <= 0; byte_o <= 0; valid <= 0; end\n    else begin\n      valid <= 0;\n      if (en) begin\n        s <= {s[6:0], sin}; n <= n + 1'b1;\n        if (n == 7) begin byte_o <= {s[6:0], sin}; valid <= 1; end\n      end\n    end",
  "<p>Collect serial bits (MSB first) on each cycle with <code>en</code>. After every 8th enabled bit, register the byte to <code>byte_o</code> and pulse <code>valid</code> for one cycle (both registered, so they appear the cycle after the 8th bit).</p>",
  "A 3-bit bit counter; the last bit is not yet in the shift register when you capture, so include it explicitly.", "vol6.html#periph", R, 22),

Q("seq110", "Moore detector for 110", "RTL design", "FSM", 2, "seq110",
  "  input  logic clk, rst, x,\n  output logic hit",
  "  logic [1:0] st;\n  always_ff @(posedge clk)\n    if (rst) st <= 0;\n    else case (st)\n      2'd0: st <= x ? 2'd1 : 2'd0;\n      2'd1: st <= x ? 2'd2 : 2'd0;\n      2'd2: st <= x ? 2'd2 : 2'd3;\n      default: st <= x ? 2'd1 : 2'd0;\n    endcase\n  assign hit = st == 2'd3;",
  "<p>A Moore machine: <code>hit</code> depends only on the state and is 1 for the cycle <b>after</b> the last three inputs were 1, 1, 0. Overlaps are allowed (1110110 hits twice).</p>",
  "Four states: nothing, saw 1, saw 11, saw 110 (the output state).", "vol0.html#fsm", R, 20),

Q("vend", "Vending machine", "RTL design", "FSM", 2, "vend",
  "  input  logic       clk, rst, nickel, dime,\n  output logic       vend,\n  output logic [3:0] change",
  "  logic [4:0] credit;\n  wire [4:0] add = dime ? 5'd10 : nickel ? 5'd5 : 5'd0;\n  wire [4:0] sum = credit + add;\n  always_ff @(posedge clk)\n    if (rst) begin credit <= 0; vend <= 0; change <= 0; end\n    else if (sum >= 15) begin vend <= 1; change <= 4'(sum - 15); credit <= 0; end\n    else begin vend <= 0; change <= 0; credit <= sum; end",
  "<p>An item costs 15. Each cycle a coin may be inserted (<code>dime</code> = 10 takes priority over <code>nickel</code> = 5). When the credit reaches 15 or more, the next cycle <code>vend</code> = 1 with <code>change</code> = credit - 15 (registered), and the credit resets. Otherwise <code>vend</code> = 0 and <code>change</code> = 0.</p>",
  "Track the credit; the outputs are registered decisions.", "vol0.html#fsm", R, 16),

Q("hs4", "Four-phase handshake receiver", "Protocols", "Handshakes", 2, "hs4",
  "  input  logic       clk, rst, req,\n  input  logic [7:0] data,\n  output logic       ack,\n  output logic [7:0] q",
  "  always_ff @(posedge clk)\n    if (rst) begin ack <= 0; q <= 0; end\n    else if (req && !ack) begin ack <= 1; q <= data; end\n    else if (!req && ack) ack <= 0;",
  "<p>Four-phase (return-to-zero) handshake: when <code>req</code> rises and <code>ack</code> is low, capture <code>data</code> into q and raise ack; when req falls, drop ack. All registered.</p>",
  "req high &amp; ack low: capture; req low &amp; ack high: release. The pair req/ack goes through all four combinations per transfer.", "vol6.html#clkrst", R, 16),

Q("psync", "Toggle pulse synchroniser", "RTL design", "CDC", 2, "psync",
  "  input  logic clk, rst, p,\n  output logic q",
  "  logic t, s1, s2, s3;\n  always_ff @(posedge clk) if (rst) begin t <= 0; s1 <= 0; s2 <= 0; s3 <= 0; end\n    else begin t <= t ^ p; s1 <= t; s2 <= s1; s3 <= s2; end\n  assign q = s2 ^ s3;",
  "<p>A one-clock model of a pulse crossing: each input pulse toggles a flop t; t passes through two synchroniser flops s1, s2 and one more s3; the output pulse is <code>q = s2 ^ s3</code>. All flops reset to 0.</p>",
  "A pulse becomes a level change, the level is synchronised, then an edge detector turns it back into a pulse.", "vol0.html#fifocdc", R, 16),

Q("bucket", "Token-bucket rate limiter", "SoC", "Flow control", 2, "bucket",
  "  input  logic       clk, rst, tick, req,\n  output logic       grant,\n  output logic [2:0] tokens",
  "  assign grant = req && tokens != 0;\n  always_ff @(posedge clk)\n    if (rst) tokens <= 3'd4;\n    else tokens <= tokens + (tick && tokens != 3'd4) - grant;",
  "<p>Reset with 4 tokens. Each cycle: <code>tick</code> adds a token (up to 4); a request is granted (combinationally) only if a token is available, and spends it. Both may happen in one cycle.</p>",
  "Like a credit counter, with a refill rate instead of returned credits.", "vol6.html#soclead", R, 18),

Q("timer", "Timer with prescaler and compare", "SoC", "Peripherals", 2, "timer",
  "  input  logic       clk, rst, en,\n  input  logic [7:0] cmp,\n  output logic [7:0] cnt,\n  output logic       irq",
  "  logic pre;\n  always_ff @(posedge clk)\n    if (rst) begin pre <= 0; cnt <= 0; irq <= 0; end\n    else if (en) begin\n      pre <= ~pre;\n      if (pre) begin\n        if (cnt == cmp) begin cnt <= 0; irq <= 1; end\n        else cnt <= cnt + 1'b1;\n      end\n    end",
  "<p>With <code>en</code>, a 1-bit prescaler divides the clock by 2. On each prescaler tick (when pre is 1), <code>cnt</code> counts up; when it equals <code>cmp</code> it wraps to 0 and sets the sticky <code>irq</code> (cleared only by reset).</p>",
  "Divide, count, compare, flag.", "vol6.html#periph", R, 20),

Q("pwmdb", "PWM with double-buffered duty", "SoC", "Peripherals", 2, "pwmdb",
  "  input  logic       clk, rst,\n  input  logic [2:0] duty_in,\n  output logic       out",
  "  logic [2:0] cnt, duty;\n  always_ff @(posedge clk)\n    if (rst) begin cnt <= 0; duty <= 0; end\n    else begin cnt <= cnt + 1'b1; if (cnt == 3'd7) duty <= duty_in; end\n  assign out = cnt < duty;",
  "<p>A 3-bit counter runs 0..7. The active duty is copied from <code>duty_in</code> only at the end of a period (when cnt = 7), so a change never cuts a period short. <code>out = cnt &lt; duty</code>. Reset: counter and duty 0.</p>",
  "A shadow register loaded at the period boundary.", "vol6.html#periph", R, 24),

Q("bcd60", "Seconds counter in BCD", "RTL design", "Sequential", 2, "bcd60",
  "  input  logic       clk, rst, sec,\n  output logic [3:0] tens, ones,\n  output logic       min",
  "  always_ff @(posedge clk)\n    if (rst) begin tens <= 0; ones <= 0; end\n    else if (sec) begin\n      if (ones == 9) begin ones <= 0; tens <= (tens == 5) ? 4'd0 : tens + 1'b1; end\n      else ones <= ones + 1'b1;\n    end\n  assign min = sec && ones == 9 && tens == 5;",
  "<p>Count seconds 00..59 in two BCD digits on each <code>sec</code> pulse. <code>min</code> (combinational) is 1 when a pulse arrives at 59, i.e. when the counter wraps to 00.</p>",
  "Two chained decade counters; the tens digit wraps at 5.", "vol0.html#seq", R, 30),

Q("lfsrg", "Galois LFSR", "RTL design", "Sequential", 2, "lfsrg",
  "  input  logic       clk, rst, en,\n  output logic [7:0] q",
  "  always_ff @(posedge clk) if (rst) q <= 8'h01; else if (en) q <= {1'b0, q[7:1]} ^ (q[0] ? 8'hB8 : 8'h00);",
  "<p>An 8-bit Galois LFSR shifting right: each enabled cycle, <code>q &lt;= (q &gt;&gt; 1) ^ (q[0] ? 8'hB8 : 0)</code>. Reset loads 01. (0xB8 is the tap mask for x<sup>8</sup>+x<sup>6</sup>+x<sup>5</sup>+x<sup>4</sup>+1 in this form.)</p>",
  "In Galois form the output bit is XORed into several stages at once: shorter critical path than the Fibonacci form.", "vol10.html#pcs", R, 20),

Q("crc16", "Serial CRC-16/CCITT", "Protocols", "Serial", 2, "crc16",
  "  input  logic        clk, rst, en, din,\n  output logic [15:0] crc",
  "  wire fb = crc[15] ^ din;\n  always_ff @(posedge clk) if (rst) crc <= 16'hFFFF; else if (en) crc <= {crc[14:0], 1'b0} ^ (fb ? 16'h1021 : 16'h0);",
  "<p>CRC-16/CCITT (polynomial 0x1021), MSB first, initial value FFFF. Each enabled cycle: <code>fb = crc[15] ^ din</code>; <code>crc &lt;= (crc &lt;&lt; 1) ^ (fb ? 16'h1021 : 0)</code>.</p>",
  "Same structure as CRC-8, wider register and polynomial.", "vol7.html#chcoding", R, 20),

Q("runmax", "Running maximum", "DSP", "Statistics", 1, "runmax",
  "  input  logic       clk, rst, clr, v,\n  input  logic [7:0] x,\n  output logic [7:0] mx",
  "  always_ff @(posedge clk) if (rst || clr) mx <= 0; else if (v && x > mx) mx <= x;",
  "<p>Track the largest unsigned sample seen since reset or <code>clr</code>. Samples count only when <code>v</code> is 1.</p>",
  "One comparator and a register.", "vol7.html#fixedpt", R, 16),

Q("iir1", "First-order IIR smoother", "DSP", "Filters", 2, "iir1",
  "  input  logic       clk, rst,\n  input  logic [7:0] x,\n  output logic [7:0] y",
  "  wire signed [9:0] d = $signed({2'b0, x}) - $signed({2'b0, y});\n  always_ff @(posedge clk) if (rst) y <= 0; else y <= 8'($signed({2'b0, y}) + (d >>> 2));",
  "<p>An exponential moving average: each cycle <code>y &lt;= y + ((x - y) &gt;&gt;&gt; 2)</code>, where the difference is computed signed in 10 bits and shifted arithmetically (rounding towards minus infinity). Reset clears y.</p>",
  "One subtractor, a shift, one adder: alpha = 1/4 without a multiplier.", "vol7.html#fixedpt", R, 12),

Q("satacc", "Saturating accumulator", "DSP", "Datapath", 2, "satacc",
  "  input  logic              clk, rst, clr, v,\n  input  logic signed [7:0]  x,\n  output logic signed [11:0] acc",
  "  wire signed [12:0] s = acc + x;\n  always_ff @(posedge clk)\n    if (rst || clr) acc <= 0;\n    else if (v) acc <= s > 2047 ? 12'sd2047 : s < -2048 ? -12'sd2048 : s[11:0];",
  "<p>Accumulate signed 8-bit samples (when v) into a signed 12-bit register, clamping to -2048..2047 instead of wrapping. <code>clr</code> clears it.</p>",
  "Add in 13 bits, then clamp.", "vol8.html#quant", R, 16),

Q("lifo4", "Stack (LIFO)", "RTL design", "FIFOs and arbiters", 2, "lifo4",
  "  input  logic       clk, rst, push, pop,\n  input  logic [7:0] d,\n  output logic [7:0] top,\n  output logic       full, empty",
  "  logic [7:0] m [4]; logic [2:0] sp;\n  assign full = sp == 4; assign empty = sp == 0;\n  assign top = empty ? 8'd0 : m[sp - 1'b1];\n  always_ff @(posedge clk)\n    if (rst) sp <= 0;\n    else if (push && !full) begin m[sp] <= d; sp <= sp + 1'b1; end\n    else if (pop && !empty) sp <= sp - 1'b1;",
  "<p>A 4-entry stack. <code>push</code> (if not full) writes d on top; otherwise <code>pop</code> (if not empty) removes the top. Push has priority when both are set. <code>top</code> shows the top entry (0 when empty).</p>",
  "A stack pointer instead of read and write pointers.", "vol0.html#memories", R, 10),

Q("sticky", "Arbiter that holds the grant", "RTL design", "FIFOs and arbiters", 2, "sticky",
  "  input  logic       clk, rst,\n  input  logic [1:0] req,\n  output logic [1:0] gnt",
  "  logic [1:0] cur;\n  always_comb begin\n    if (cur != 0 && (cur & req) != 0) gnt = cur;\n    else if (req[0]) gnt = 2'b01;\n    else if (req[1]) gnt = 2'b10;\n    else gnt = 2'b00;\n  end\n  always_ff @(posedge clk) if (rst) cur <= 0; else cur <= gnt;",
  "<p>Two requesters. A granted requester keeps the grant for as long as it keeps requesting (a burst is not interrupted). When the current owner stops, grant to requester 0 if requesting, else 1. <code>gnt</code> is combinational; the current owner is registered.</p>",
  "Remember last cycle's grant; it wins while still requested.", "vol0.html#fifocdc", R, 14),

Q("idpool", "Transaction ID pool", "SoC", "Interconnect", 2, "idpool",
  "  input  logic       clk, rst, alloc,\n  input  logic       free_v,\n  input  logic [1:0] free_id,\n  output logic       ok,\n  output logic [1:0] id,\n  output logic [3:0] busy",
  "  always_comb begin ok = 0; id = 0;\n    for (int i = 3; i >= 0; i--) if (!busy[i]) begin ok = 1; id = 2'(i); end end\n  always_ff @(posedge clk)\n    if (rst) busy <= 0;\n    else begin\n      if (free_v) busy[free_id] <= 0;\n      if (alloc && ok) busy[id] <= 1;\n    end",
  "<p>Four outstanding-transaction IDs. <code>ok</code>/<code>id</code> (combinational): the lowest free ID. On <code>alloc</code> with ok, mark it busy. On <code>free_v</code>, mark <code>free_id</code> free. If both target the same ID in one cycle, the allocation wins.</p>",
  "A busy bit-vector plus a find-first-zero.", "vol6.html#l2dir", R, 12),

Q("skid", "Skid buffer", "Protocols", "Handshakes", 3, "skid",
  "  input  logic       clk, rst,\n  input  logic       s_valid,\n  output logic       s_ready,\n  input  logic [7:0] s_data,\n  output logic       m_valid,\n  input  logic       m_ready,\n  output logic [7:0] m_data",
  "  logic [7:0] sk; logic skv;\n  assign s_ready = !skv;\n  always_ff @(posedge clk)\n    if (rst) begin m_valid <= 0; m_data <= 0; skv <= 0; sk <= 0; end\n    else begin\n      if (m_ready || !m_valid) begin\n        if (skv) begin m_data <= sk; m_valid <= 1; skv <= 0; end\n        else begin m_valid <= s_valid; if (s_valid) m_data <= s_data; end\n      end else if (s_valid && s_ready) begin sk <= s_data; skv <= 1; end\n    end",
  "<p>A two-register slice whose <code>s_ready</code> is registered (<code>s_ready = !skv</code>). Each cycle:</p><ul><li>If the output can move (<code>m_ready || !m_valid</code>): if the skid register holds an item, move it to the output; otherwise load the output from the input (<code>m_valid &lt;= s_valid</code>, data when valid).</li><li>Otherwise, if an input item arrives (<code>s_valid &amp;&amp; s_ready</code>), park it in the skid register.</li></ul><p>Reset: everything 0.</p>",
  "The skid register catches the one item sent in the cycle the output stalled, because the sender saw ready the cycle before.", "vol6.html#buses", R, 12),

Q("up816", "Width converter 8 to 16", "Protocols", "Handshakes", 2, "up816",
  "  input  logic        clk, rst, s_valid,\n  input  logic [7:0]  s_data,\n  output logic        m_valid,\n  output logic [15:0] m_data",
  "  logic half; logic [7:0] lo;\n  always_ff @(posedge clk)\n    if (rst) begin half <= 0; lo <= 0; m_valid <= 0; m_data <= 0; end\n    else begin\n      m_valid <= 0;\n      if (s_valid) begin\n        if (!half) begin lo <= s_data; half <= 1; end\n        else begin m_data <= {s_data, lo}; m_valid <= 1; half <= 0; end\n      end\n    end",
  "<p>Pack pairs of bytes into 16-bit words (no back-pressure): the first byte of a pair is the low byte. When the second byte arrives, register <code>m_data = {second, first}</code> and pulse <code>m_valid</code> for one cycle.</p>",
  "A half-full flag and a holding register for the low byte.", "vol6.html#buses", R, 14),

Q("pktcnt", "Stream packet counter", "Protocols", "Streams", 1, "pktcnt",
  "  input  logic       clk, rst, valid, ready, last,\n  output logic [3:0] beats, pkts",
  "  wire xfer = valid && ready;\n  always_ff @(posedge clk)\n    if (rst) begin beats <= 0; pkts <= 0; end\n    else if (xfer) begin beats <= last ? 4'd0 : beats + 1'b1; if (last) pkts <= pkts + 1'b1; end",
  "<p>On an AXI-Stream link, count transfers (valid &amp;&amp; ready). <code>beats</code> counts beats of the current packet and returns to 0 after the beat with <code>last</code>; <code>pkts</code> counts completed packets.</p>",
  "Only handshaken beats count.", "vol6.html#buses", R, 16),

Q("apbm", "APB master sequencer", "Protocols", "AMBA", 2, "apbm",
  "  input  logic clk, rst, start, pready,\n  output logic psel, penable, done",
  "  logic [1:0] st;\n  always_ff @(posedge clk)\n    if (rst) st <= 0;\n    else case (st)\n      2'd0: if (start) st <= 1;\n      2'd1: st <= 2;\n      2'd2: if (pready) st <= 3;\n      default: st <= 0;\n    endcase\n  assign psel = st == 1 || st == 2;\n  assign penable = st == 2;\n  assign done = st == 3;",
  "<p>An APB master's phase sequencer: IDLE, then on <code>start</code> one SETUP cycle (<code>psel</code> = 1, <code>penable</code> = 0), then ACCESS (<code>psel</code> = <code>penable</code> = 1) until <code>pready</code>, then one DONE cycle (<code>done</code> = 1), then IDLE. Outputs decode the state.</p>",
  "Four states; ACCESS waits for pready.", "vol6.html#buses", R, 14),

Q("uartrx", "UART receiver (8N1)", "Protocols", "Serial", 3, "uartrx",
  "  input  logic       clk, rst, rx,\n  output logic [7:0] data,\n  output logic       valid, ferr",
  "  logic [1:0] ph; logic [3:0] n; logic busy; logic [7:0] sh;\n  always_ff @(posedge clk)\n    if (rst) begin busy <= 0; ph <= 0; n <= 0; sh <= 0; data <= 0; valid <= 0; ferr <= 0; end\n    else begin\n      valid <= 0; ferr <= 0;\n      if (!busy) begin if (!rx) begin busy <= 1; ph <= 1; n <= 0; end end\n      else begin\n        ph <= ph + 1'b1;\n        if (ph == 3) begin\n          n <= n + 1'b1;\n          if (n < 8) sh <= {rx, sh[7:1]};\n          else begin busy <= 0; if (rx) begin data <= sh; valid <= 1; end else ferr <= 1; end\n        end\n      end\n    end",
  "<p>Receive 8N1 at 4 clocks per bit, LSB first.</p><ul><li>Idle: when <code>rx</code> is 0 (start bit), become busy with phase counter <code>ph</code> = 1 and bit counter 0.</li><li>While busy, ph counts 0..3 each cycle. When ph is 3 (the middle of the next bit period): if fewer than 8 bits are taken, shift rx in at the top of an 8-bit shift register (<code>{rx, sh[7:1]}</code>); the 9th sample is the stop bit: if 1, register the byte to <code>data</code> and pulse <code>valid</code>, else pulse <code>ferr</code>; become idle.</li><li><code>valid</code> and <code>ferr</code> are one-cycle registered pulses.</li></ul>",
  "Starting the phase counter at 1 on the falling edge places later samples near the middle of each bit.", "vol6.html#periph", R, 46),

Q("spis", "SPI slave receiver (mode 0)", "Protocols", "Serial", 2, "spis",
  "  input  logic       clk, rst, cs_n, sclk, mosi,\n  output logic [7:0] rx,\n  output logic       done",
  "  logic ps; logic [2:0] n; logic [7:0] sh;\n  always_ff @(posedge clk)\n    if (rst) begin ps <= 0; n <= 0; sh <= 0; rx <= 0; done <= 0; end\n    else begin\n      ps <= sclk; done <= 0;\n      if (cs_n) n <= 0;\n      else if (sclk && !ps) begin\n        sh <= {sh[6:0], mosi}; n <= n + 1'b1;\n        if (n == 7) begin rx <= {sh[6:0], mosi}; done <= 1; end\n      end\n    end",
  "<p>A SPI slave whose SCLK and MOSI are already synchronised to clk. While <code>cs_n</code> is low, sample <code>mosi</code> on each rising edge of sclk (sclk is 1 now and was 0 last cycle), MSB first. After 8 bits, register the byte to <code>rx</code> and pulse <code>done</code>. <code>cs_n</code> high resets the bit counter.</p>",
  "Oversampled SPI: detect sclk edges with a delayed copy.", "vol10.html#periphbus", R, 26),

Q("irqreg", "Interrupt pending register (W1C)", "SoC", "Interrupts", 2, "irqreg",
  "  input  logic       clk, rst,\n  input  logic [3:0] src,\n  input  logic       we,\n  input  logic [3:0] wdata,\n  input  logic [3:0] mask,\n  output logic [3:0] pend,\n  output logic       irq",
  "  always_ff @(posedge clk) if (rst) pend <= 0; else pend <= (pend & ~(we ? wdata : 4'd0)) | src;\n  assign irq = |(pend & mask);",
  "<p>Pending bits are set by source pulses <code>src</code> and cleared by writing 1s (write-1-to-clear: on <code>we</code>, bits set in wdata clear). If a source pulses in the same cycle as its clear, it stays pending. <code>irq</code> (combinational) = any pending bit that is enabled in <code>mask</code>.</p>",
  "Clear first, then set: a new event is never lost.", "vol6.html#regmap", R, 12),

Q("mtimer", "Machine timer interrupt", "Architecture", "Interrupts", 2, "mtimer",
  "  input  logic       clk, rst, tick, we,\n  input  logic [7:0] wcmp,\n  output logic [7:0] mtime, mtimecmp,\n  output logic       mtip",
  "  always_ff @(posedge clk)\n    if (rst) begin mtime <= 0; mtimecmp <= 8'hFF; end\n    else begin if (tick) mtime <= mtime + 1'b1; if (we) mtimecmp <= wcmp; end\n  assign mtip = mtime >= mtimecmp;",
  "<p>A scaled-down CLINT timer: <code>mtime</code> increments on <code>tick</code>; software writes <code>mtimecmp</code>; <code>mtip</code> (combinational) is pending while mtime &#8805; mtimecmp, so writing a later compare value clears it. Reset: mtime 0, mtimecmp FF.</p>",
  "A level interrupt from a comparison: software clears it by moving the compare value.", "vol3.html#interrupts", R, 16),

Q("bht4", "Branch history table", "Architecture", "Branch prediction", 2, "bht4",
  "  input  logic       clk, rst,\n  input  logic [1:0] ridx, widx,\n  input  logic       upd, taken,\n  output logic       pred",
  "  logic [1:0] c [4];\n  assign pred = c[ridx][1];\n  always_ff @(posedge clk)\n    if (rst) for (int i = 0; i < 4; i++) c[i] <= 2'b01;\n    else if (upd) begin\n      if (taken && c[widx] != 3) c[widx] <= c[widx] + 1'b1;\n      else if (!taken && c[widx] != 0) c[widx] <= c[widx] - 1'b1;\n    end",
  "<p>Four 2-bit saturating counters (reset 01). Predict with entry <code>ridx</code>: taken when its counter is 2 or 3. On <code>upd</code>, train entry <code>widx</code> with the outcome <code>taken</code> (increment or decrement, saturating).</p>",
  "Read and write use different indices: fetch predicts while execute trains.", "vol4.html#bpred", R, 14),

Q("ras4", "Return-address stack", "Architecture", "Branch prediction", 2, "ras4",
  "  input  logic       clk, rst, call, ret,\n  input  logic [7:0] pc4,\n  output logic [7:0] pred,\n  output logic       valid",
  "  logic [7:0] s [4]; logic [1:0] tp; logic [2:0] cnt;\n  assign valid = cnt != 0;\n  assign pred = s[tp - 2'd1];\n  always_ff @(posedge clk)\n    if (rst) begin tp <= 0; cnt <= 0; for (int i = 0; i < 4; i++) s[i] <= 0; end\n    else if (call) begin s[tp] <= pc4; tp <= tp + 1'b1; if (cnt != 4) cnt <= cnt + 1'b1; end\n    else if (ret && cnt != 0) begin tp <= tp - 1'b1; cnt <= cnt - 1'b1; end",
  "<p>A 4-entry circular return-address stack. On <code>call</code>, push the return address <code>pc4</code> (overwriting the oldest when full). On <code>ret</code> (and not call), pop if not empty. <code>pred</code> = the top entry (the one most recently pushed and not popped); <code>valid</code> = the stack is not empty. Storage resets to 0.</p>",
  "A wrapping top pointer plus a count: overflow loses the oldest return, which is the usual hardware behaviour.", "vol4.html#bpred", R, 12),

Q("stfwd", "Store-to-load forwarding check", "Architecture", "Memory", 2, "stfwd",
  "  input  logic [7:0] la,\n  input  logic       v0, v1,\n  input  logic [7:0] a0, a1, d0, d1,\n  output logic       hit,\n  output logic [7:0] fd",
  "  wire h0 = v0 && a0 == la, h1 = v1 && a1 == la;\n  assign hit = h0 | h1;\n  assign fd = h1 ? d1 : h0 ? d0 : 8'd0;",
  "<p>A store buffer holds two stores (entry 1 is the younger). A load to address <code>la</code> must take its data from the youngest matching valid store: <code>hit</code> if any entry matches, <code>fd</code> = the youngest match's data (0 on no hit).</p>",
  "The youngest match wins: program order of stores.", "vol6.html#storebuf"),

Q("rstseq", "Reset sequencer", "SoC", "Clocks and resets", 2, "rstseq",
  "  input  logic clk, rst,\n  output logic rst_a, rst_b",
  "  logic [2:0] c;\n  always_ff @(posedge clk) if (rst) c <= 0; else if (c != 4) c <= c + 1'b1;\n  assign rst_a = c < 2;\n  assign rst_b = c < 4;",
  "<p>After the external <code>rst</code> is released, keep block A in reset for 2 more cycles and block B for 4: a counter from 0 saturating at 4; <code>rst_a = c &lt; 2</code>, <code>rst_b = c &lt; 4</code>.</p>",
  "Ordered release: B depends on A being up first.", "vol6.html#clkrst", R, 10),

Q("edgeirq", "Edge-triggered interrupt capture", "SoC", "Interrupts", 2, "edgeirq",
  "  input  logic clk, rst, a, clr,\n  output logic pend",
  "  logic s1, s2, s3;\n  always_ff @(posedge clk)\n    if (rst) begin s1 <= 0; s2 <= 0; s3 <= 0; pend <= 0; end\n    else begin s1 <= a; s2 <= s1; s3 <= s2; pend <= (pend && !clr) || (s2 && !s3); end",
  "<p>An asynchronous interrupt line <code>a</code> passes through two synchroniser flops (s1, s2) and one more (s3). A rising edge of the synchronised signal (s2 &amp;&amp; !s3) sets the sticky <code>pend</code>; <code>clr</code> clears it, but a new edge in the same cycle wins. All flops reset to 0.</p>",
  "Synchronise, detect the edge, latch it.", "vol6.html#plic", R, 14),

Q("decay", "Activity monitor", "Low power and security", "Power", 2, "actmon",
  "  input  logic       clk, rst, busy,\n  output logic       idle",
  "  logic [2:0] c;\n  always_ff @(posedge clk) if (rst || busy) c <= 0; else if (c != 7) c <= c + 1'b1;\n  assign idle = c == 7;",
  "<p>A power controller's idle detector: a counter clears whenever <code>busy</code> is 1 (and at reset) and otherwise counts up to 7 and stays there. <code>idle</code> = 1 once 7 consecutive non-busy cycles have passed: the signal that could gate a clock.</p>",
  "Hysteresis: do not gate on the first idle cycle.", "vol11.html#lowpower", R, 16),

Q("parsr", "Parity-protected register", "Low power and security", "ECC", 2, "parreg",
  "  input  logic       clk, rst, we,\n  input  logic [7:0] d,\n  input  logic       flip,\n  output logic [7:0] q,\n  output logic       perr",
  "  logic p;\n  always_ff @(posedge clk)\n    if (rst) begin q <= 0; p <= 0; end\n    else if (we) begin q <= d; p <= ^d; end\n    else if (flip) q[0] <= ~q[0];\n  assign perr = (^q) != p;",
  "<p>A register with a parity bit. On <code>we</code>, store d and its even parity <code>^d</code>. <code>flip</code> models a soft error that inverts bit 0 of the stored data (not the parity). <code>perr</code> (combinational) = stored parity disagrees with the data.</p>",
  "Parity detects any odd number of flipped bits.", "vol11.html#safety", R, 12),

Q("lockstep", "Lock-step comparator", "Low power and security", "Safety", 2, "lockstep",
  "  input  logic       clk, rst,\n  input  logic [7:0] a, b,\n  output logic       fault",
  "  logic [7:0] ad;\n  always_ff @(posedge clk)\n    if (rst) begin ad <= 0; fault <= 0; end\n    else begin ad <= a; if (ad != b) fault <= 1; end",
  "<p>Two copies of a core run the same program, the checker copy one cycle late. Delay the main copy's output <code>a</code> by one cycle and compare with the checker's output <code>b</code>; any mismatch sets the sticky <code>fault</code> (reset clears it and the delay register).</p>",
  "The delay makes a common-cause glitch hit the two copies at different points of the computation.", "vol11.html#safety", R, 12),

Q("seqlock", "Unlock sequence", "Low power and security", "Security", 2, "seqlock",
  "  input  logic       clk, rst, we,\n  input  logic [7:0] wdata,\n  output logic       unlocked",
  "  logic st;\n  always_ff @(posedge clk)\n    if (rst) begin st <= 0; unlocked <= 0; end\n    else if (we) begin\n      if (!st) st <= wdata == 8'hA5;\n      else begin unlocked <= wdata == 8'h5A; st <= 0; end\n    end",
  "<p>A protected register unlocks only with the key sequence A5 then 5A on two consecutive writes. When no attempt is in progress, a write of A5 starts one (any other value is ignored). The next write completes it: <code>unlocked</code> (registered) becomes 1 if that write is 5A and 0 otherwise, and the attempt ends. Cycles without a write change nothing.</p>",
  "Watchdog and clock-control registers in real MCUs use exactly this to stop runaway code.", "vol11.html#hwsec", R, 14),

Q("bitstuff", "Bit stuffer", "Protocols", "Serial", 3, "bitstuff",
  "  input  logic clk, rst, din,\n  output logic dout, stuff",
  "  logic [2:0] ones;\n  assign stuff = ones == 5;\n  assign dout = stuff ? 1'b0 : din;\n  always_ff @(posedge clk)\n    if (rst) ones <= 0;\n    else if (stuff) ones <= 0;\n    else ones <= din ? ones + 1'b1 : 3'd0;",
  "<p>Insert a 0 after five consecutive 1s, as USB and HDLC do. A counter counts consecutive 1s sent. When it reaches 5, this cycle sends a stuffed 0 (<code>stuff</code> = 1, <code>dout</code> = 0; the input bit is not consumed and the counter clears). Otherwise <code>dout = din</code> and the counter counts 1s or clears on 0.</p>",
  "The upstream must hold its bit while stuff is high.", "vol10.html#periphbus", R, 16),

Q("nrzi", "NRZI encoder", "Protocols", "Serial", 1, "nrzi",
  "  input  logic clk, rst, din,\n  output logic line",
  "  always_ff @(posedge clk) if (rst) line <= 1; else if (!din) line <= ~line;",
  "<p>USB's NRZI: a 0 bit toggles the line level, a 1 keeps it. Reset the line to 1 (idle J state). The line is registered.</p>",
  "With bit stuffing, NRZI guarantees a transition at least every 7 bits.", "vol10.html#periphbus", R, 14),

Q("manch", "Manchester encoder", "Protocols", "Serial", 1, "manch",
  "  input  logic clk, rst, din,\n  output logic line, phase",
  "  always_ff @(posedge clk) if (rst) phase <= 0; else phase <= ~phase;\n  assign line = din ^ phase;",
  "<p>Each bit lasts two clocks: a phase flop toggles every cycle (reset 0). <code>line = din ^ phase</code>, so a 0 is sent as low-then-high and a 1 as high-then-low (IEEE 802.3 convention). The data source holds din for both phases.</p>",
  "XOR with the bit clock.", "vol10.html#pcs", R, 14),

Q("scrm", "Additive scrambler", "Protocols", "Serial", 2, "scrm",
  "  input  logic       clk, rst, din,\n  output logic       dout",
  "  logic [6:0] s;\n  wire k = s[6] ^ s[5];\n  assign dout = din ^ k;\n  always_ff @(posedge clk) if (rst) s <= 7'h7F; else s <= {s[5:0], k};",
  "<p>A free-running PRBS7 sequence (x<sup>7</sup>+x<sup>6</sup>+1): <code>k = s[6] ^ s[5]</code>, next <code>s &lt;= {s[5:0], k}</code>, seed 7F at reset. Output <code>dout = din ^ k</code>. The receiver XORs with the same sequence to descramble.</p>",
  "Scrambling spreads the spectrum and guarantees transitions without coding overhead.", "vol10.html#pcs", R, 16),
]
