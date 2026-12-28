"""Proving Ground problem set.

Every problem is graded in the reader's browser by Yosys (WebAssembly):
  implement / fix : the reader's module is proved equal to a hidden reference, cycle by cycle
                    from reset, for `cycles` cycles (combinational: for every input).
  optimize        : as implement, then the reader's design must synthesise to <= `target` gates.
  verify          : the reader writes a checker with assertions; it must hold on the good design
                    and fail on every mutant.
tools/lab/validate.mjs proves, for every problem, that the reference passes, the starter fails,
every mutant is caught by the model checker and that the optimize target is reachable.

Conventions: active-high synchronous `rst` unless the problem says otherwise; one clock `clk`.
"""

def P(**k): return k

R = ("rst", 1)

PROBLEMS = [

# ---------------------------------------------------------------- RTL: combinational
P(id="mux4", title="4-to-1 multiplexer", track="RTL design", area="Combinational", kind="implement", level=1, top="mux4", rst=None,
  ch="vol0.html#combo",
  spec="""<p>Select one of four 8-bit inputs with a 2-bit select.</p>
<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>
<tr><td>d0..d3</td><td>in</td><td>8</td><td>data inputs</td></tr><tr><td>sel</td><td>in</td><td>2</td><td>which input</td></tr>
<tr><td>y</td><td>out</td><td>8</td><td><code>y = d[sel]</code></td></tr></table>""",
  starter="""module mux4 (
  input  logic [7:0] d0, d1, d2, d3,
  input  logic [1:0] sel,
  output logic [7:0] y
);
  // your design here
  assign y = '0;
endmodule
""",
  ref="""module mux4(input [7:0] d0, d1, d2, d3, input [1:0] sel, output reg [7:0] y);
  always @* case (sel) 2'd0: y = d0; 2'd1: y = d1; 2'd2: y = d2; default: y = d3; endcase
endmodule
""",
  hint="An <code>always_comb</code> with a <code>case</code> on <code>sel</code>, or a nested <code>?:</code>."),

P(id="prienc8", title="8-input priority encoder", track="RTL design", area="Combinational", kind="implement", level=1, top="prienc8", rst=None,
  ch="vol0.html#combo",
  spec="""<p>Report the index of the <b>highest</b> set bit of <code>req</code>.</p>
<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>
<tr><td>req</td><td>in</td><td>8</td><td>request vector</td></tr>
<tr><td>idx</td><td>out</td><td>3</td><td>index of the highest set bit; 0 when none</td></tr>
<tr><td>valid</td><td>out</td><td>1</td><td>1 when any bit of req is set</td></tr></table>
<p>Example: <code>req = 8'b0010_0110</code> gives <code>idx = 5</code>, <code>valid = 1</code>.</p>""",
  starter="""module prienc8 (
  input  logic [7:0] req,
  output logic [2:0] idx,
  output logic       valid
);
  assign idx = '0;
  assign valid = 1'b0;
endmodule
""",
  ref="""module prienc8(input [7:0] req, output reg [2:0] idx, output valid);
  integer i;
  assign valid = |req;
  always @* begin idx = 0; for (i = 0; i < 8; i = i + 1) if (req[i]) idx = i; end
endmodule
""",
  hint="A <code>for</code> loop from bit 0 upwards that overwrites <code>idx</code> leaves the highest index: the last assignment wins."),

P(id="dec3to8", title="3-to-8 decoder with enable", track="RTL design", area="Combinational", kind="implement", level=1, top="dec3to8", rst=None,
  ch="vol0.html#combo",
  spec="""<p>One-hot decode of a 3-bit address, gated by an enable.</p>
<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>
<tr><td>a</td><td>in</td><td>3</td><td>address</td></tr><tr><td>en</td><td>in</td><td>1</td><td>enable</td></tr>
<tr><td>y</td><td>out</td><td>8</td><td><code>y[a] = 1</code> when <code>en</code>; all zero otherwise</td></tr></table>""",
  starter="""module dec3to8 (
  input  logic [2:0] a,
  input  logic       en,
  output logic [7:0] y
);
  assign y = '0;
endmodule
""",
  ref="""module dec3to8(input [2:0] a, input en, output [7:0] y);
  assign y = en ? (8'd1 << a) : 8'd0;
endmodule
""",
  hint="Shift a single 1 left by <code>a</code>."),

P(id="popcount8", title="Population count", track="RTL design", area="Combinational", kind="implement", level=1, top="popcount8", rst=None,
  ch="vol0.html#arith",
  spec="""<p>Count the ones in an 8-bit word.</p>
<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>
<tr><td>x</td><td>in</td><td>8</td><td>input word</td></tr>
<tr><td>n</td><td>out</td><td>4</td><td>number of 1 bits in x (0..8)</td></tr></table>""",
  starter="""module popcount8 (
  input  logic [7:0] x,
  output logic [3:0] n
);
  assign n = '0;
endmodule
""",
  ref="""module popcount8(input [7:0] x, output [3:0] n);
  assign n = x[0]+x[1]+x[2]+x[3]+x[4]+x[5]+x[6]+x[7];
endmodule
""",
  hint="Watch the width: adding 1-bit values in a 1-bit context loses the carries. Make the result 4 bits wide."),

P(id="lzc16", title="Leading-zero count", track="RTL design", area="Combinational", kind="implement", level=2, top="lzc16", rst=None,
  ch="vol0.html#arith",
  spec="""<p>Count the zeros above the highest set bit of a 16-bit word, as a normaliser in a floating-point unit does.</p>
<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>
<tr><td>x</td><td>in</td><td>16</td><td>input word</td></tr>
<tr><td>n</td><td>out</td><td>5</td><td>leading zeros, 0..16 (16 when <code>x == 0</code>)</td></tr></table>
<p>Examples: <code>16'h8000 &#8594; 0</code>, <code>16'h0001 &#8594; 15</code>, <code>16'h0000 &#8594; 16</code>.</p>""",
  starter="""module lzc16 (
  input  logic [15:0] x,
  output logic [4:0]  n
);
  assign n = '0;
endmodule
""",
  ref="""module lzc16(input [15:0] x, output reg [4:0] n);
  integer i; reg found;
  always @* begin n = 16; found = 0;
    for (i = 15; i >= 0; i = i - 1) if (!found && x[i]) begin n = 15 - i; found = 1; end end
endmodule
""",
  hint="Scan from bit 15 down and stop at the first 1; or build it as a tree of 2-bit counts (the way a fast normaliser does)."),

P(id="gray4", title="Binary and Gray code", track="RTL design", area="Combinational", kind="implement", level=1, top="gray4", rst=None,
  ch="vol0.html#fifocdc",
  spec="""<p>Convert both ways between 4-bit binary and reflected Gray code (the code an asynchronous FIFO pointer uses).</p>
<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>
<tr><td>b</td><td>in</td><td>4</td><td>binary in</td></tr><tr><td>g</td><td>in</td><td>4</td><td>Gray in</td></tr>
<tr><td>b2g</td><td>out</td><td>4</td><td>Gray code of b</td></tr><tr><td>g2b</td><td>out</td><td>4</td><td>binary value of g</td></tr></table>""",
  starter="""module gray4 (
  input  logic [3:0] b, g,
  output logic [3:0] b2g, g2b
);
  assign b2g = '0;
  assign g2b = '0;
endmodule
""",
  ref="""module gray4(input [3:0] b, g, output [3:0] b2g, g2b);
  assign b2g = b ^ (b >> 1);
  assign g2b[3] = g[3]; assign g2b[2] = g[3]^g[2]; assign g2b[1] = g[3]^g[2]^g[1]; assign g2b[0] = ^g;
endmodule
""",
  hint="Binary to Gray is one XOR with a shifted copy. Gray to binary is a running XOR from the top bit down."),

P(id="rotl8", title="Barrel rotator", track="RTL design", area="Combinational", kind="implement", level=1, top="rotl8", rst=None,
  ch="vol0.html#combo",
  spec="""<p>Rotate an 8-bit word left by 0..7 places in one cycle.</p>
<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>
<tr><td>x</td><td>in</td><td>8</td><td>input</td></tr><tr><td>s</td><td>in</td><td>3</td><td>rotate amount</td></tr>
<tr><td>y</td><td>out</td><td>8</td><td><code>x</code> rotated left by <code>s</code></td></tr></table>""",
  starter="""module rotl8 (
  input  logic [7:0] x,
  input  logic [2:0] s,
  output logic [7:0] y
);
  assign y = '0;
endmodule
""",
  ref="""module rotl8(input [7:0] x, input [2:0] s, output [7:0] y);
  wire [15:0] d = {x, x} << s;
  assign y = d[15:8];
endmodule
""",
  hint="Three mux stages (rotate by 4, by 2, by 1), or concatenate the word with itself and shift."),

P(id="satadd8", title="Saturating signed adder", track="RTL design", area="Datapath", kind="implement", level=2, top="satadd8", rst=None,
  ch="vol0.html#arith",
  spec="""<p>Add two 8-bit two's-complement numbers and clamp to the range instead of wrapping, as a DSP or NPU accumulator does.</p>
<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>
<tr><td>a, b</td><td>in</td><td>8 (signed)</td><td>operands</td></tr>
<tr><td>y</td><td>out</td><td>8 (signed)</td><td><code>a+b</code>, clamped to -128..127</td></tr>
<tr><td>sat</td><td>out</td><td>1</td><td>1 when the result was clamped</td></tr></table>""",
  starter="""module satadd8 (
  input  logic signed [7:0] a, b,
  output logic signed [7:0] y,
  output logic              sat
);
  assign y = a + b;   // wraps: fix it
  assign sat = 1'b0;
endmodule
""",
  ref="""module satadd8(input signed [7:0] a, b, output reg signed [7:0] y, output reg sat);
  wire signed [8:0] s = a + b;
  always @* begin sat = 0; y = s[7:0];
    if (s > 127) begin y = 127; sat = 1; end else if (s < -128) begin y = -128; sat = 1; end end
endmodule
""",
  hint="Overflow happens only when both operands have the same sign and the sum's sign differs. Or add in 9 bits and compare."),

P(id="onehot", title="One-hot checker", track="RTL design", area="Combinational", kind="implement", level=1, top="onehot", rst=None,
  ch="vol0.html#fsm",
  spec="""<p>Flag whether a 16-bit vector is a legal one-hot code, the check an FSM or a grant bus wants.</p>
<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>
<tr><td>v</td><td>in</td><td>16</td><td>vector</td></tr>
<tr><td>one</td><td>out</td><td>1</td><td>exactly one bit set</td></tr>
<tr><td>zero</td><td>out</td><td>1</td><td>no bit set</td></tr></table>""",
  starter="""module onehot (
  input  logic [15:0] v,
  output logic        one, zero
);
  assign one = 1'b0;
  assign zero = 1'b0;
endmodule
""",
  ref="""module onehot(input [15:0] v, output one, zero);
  assign zero = (v == 0);
  assign one = !zero && ((v & (v - 1'b1)) == 0);
endmodule
""",
  hint="<code>v &amp; (v-1)</code> clears the lowest set bit."),

P(id="cmpfix", title="The comparator that lies", track="RTL design", area="Combinational", kind="fix", level=1, top="cmp8", rst=None,
  ch="vol1.html#numbers",
  spec="""<p>This comparator should implement both RISC-V comparisons: <code>lt</code> is <b>signed</b> less-than (as <code>slt</code>), <code>ltu</code> is <b>unsigned</b> (as <code>sltu</code>). Testing shows <code>lt</code> is wrong for negative numbers. Find and fix the bug.</p>""",
  starter="""module cmp8 (
  input  logic [7:0] a, b,
  output logic       lt, ltu, eq
);
  assign eq  = (a == b);
  assign ltu = (a < b);
  assign lt  = (a < b);
endmodule
""",
  ref="""module cmp8(input [7:0] a, b, output lt, ltu, eq);
  assign eq = a == b; assign ltu = a < b; assign lt = $signed(a) < $signed(b);
endmodule
""",
  hint="Ports declared <code>logic [7:0]</code> are unsigned. <code>$signed()</code>, or compare after flipping the sign bits."),

# ---------------------------------------------------------------- RTL: sequential
P(id="dffen", title="Register with enable and reset", track="RTL design", area="Sequential", kind="implement", level=1, top="dffen", rst=R, cycles=12,
  ch="vol0.html#seq",
  spec="""<p>An 8-bit register: synchronous active-high reset to <code>8'hA5</code>, loads <code>d</code> when <code>en</code> is 1, holds otherwise.</p>""",
  starter="""module dffen (
  input  logic       clk, rst, en,
  input  logic [7:0] d,
  output logic [7:0] q
);
endmodule
""",
  ref="""module dffen(input clk, rst, en, input [7:0] d, output reg [7:0] q);
  always @(posedge clk) if (rst) q <= 8'hA5; else if (en) q <= d;
endmodule
""",
  hint="<code>always_ff @(posedge clk) if (rst) ... else if (en) ...</code>"),

P(id="bcdcnt", title="Decade counter with carry", track="RTL design", area="Sequential", kind="implement", level=1, top="bcdcnt", rst=R, cycles=30,
  ch="vol0.html#seq",
  spec="""<p>Count 0..9 when <code>en</code> is 1, wrapping to 0. <code>co</code> is a <b>combinational</b> carry-out: 1 when <code>q == 9</code> and <code>en == 1</code> (so counters chain). Reset clears <code>q</code>.</p>""",
  starter="""module bcdcnt (
  input  logic       clk, rst, en,
  output logic [3:0] q,
  output logic       co
);
endmodule
""",
  ref="""module bcdcnt(input clk, rst, en, output reg [3:0] q, output co);
  assign co = en && q == 9;
  always @(posedge clk) if (rst) q <= 0; else if (en) q <= (q == 9) ? 4'd0 : q + 1'b1;
endmodule
""",
  hint="Two things decide the next value: is it enabled, and is it at the terminal count."),

P(id="updown", title="Saturating up/down counter", track="RTL design", area="Sequential", kind="implement", level=2, top="updown", rst=R, cycles=40,
  ch="vol4.html#bpred",
  spec="""<p>A 2-bit saturating counter, the cell of a branch predictor. Reset to 2'b01 (weakly not-taken).</p>
<table><tr><th>inc</th><th>dec</th><th>Next q</th></tr>
<tr><td>1</td><td>0</td><td>q+1, but stays at 3</td></tr><tr><td>0</td><td>1</td><td>q-1, but stays at 0</td></tr>
<tr><td>0</td><td>0</td><td>q</td></tr><tr><td>1</td><td>1</td><td>q</td></tr></table>
<p><code>taken = q[1]</code>.</p>""",
  starter="""module updown (
  input  logic       clk, rst, inc, dec,
  output logic [1:0] q,
  output logic       taken
);
endmodule
""",
  ref="""module updown(input clk, rst, inc, dec, output reg [1:0] q, output taken);
  assign taken = q[1];
  always @(posedge clk)
    if (rst) q <= 2'b01;
    else if (inc && !dec && q != 3) q <= q + 1'b1;
    else if (dec && !inc && q != 0) q <= q - 1'b1;
endmodule
""",
  hint="Saturation means: do not move when already at the end you are moving towards."),

P(id="edge", title="Edge detector", track="RTL design", area="Sequential", kind="implement", level=1, top="edgedet", rst=R, cycles=20,
  ch="vol0.html#seq",
  spec="""<p>Detect edges of a synchronous input <code>a</code>. <code>rise</code> is 1 for the cycle in which <code>a</code> is 1 and was 0 on the previous cycle; <code>fall</code> the opposite. Both outputs are combinational from <code>a</code> and one register; the register resets to 0.</p>""",
  starter="""module edgedet (
  input  logic clk, rst, a,
  output logic rise, fall
);
endmodule
""",
  ref="""module edgedet(input clk, rst, a, output rise, fall);
  reg p; always @(posedge clk) if (rst) p <= 0; else p <= a;
  assign rise = a & ~p; assign fall = ~a & p;
endmodule
""",
  hint="Keep last cycle's value of <code>a</code>."),

P(id="sipo8", title="Serial-in, parallel-out shift register", track="RTL design", area="Sequential", kind="implement", level=1, top="sipo8", rst=R, cycles=24,
  ch="vol10.html#periphbus",
  spec="""<p>The receive half of an SPI shifter. When <code>sh</code> is 1, shift <code>sin</code> in at bit 0 (MSB-first link: older bits move up). <code>q</code> is the register. Reset clears it.</p>""",
  starter="""module sipo8 (
  input  logic       clk, rst, sh, sin,
  output logic [7:0] q
);
endmodule
""",
  ref="""module sipo8(input clk, rst, sh, sin, output reg [7:0] q);
  always @(posedge clk) if (rst) q <= 0; else if (sh) q <= {q[6:0], sin};
endmodule
""",
  hint="Concatenate the old bits with the new one."),

P(id="lfsr8", title="Maximal-length LFSR", track="RTL design", area="Sequential", kind="implement", level=2, top="lfsr8", rst=R, cycles=40,
  ch="vol10.html#pcs",
  spec="""<p>An 8-bit Fibonacci LFSR for the polynomial x<sup>8</sup>+x<sup>6</sup>+x<sup>5</sup>+x<sup>4</sup>+1 (period 255), as used for link BIST patterns.</p>
<ul><li>Reset loads <code>8'h01</code>.</li><li>Each enabled cycle: <code>q &lt;= {q[6:0], fb}</code> with <code>fb = q[7] ^ q[5] ^ q[4] ^ q[3]</code>.</li></ul>""",
  starter="""module lfsr8 (
  input  logic       clk, rst, en,
  output logic [7:0] q
);
endmodule
""",
  ref="""module lfsr8(input clk, rst, en, output reg [7:0] q);
  wire fb = q[7] ^ q[5] ^ q[4] ^ q[3];
  always @(posedge clk) if (rst) q <= 8'h01; else if (en) q <= {q[6:0], fb};
endmodule
""",
  hint="Bit numbers of the taps are exponent minus one: x<sup>8</sup> &#8594; q[7], x<sup>6</sup> &#8594; q[5]."),

P(id="seq1011", title="Sequence detector: 1011", track="RTL design", area="FSM", kind="implement", level=2, top="seq1011", rst=R, cycles=30,
  ch="vol0.html#fsm",
  spec="""<p>Assert <code>hit</code> (Mealy: combinational, in the same cycle as the last bit) whenever the last four bits of <code>x</code>, oldest first, were <code>1,0,1,1</code>. Overlaps count: <code>1011011</code> gives two hits.</p>""",
  starter="""module seq1011 (
  input  logic clk, rst, x,
  output logic hit
);
endmodule
""",
  ref="""module seq1011(input clk, rst, x, output hit);
  reg [2:0] h;   // last three bits, newest in h[0]
  always @(posedge clk) if (rst) h <= 0; else h <= {h[1:0], x};
  assign hit = (h == 3'b101) && x;
endmodule
""",
  hint="A state machine with states for 'seen 1', 'seen 10', 'seen 101'; or simply remember the last three bits. Careful: after reset the history is empty, not zeros that could match."),

P(id="pulse3", title="Pulse stretcher", track="RTL design", area="Sequential", kind="implement", level=1, top="pulse3", rst=R, cycles=30,
  ch="vol0.html#seq",
  spec="""<p>Stretch any 1-cycle pulse on <code>p</code> to 3 cycles on <code>y</code>. <code>y</code> is registered: it goes high the cycle after <code>p</code> and stays high for 3 cycles. A new pulse restarts the 3-cycle window.</p>""",
  starter="""module pulse3 (
  input  logic clk, rst, p,
  output logic y
);
endmodule
""",
  ref="""module pulse3(input clk, rst, p, output y);
  reg [1:0] c;
  always @(posedge clk) if (rst) c <= 0; else if (p) c <= 3; else if (c != 0) c <= c - 1'b1;
  assign y = c != 0;
endmodule
""",
  hint="A down-counter loaded with 3; output is 'counter not zero'."),

P(id="cntfix", title="The counter that is one short", track="RTL design", area="Sequential", kind="fix", level=1, top="tick", rst=R, cycles=30,
  ch="vol0.html#seq",
  spec="""<p>This divider should pulse <code>tick</code> for one cycle every <b>5</b> clocks (cycle 5, 10, 15, ... after reset). It pulses every 4. Fix it without changing the ports.</p>""",
  starter="""module tick (
  input  logic clk, rst,
  output logic tick
);
  logic [2:0] c;
  always_ff @(posedge clk)
    if (rst)         c <= 0;
    else if (c == 3) c <= 0;
    else             c <= c + 1;
  assign tick = (c == 3);
endmodule
""",
  ref="""module tick(input clk, rst, output tick);
  reg [2:0] c;
  always @(posedge clk) if (rst) c <= 0; else if (c == 4) c <= 0; else c <= c + 1'b1;
  assign tick = (c == 4);
endmodule
""",
  hint="A counter from 0 to N-1 has N states."),

P(id="blockfix", title="Blocking assignment in a pipeline", track="RTL design", area="Sequential", kind="fix", level=2, top="delay3", rst=R, cycles=20,
  ch="vol0.html#hdl",
  spec="""<p>This should delay <code>d</code> by exactly three clocks: <code>q</code> at cycle n equals <code>d</code> at cycle n-3. It delays by one. Find out why and fix it.</p>""",
  starter="""module delay3 (
  input  logic       clk, rst,
  input  logic [3:0] d,
  output logic [3:0] q
);
  logic [3:0] s1, s2;
  always @(posedge clk) begin
    if (rst) begin s1 = 0; s2 = 0; q = 0; end
    else begin
      s1 = d;
      s2 = s1;
      q  = s2;
    end
  end
endmodule
""",
  ref="""module delay3(input clk, rst, input [3:0] d, output reg [3:0] q);
  reg [3:0] s1, s2;
  always @(posedge clk) if (rst) begin s1 <= 0; s2 <= 0; q <= 0; end else begin s1 <= d; s2 <= s1; q <= s2; end
endmodule
""",
  hint="With <code>=</code>, each line sees the value the line above just wrote."),

P(id="fsmfix", title="Traffic light that skips amber", track="RTL design", area="FSM", kind="fix", level=2, top="light", rst=R, cycles=30,
  ch="vol0.html#fsm",
  spec="""<p>The light should cycle GREEN &#8594; AMBER &#8594; RED &#8594; GREEN, one step each cycle that <code>go</code> is 1, and hold otherwise. Reset goes to RED. Output encoding: GREEN=0, AMBER=1, RED=2. Testing shows it goes GREEN &#8594; RED. Fix it.</p>""",
  starter="""module light (
  input  logic       clk, rst, go,
  output logic [1:0] s
);
  localparam GREEN = 2'd0, AMBER = 2'd1, RED = 2'd2;
  logic [1:0] nxt;
  always_comb begin
    nxt = s;
    if (go)
      case (s)
        GREEN: nxt = RED;
        AMBER: nxt = RED;
        RED:   nxt = GREEN;
        default: nxt = RED;
      endcase
  end
  always_ff @(posedge clk) if (rst) s <= RED; else s <= nxt;
endmodule
""",
  ref="""module light(input clk, rst, go, output reg [1:0] s);
  always @(posedge clk) if (rst) s <= 2; else if (go) case (s) 0: s <= 1; 1: s <= 2; 2: s <= 0; default: s <= 2; endcase
endmodule
""",
  hint="Read each arm of the case as a sentence."),

P(id="rstfix", title="Reset with the wrong polarity", track="RTL design", area="Sequential", kind="fix", level=1, top="acc", rst=("rst_n", 0), cycles=16,
  ch="vol6.html#clkrst",
  spec="""<p>An 8-bit accumulator with an <b>active-low</b> synchronous reset <code>rst_n</code>: while <code>rst_n</code> is 0, <code>sum</code> is cleared; otherwise <code>sum &lt;= sum + x</code>. It never accumulates. Fix it.</p>""",
  starter="""module acc (
  input  logic       clk, rst_n,
  input  logic [7:0] x,
  output logic [7:0] sum
);
  always_ff @(posedge clk)
    if (rst_n) sum <= 0;
    else       sum <= sum + x;
endmodule
""",
  ref="""module acc(input clk, rst_n, input [7:0] x, output reg [7:0] sum);
  always @(posedge clk) if (!rst_n) sum <= 0; else sum <= sum + x;
endmodule
""",
  hint="<code>_n</code> means the signal is asserted when it is 0."),

# ---------------------------------------------------------------- memories, FIFOs, arbiters
P(id="fifo4", title="Synchronous FIFO", track="RTL design", area="FIFOs and arbiters", kind="implement", level=2, top="fifo4", rst=R, cycles=12,
  ch="vol0.html#fifocdc",
  spec="""<p>A 4-entry, 8-bit first-word-fall-through FIFO.</p>
<table><tr><th>Port</th><th>Dir</th><th>Meaning</th></tr>
<tr><td>wr, wdata</td><td>in</td><td>push when <code>wr</code> and not <code>full</code> (a push into a full FIFO is ignored)</td></tr>
<tr><td>rd</td><td>in</td><td>pop when <code>rd</code> and not <code>empty</code> (a pop from an empty FIFO is ignored)</td></tr>
<tr><td>rdata</td><td>out</td><td>the oldest entry, combinational; <code>0</code> when empty</td></tr>
<tr><td>full, empty</td><td>out</td><td>combinational from the count</td></tr>
<tr><td>count</td><td>out</td><td>3-bit occupancy, 0..4</td></tr></table>
<p>Push and pop in the same cycle (when neither is blocked) both happen. Reset empties it. Storage need not be reset.</p>""",
  starter="""module fifo4 (
  input  logic       clk, rst,
  input  logic       wr, rd,
  input  logic [7:0] wdata,
  output logic [7:0] rdata,
  output logic       full, empty,
  output logic [2:0] count
);
endmodule
""",
  ref="""module fifo4(input clk, rst, wr, rd, input [7:0] wdata, output [7:0] rdata, output full, empty, output reg [2:0] count);
  reg [7:0] m0, m1, m2, m3; reg [1:0] wp, rp;
  wire push = wr && !full, pop = rd && !empty;
  assign full = count == 4; assign empty = count == 0;
  assign rdata = empty ? 8'd0 : rp == 0 ? m0 : rp == 1 ? m1 : rp == 2 ? m2 : m3;
  always @(posedge clk) begin
    if (push) case (wp) 0: m0 <= wdata; 1: m1 <= wdata; 2: m2 <= wdata; 3: m3 <= wdata; endcase
    if (rst) begin wp <= 0; rp <= 0; count <= 0; end
    else begin if (push) wp <= wp + 1'b1; if (pop) rp <= rp + 1'b1; count <= count + push - pop; end
  end
endmodule
""",
  hint="Two 2-bit pointers that wrap naturally, plus a count. Compute <code>push</code> and <code>pop</code> once, after the full/empty gating.",
  ),

P(id="rrarb4", title="Round-robin arbiter", track="RTL design", area="FIFOs and arbiters", kind="implement", level=3, top="rrarb4", rst=R, cycles=12,
  ch="vol0.html#fifocdc",
  spec="""<p>Grant one of four requesters fairly.</p>
<ul><li><code>gnt</code> (4-bit one-hot, combinational) grants the first requester at or after the priority pointer <code>ptr</code>, searching ptr, ptr+1, ... wrapping. No request: <code>gnt = 0</code>.</li>
<li>Every cycle with a grant to requester k, <code>ptr &lt;= k+1</code> (mod 4), so k becomes lowest priority.</li>
<li>Reset: <code>ptr = 0</code>. The pointer is internal; only <code>gnt</code> is checked.</li></ul>""",
  starter="""module rrarb4 (
  input  logic       clk, rst,
  input  logic [3:0] req,
  output logic [3:0] gnt
);
endmodule
""",
  ref="""module rrarb4(input clk, rst, input [3:0] req, output reg [3:0] gnt);
  reg [1:0] ptr; reg [1:0] k; integer i; reg found;
  always @* begin gnt = 0; found = 0; k = 0;
    for (i = 0; i < 4; i = i + 1) if (!found && req[(ptr + i) % 4]) begin found = 1; k = (ptr + i) % 4; end
    if (found) gnt = 4'd1 << k; end
  always @(posedge clk) if (rst) ptr <= 0; else if (found) ptr <= k + 1'b1;
endmodule
""",
  hint="Rotate <code>req</code> right by <code>ptr</code>, run a fixed-priority pick, rotate the result back. Or loop over the four offsets."),

P(id="slice", title="Valid/ready register slice", track="Protocols", area="Handshakes", kind="implement", level=2, top="slice", rst=R, cycles=24,
  ch="vol6.html#buses",
  spec="""<p>A one-entry pipeline register on a valid/ready (AXI-stream style) channel.</p>
<ul><li><code>s_ready = !m_valid || m_ready</code> (accept when empty, or when the held item leaves this cycle).</li>
<li>When <code>s_valid &amp;&amp; s_ready</code>: <code>m_valid &lt;= 1</code>, <code>m_data &lt;= s_data</code>.</li>
<li>Else when <code>m_ready</code>: <code>m_valid &lt;= 0</code> (data may keep its value).</li>
<li>Reset: <code>m_valid = 0</code>, <code>m_data = 0</code>.</li></ul>""",
  starter="""module slice (
  input  logic       clk, rst,
  input  logic       s_valid,
  output logic       s_ready,
  input  logic [7:0] s_data,
  output logic       m_valid,
  input  logic       m_ready,
  output logic [7:0] m_data
);
endmodule
""",
  ref="""module slice(input clk, rst, s_valid, output s_ready, input [7:0] s_data, output reg m_valid, input m_ready, output reg [7:0] m_data);
  assign s_ready = !m_valid || m_ready;
  always @(posedge clk) if (rst) begin m_valid <= 0; m_data <= 0; end
    else if (s_valid && s_ready) begin m_valid <= 1; m_data <= s_data; end
    else if (m_ready) m_valid <= 0;
endmodule
""",
  hint="This is the 'pipeline' half of a skid buffer. Its <code>s_ready</code> is combinational through <code>m_ready</code>; a full skid buffer breaks that path with a second register."),

P(id="apbregs", title="APB register block", track="Protocols", area="AMBA", kind="implement", level=2, top="apbregs", rst=R, cycles=8,
  ch="vol6.html#buses",
  spec="""<p>Four 16-bit read/write registers on APB (no wait states, no errors; a real block is 32 bits wide, which only makes the proof slower).</p>
<ul><li><code>pready = 1</code>, <code>pslverr = 0</code> always.</li>
<li>Write: in the access phase (<code>psel &amp;&amp; penable &amp;&amp; pwrite</code>) register <code>paddr[3:2]</code> takes <code>pwdata</code>.</li>
<li>Read: <code>prdata</code> = register <code>paddr[3:2]</code> when <code>psel &amp;&amp; !pwrite</code>, otherwise 0 (combinational).</li>
<li>Reset clears all four registers.</li></ul>""",
  starter="""module apbregs (
  input  logic        clk, rst,
  input  logic        psel, penable, pwrite,
  input  logic [3:0]  paddr,
  input  logic [15:0] pwdata,
  output logic [15:0] prdata,
  output logic        pready, pslverr
);
endmodule
""",
  ref="""module apbregs(input clk, rst, psel, penable, pwrite, input [3:0] paddr, input [15:0] pwdata,
               output [15:0] prdata, output pready, pslverr);
  reg [15:0] r0, r1, r2, r3;
  assign pready = 1; assign pslverr = 0;
  wire [15:0] rv = paddr[3:2] == 0 ? r0 : paddr[3:2] == 1 ? r1 : paddr[3:2] == 2 ? r2 : r3;
  assign prdata = (psel && !pwrite) ? rv : 16'd0;
  always @(posedge clk) if (rst) begin r0 <= 0; r1 <= 0; r2 <= 0; r3 <= 0; end
    else if (psel && penable && pwrite) case (paddr[3:2]) 0: r0 <= pwdata; 1: r1 <= pwdata; 2: r2 <= pwdata; 3: r3 <= pwdata; endcase
endmodule
""",
  hint="Write in the access phase only: the setup phase (<code>penable = 0</code>) must not change anything."),

P(id="uarttx", title="UART transmitter (8N1)", track="Protocols", area="Serial", kind="implement", level=3, top="uarttx", rst=R, cycles=26,
  ch="vol6.html#periph",
  spec="""<p>Send one byte as start bit (0), 8 data bits LSB first, stop bit (1); <b>2 clocks per bit</b> (a real UART divides by hundreds; the protocol is the same).</p>
<ul><li>Idle: <code>tx = 1</code>, <code>busy = 0</code>.</li>
<li>When idle and <code>start</code> is 1: capture <code>data</code>; from the <b>next</b> cycle <code>tx</code> shows the start bit for 2 cycles, then d0 for 2, ..., d7, then the stop bit for 2 cycles. <code>busy</code> is 1 from that next cycle until the end of the stop bit (20 cycles).</li>
<li><code>start</code> while busy is ignored. <code>tx</code> and <code>busy</code> are registered. Reset: idle.</li></ul>""",
  starter="""module uarttx (
  input  logic       clk, rst, start,
  input  logic [7:0] data,
  output logic       tx, busy
);
endmodule
""",
  ref="""module uarttx(input clk, rst, start, input [7:0] data, output reg tx, output reg busy);
  reg [9:0] sh; reg ph; reg [3:0] n;
  always @(posedge clk)
    if (rst) begin tx <= 1; busy <= 0; ph <= 0; n <= 0; sh <= 10'h3ff; end
    else if (!busy) begin
      if (start) begin sh <= {1'b1, data, 1'b0}; busy <= 1; tx <= 0; ph <= 0; n <= 0; end
    end else begin
      ph <= ~ph;
      if (ph) begin
        if (n == 9) begin busy <= 0; tx <= 1; end
        else begin n <= n + 1'b1; sh <= {1'b1, sh[9:1]}; tx <= sh[1]; end
      end
    end
endmodule
""",
  hint="A 10-bit shift register holding {stop, data, start}, a phase bit for the 2 clocks of each bit, and a bit counter."),

# ---------------------------------------------------------------- RISC-V datapath
P(id="rvalu", title="RV32I ALU", track="Architecture", area="RISC-V datapath", kind="implement", level=2, top="rvalu", rst=None,
  ch="vol1.html#single-cycle",
  spec="""<p>The ALU of a single-cycle RV32I core, selected by <code>funct3</code> and the alternate bit (<code>instr[30]</code>).</p>
<table><tr><th>funct3</th><th>alt=0</th><th>alt=1</th></tr>
<tr><td>000</td><td>add</td><td>sub</td></tr><tr><td>001</td><td>sll</td><td>sll</td></tr>
<tr><td>010</td><td>slt</td><td>slt</td></tr><tr><td>011</td><td>sltu</td><td>sltu</td></tr>
<tr><td>100</td><td>xor</td><td>xor</td></tr><tr><td>101</td><td>srl</td><td>sra</td></tr>
<tr><td>110</td><td>or</td><td>or</td></tr><tr><td>111</td><td>and</td><td>and</td></tr></table>
<p>Shifts use <code>b[4:0]</code>. <code>slt</code>/<code>sltu</code> return 0 or 1.</p>""",
  starter="""module rvalu (
  input  logic [31:0] a, b,
  input  logic [2:0]  funct3,
  input  logic        alt,
  output logic [31:0] y
);
  assign y = '0;
endmodule
""",
  ref="""module rvalu(input [31:0] a, b, input [2:0] funct3, input alt, output reg [31:0] y);
  always @* case (funct3)
    0: y = alt ? a - b : a + b;   1: y = a << b[4:0];
    2: y = {31'd0, $signed(a) < $signed(b)};   3: y = {31'd0, a < b};
    4: y = a ^ b;   5: y = alt ? $unsigned($signed(a) >>> b[4:0]) : a >> b[4:0];
    6: y = a | b;   default: y = a & b; endcase
endmodule
""",
  hint="<code>&gt;&gt;&gt;</code> is arithmetic only when its left operand is signed."),

P(id="rvimm", title="RV32I immediate generator", track="Architecture", area="RISC-V datapath", kind="implement", level=2, top="rvimm", rst=None,
  ch="vol1.html#formats",
  spec="""<p>Extract the sign-extended immediate of a 32-bit instruction for each format.</p>
<table><tr><th>fmt</th><th>Format</th><th>Immediate</th></tr>
<tr><td>0</td><td>I</td><td>instr[31:20]</td></tr><tr><td>1</td><td>S</td><td>{instr[31:25], instr[11:7]}</td></tr>
<tr><td>2</td><td>B</td><td>{instr[31], instr[7], instr[30:25], instr[11:8], 0}</td></tr>
<tr><td>3</td><td>U</td><td>{instr[31:12], 12'b0}</td></tr>
<tr><td>4</td><td>J</td><td>{instr[31], instr[19:12], instr[20], instr[30:21], 0}</td></tr>
<tr><td>5..7</td><td>none</td><td>0</td></tr></table>""",
  starter="""module rvimm (
  input  logic [31:0] instr,
  input  logic [2:0]  fmt,
  output logic [31:0] imm
);
  assign imm = '0;
endmodule
""",
  ref="""module rvimm(input [31:0] instr, input [2:0] fmt, output reg [31:0] imm);
  always @* case (fmt)
    0: imm = {{20{instr[31]}}, instr[31:20]};
    1: imm = {{20{instr[31]}}, instr[31:25], instr[11:7]};
    2: imm = {{19{instr[31]}}, instr[31], instr[7], instr[30:25], instr[11:8], 1'b0};
    3: imm = {instr[31:12], 12'd0};
    4: imm = {{11{instr[31]}}, instr[31], instr[19:12], instr[20], instr[30:21], 1'b0};
    default: imm = 0; endcase
endmodule
""",
  hint="The sign bit is always instr[31]: that is why the encoding scatters the other bits."),

P(id="rvbr", title="Branch condition unit", track="Architecture", area="RISC-V datapath", kind="implement", level=1, top="rvbr", rst=None,
  ch="vol1.html#instructions",
  spec="""<p>Decide whether a conditional branch is taken from its <code>funct3</code>.</p>
<table><tr><th>funct3</th><th>Branch</th><th>Taken when</th></tr>
<tr><td>000</td><td>beq</td><td>a == b</td></tr><tr><td>001</td><td>bne</td><td>a != b</td></tr>
<tr><td>100</td><td>blt</td><td>a &lt; b signed</td></tr><tr><td>101</td><td>bge</td><td>a &gt;= b signed</td></tr>
<tr><td>110</td><td>bltu</td><td>a &lt; b unsigned</td></tr><tr><td>111</td><td>bgeu</td><td>a &gt;= b unsigned</td></tr>
<tr><td>010, 011</td><td>reserved</td><td>never</td></tr></table>""",
  starter="""module rvbr (
  input  logic [31:0] a, b,
  input  logic [2:0]  funct3,
  output logic        taken
);
  assign taken = 1'b0;
endmodule
""",
  ref="""module rvbr(input [31:0] a, b, input [2:0] funct3, output reg taken);
  always @* case (funct3)
    0: taken = a == b; 1: taken = a != b; 4: taken = $signed(a) < $signed(b); 5: taken = $signed(a) >= $signed(b);
    6: taken = a < b; 7: taken = a >= b; default: taken = 0; endcase
endmodule
""",
  hint="Three comparisons (eq, lt signed, lt unsigned) and funct3[0] inverting them cover every case."),

P(id="rvrf", title="Register file with x0", track="Architecture", area="RISC-V datapath", kind="implement", level=2, top="rvrf", rst=R, cycles=6,
  ch="vol1.html#single-cycle",
  spec="""<p>4 registers of 8 bits (a scaled-down x0..x3; the real one is 32 &#215; 32), two read ports, one write port.</p>
<ul><li>Reads are combinational; register 0 always reads 0.</li>
<li>Write on the clock edge when <code>we</code> and <code>wa != 0</code>.</li>
<li>A read of the register being written in the same cycle returns the <b>old</b> value (no internal bypass).</li>
<li>Reset clears all registers.</li></ul>""",
  starter="""module rvrf (
  input  logic        clk, rst, we,
  input  logic [1:0]  ra1, ra2, wa,
  input  logic [7:0]  wd,
  output logic [7:0]  rd1, rd2
);
endmodule
""",
  ref="""module rvrf(input clk, rst, we, input [1:0] ra1, ra2, wa, input [7:0] wd, output [7:0] rd1, rd2);
  reg [7:0] r [0:3]; integer i;
  assign rd1 = ra1 == 0 ? 8'd0 : r[ra1]; assign rd2 = ra2 == 0 ? 8'd0 : r[ra2];
  always @(posedge clk) if (rst) begin for (i = 0; i < 4; i = i + 1) r[i] <= 0; end
    else if (we && wa != 0) r[wa] <= wd;
endmodule
""",
  hint="Gate the write, and force the read of register 0, so that nothing can ever change what x0 reads."),

# ---------------------------------------------------------------- optimize
P(id="absdiff", title="Absolute difference, smaller", track="RTL design", area="Optimise", kind="optimize", level=2, top="absdiff", rst=None, target=90,
  ch="vol4.html#ppa",
  spec="""<p><code>y = |a - b|</code> for 8-bit unsigned <code>a</code>, <code>b</code>, the kernel of a motion-estimation SAD unit. The given code is correct but builds a comparator <b>and</b> two subtractors. Rewrite it so that it maps to at most the target number of gates; the grader also proves it still computes <code>|a - b|</code> for every input.</p>""",
  starter="""module absdiff (
  input  logic [7:0] a, b,
  output logic [7:0] y
);
  assign y = (a > b) ? (a - b) : (b - a);
endmodule
""",
  ref="""module absdiff(input [7:0] a, b, output [7:0] y);
  wire [8:0] d = {1'b0, a} - {1'b0, b};
  assign y = d[8] ? -d[7:0] : d[7:0];
endmodule
""",
  hint="Subtract once in 9 bits: the borrow (bit 8) already tells you which operand was larger. Then negate conditionally (<code>-x = ~x + 1</code>)."),

P(id="cmpconst", title="Compare without a subtractor", track="RTL design", area="Optimise", kind="optimize", level=2, top="ge100", rst=None, target=8,
  ch="vol0.html#boolean",
  spec="""<p>The flag <code>f</code> is 1 when the 8-bit unsigned <code>x</code> is a multiple of 64 and non-zero (64, 128 or 192). The given code divides. Rewrite it with plain logic so it maps to at most the target number of gates.</p>""",
  starter="""module ge100 (
  input  logic [7:0] x,
  output logic       f
);
  assign f = (x % 64 == 0) && (x != 0);
endmodule
""",
  ref="""module ge100(input [7:0] x, output f);
  assign f = (x[5:0] == 0) && (x[7:6] != 0);
endmodule
""",
  hint="A multiple of 64 has six zero low bits."),

# ---------------------------------------------------------------- verification: write the checker
P(id="vcnt", title="Catch the runaway counter", track="Verification", area="Assertions", kind="verify", level=1, top="bcd", rst=R, cycles=24,
  ch="vol4.html#formalfv",
  spec="""<p>The design <code>bcd</code> counts 0..9 when <code>en</code> is 1 and wraps to 0 (shown below). Write the checker <code>bcd_chk</code> with immediate assertions (<code>assert(...)</code> inside <code>always @(posedge clk)</code>) so that it <b>passes on the correct design</b> and <b>fails on every broken version</b>, which the grader keeps hidden:</p>
<ul><li>one counts to 10 before wrapping;</li><li>one counts when <code>en</code> is 0;</li><li>one wraps to 1 instead of 0.</li></ul>
<p>Every port of the design is an input of your checker. <code>$past(x)</code> is available. Guard assertions with <code>if (!rst)</code>, and remember the first cycle after reset has no meaningful past.</p>""",
  design="""module bcd(input clk, rst, en, output reg [3:0] q);
  always @(posedge clk) if (rst) q <= 0; else if (en) q <= (q == 9) ? 4'd0 : q + 1'b1;
endmodule
""",
  starter="""module bcd_chk (
  input logic       clk, rst, en,
  input logic [3:0] q
);
  logic past_ok = 0;
  always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (1);   // replace with real properties
  end
endmodule
""",
  sol="""module bcd_chk(input clk, rst, en, input [3:0] q);
  reg past_ok = 0; always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (q <= 9);
    if (past_ok && !$past(en)) assert (q == $past(q));
    if (past_ok && $past(en)) assert (q == ($past(q) == 9 ? 0 : $past(q) + 1));
  end
endmodule
""",
  mutants=[
    """module bcd(input clk, rst, en, output reg [3:0] q);
  always @(posedge clk) if (rst) q <= 0; else if (en) q <= (q == 10) ? 4'd0 : q + 1'b1;
endmodule
""",
    """module bcd(input clk, rst, en, output reg [3:0] q);
  always @(posedge clk) if (rst) q <= 0; else q <= (q == 9) ? 4'd0 : q + 1'b1;
endmodule
""",
    """module bcd(input clk, rst, en, output reg [3:0] q);
  always @(posedge clk) if (rst) q <= 0; else if (en) q <= (q == 9) ? 4'd1 : q + 1'b1;
endmodule
"""],
  ports="clk, rst, en, q", wires="wire [3:0] q;", inputs="input clk, rst, en",
  hint="A range check catches the first; 'hold when not enabled' the second; 'next = previous + 1 mod 10' all three."),

P(id="varb", title="Prove the arbiter is safe", track="Verification", area="Assertions", kind="verify", level=2, top="arb", rst=R, cycles=16,
  ch="vol4.html#formalfv",
  spec="""<p>The fixed-priority arbiter <code>arb</code> grants the lowest-numbered requester (shown below). Write <code>arb_chk</code> that passes on it and catches each hidden bug:</p>
<ul><li>a version that can grant two requesters at once;</li><li>a version that can grant a requester that is not requesting;</li><li>a version that sometimes grants nobody while someone requests.</li></ul>""",
  design="""module arb(input clk, rst, input [3:0] req, output [3:0] gnt);
  assign gnt = req & (~req + 1'b1);   // lowest set bit
endmodule
""",
  starter="""module arb_chk (
  input logic       clk, rst,
  input logic [3:0] req, gnt
);
  always @(posedge clk) if (!rst) begin
    assert (1);
  end
endmodule
""",
  sol="""module arb_chk(input clk, rst, input [3:0] req, gnt);
  always @(posedge clk) if (!rst) begin
    assert ((gnt & (gnt - 1'b1)) == 0);
    assert ((gnt & ~req) == 0);
    assert ((req != 0) == (gnt != 0));
  end
endmodule
""",
  mutants=[
    """module arb(input clk, rst, input [3:0] req, output [3:0] gnt);
  assign gnt = req[0] ? (req & 4'b0011) : req & (~req + 1'b1);
endmodule
""",
    """module arb(input clk, rst, input [3:0] req, output [3:0] gnt);
  assign gnt = req == 4'b1000 ? 4'b0100 : req & (~req + 1'b1);
endmodule
""",
    """module arb(input clk, rst, input [3:0] req, output [3:0] gnt);
  assign gnt = req == 4'b0110 ? 4'b0000 : req & (~req + 1'b1);
endmodule
"""],
  ports="clk, rst, req, gnt", wires="wire [3:0] gnt;", inputs="input clk, rst, input [3:0] req",
  hint="Three properties: at most one grant (one-hot-or-zero), grant implies request, any request implies some grant."),

P(id="vhs", title="Valid must wait for ready", track="Verification", area="Protocol checkers", kind="verify", level=2, top="src", rst=R, cycles=20,
  ch="vol6.html#buses",
  spec="""<p>A source <code>src</code> drives a valid/ready channel. The protocol rule (AXI and AXI-stream): once <code>valid</code> is high it must <b>stay high, with <code>data</code> unchanged, until a cycle where <code>ready</code> is high</b>. Write <code>src_chk</code>: it passes on the correct source and catches the hidden bugs:</p>
<ul><li>a source that drops <code>valid</code> after one cycle without a handshake;</li><li>a source that changes <code>data</code> while waiting.</li></ul>""",
  design="""module src(input clk, rst, input go, input ready, input [7:0] nd, output reg valid, output reg [7:0] data);
  always @(posedge clk)
    if (rst) begin valid <= 0; data <= 0; end
    else if (valid && ready) valid <= 0;
    else if (!valid && go) begin valid <= 1; data <= nd; end
endmodule
""",
  starter="""module src_chk (
  input logic       clk, rst, go, ready, valid,
  input logic [7:0] nd, data
);
  logic past_ok = 0;
  always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst && past_ok) begin
    assert (1);
  end
endmodule
""",
  sol="""module src_chk(input clk, rst, go, ready, valid, input [7:0] nd, data);
  reg past_ok = 0; always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst && past_ok)
    if ($past(valid) && !$past(ready)) begin assert (valid); assert (data == $past(data)); end
endmodule
""",
  mutants=[
    """module src(input clk, rst, input go, input ready, input [7:0] nd, output reg valid, output reg [7:0] data);
  always @(posedge clk)
    if (rst) begin valid <= 0; data <= 0; end
    else if (valid) valid <= 0;
    else if (go) begin valid <= 1; data <= nd; end
endmodule
""",
    """module src(input clk, rst, input go, input ready, input [7:0] nd, output reg valid, output reg [7:0] data);
  always @(posedge clk)
    if (rst) begin valid <= 0; data <= 0; end
    else if (valid && ready) valid <= 0;
    else if (go) begin valid <= 1; data <= nd; end
endmodule
"""],
  ports="clk, rst, go, ready, nd, valid, data", wires="wire valid; wire [7:0] data;", inputs="input clk, rst, go, ready, input [7:0] nd",
  hint="'If last cycle had valid and no ready, then now valid is still 1 and data equals its past value.'"),

P(id="vfifo", title="FIFO invariants", track="Verification", area="Assertions", kind="verify", level=3, top="fifo", rst=R, cycles=20,
  ch="vol0.html#fifocdc",
  spec="""<p>A 4-entry FIFO <code>fifo</code> exposes <code>count</code>, <code>full</code>, <code>empty</code> (shown below). Write <code>fifo_chk</code> to catch the hidden bugs:</p>
<ul><li>a version that accepts a push when full (count wraps);</li><li>a version whose <code>full</code> flag is set at 3 entries;</li><li>a version that loses the count when pushing and popping together.</li></ul>""",
  design="""module fifo(input clk, rst, wr, rd, output reg [2:0] count, output full, empty);
  wire push = wr && !full, pop = rd && !empty;
  assign full = count == 4; assign empty = count == 0;
  always @(posedge clk) if (rst) count <= 0; else count <= count + push - pop;
endmodule
""",
  starter="""module fifo_chk (
  input logic       clk, rst, wr, rd, full, empty,
  input logic [2:0] count
);
  logic past_ok = 0;
  always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (1);
  end
endmodule
""",
  sol="""module fifo_chk(input clk, rst, wr, rd, full, empty, input [2:0] count);
  reg past_ok = 0; always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (count <= 4);
    assert (full == (count == 4)); assert (empty == (count == 0));
    if (past_ok) assert (count == $past(count) + ($past(wr) && !$past(full)) - ($past(rd) && !$past(empty)));
  end
endmodule
""",
  mutants=[
    """module fifo(input clk, rst, wr, rd, output reg [2:0] count, output full, empty);
  wire push = wr, pop = rd && !empty;
  assign full = count == 4; assign empty = count == 0;
  always @(posedge clk) if (rst) count <= 0; else count <= count + push - pop;
endmodule
""",
    """module fifo(input clk, rst, wr, rd, output reg [2:0] count, output full, empty);
  wire push = wr && !full, pop = rd && !empty;
  assign full = count >= 3; assign empty = count == 0;
  always @(posedge clk) if (rst) count <= 0; else count <= count + push - pop;
endmodule
""",
    """module fifo(input clk, rst, wr, rd, output reg [2:0] count, output full, empty);
  wire push = wr && !full, pop = rd && !empty;
  assign full = count == 4; assign empty = count == 0;
  always @(posedge clk) if (rst) count <= 0; else if (push) count <= count + 1'b1; else if (pop) count <= count - 1'b1;
endmodule
"""],
  ports="clk, rst, wr, rd, count, full, empty", wires="wire [2:0] count; wire full, empty;", inputs="input clk, rst, wr, rd",
  hint="Flags consistent with the count; count in range; count follows push minus pop exactly."),
]

from lab_problems2 import PROBLEMS2, VERIFY2
PROBLEMS += PROBLEMS2 + VERIFY2
from lab_problems3 import PROBLEMS3
PROBLEMS += PROBLEMS3
from lab_problems4 import PROBLEMS4
PROBLEMS += PROBLEMS4
from lab_problems5 import PROBLEMS5
PROBLEMS += PROBLEMS5
from lab_problems6 import PROBLEMS6
PROBLEMS += PROBLEMS6
from lab_problems7 import PROBLEMS7
PROBLEMS += PROBLEMS7
