"""Proving Ground problem set, part 2: datapath, RISC-V pipeline, caches, protocols, DSP, ECC, timers, more checkers."""
def P(**k): return k
R = ("rst", 1)

def ports_table(rows):
    return "<table><tr><th>Port</th><th>Dir</th><th>Width</th><th>Meaning</th></tr>" + "".join(
        f"<tr><td>{a}</td><td>{b}</td><td>{c}</td><td>{d}</td></tr>" for a, b, c, d in rows) + "</table>"

PROBLEMS2 = [
# ---------------------------------------------------------------- arithmetic
P(id="cla4", title="4-bit carry-lookahead adder", track="RTL design", area="Datapath", kind="implement", level=2, top="cla4", rst=None, ch="vol0.html#arith",
  spec="<p>Add two 4-bit numbers with carry-in, and also produce the group propagate and generate signals a larger adder uses.</p>" + ports_table([
      ("a, b", "in", "4", "operands"), ("cin", "in", "1", "carry in"), ("s", "out", "4", "sum"), ("cout", "out", "1", "carry out"),
      ("pg", "out", "1", "group propagate: every bit propagates (a<sub>i</sub> ^ b<sub>i</sub> for all i)"),
      ("gg", "out", "1", "group generate: the group produces a carry by itself, regardless of cin")]),
  starter="""module cla4 (
  input  logic [3:0] a, b,
  input  logic       cin,
  output logic [3:0] s,
  output logic       cout, pg, gg
);
endmodule
""",
  ref="""module cla4(input [3:0] a, b, input cin, output [3:0] s, output cout, pg, gg);
  wire [3:0] p = a ^ b, g = a & b;
  wire c1 = g[0] | p[0] & cin;
  wire c2 = g[1] | p[1] & g[0] | p[1] & p[0] & cin;
  wire c3 = g[2] | p[2] & g[1] | p[2] & p[1] & g[0] | p[2] & p[1] & p[0] & cin;
  assign gg = g[3] | p[3] & g[2] | p[3] & p[2] & g[1] | p[3] & p[2] & p[1] & g[0];
  assign pg = &p;
  assign cout = gg | pg & cin;
  assign s = p ^ {c3, c2, c1, cin};
endmodule
""",
  hint="p = a ^ b, g = a &amp; b; each carry is g<sub>i</sub> | p<sub>i</sub> &amp; c<sub>i</sub>, expanded so no carry waits for the previous one."),

P(id="mod3", title="Divisible by 3, one bit at a time", track="RTL design", area="FSM", kind="implement", level=2, top="mod3", rst=R, cycles=20, ch="vol0.html#fsm",
  spec="<p>A binary number arrives MSB first on <code>b</code>, one bit per cycle. <code>div3</code> (combinational) is 1 when the number received so far, <b>including the current bit</b>, is a multiple of 3. Reset clears the number to 0.</p><p>Hint for the maths: appending bit b to value v gives 2v + b.</p>",
  starter="""module mod3 (
  input  logic clk, rst, b,
  output logic div3
);
endmodule
""",
  ref="""module mod3(input clk, rst, b, output div3);
  reg [1:0] r;
  wire [2:0] n = {r, 1'b0} + b;
  wire [1:0] nr = n >= 6 ? n - 6 : n >= 3 ? n - 3 : n;
  always @(posedge clk) if (rst) r <= 0; else r <= nr;
  assign div3 = nr == 0;
endmodule
""",
  hint="Keep only the remainder (0, 1, 2): three states. New remainder = (2&#183;r + b) mod 3."),

P(id="booth", title="Radix-4 Booth recoder", track="RTL design", area="Datapath", kind="implement", level=3, top="booth", rst=None, ch="vol0.html#arith",
  spec="<p>Recode one 3-bit window of a multiplier (y<sub>2i+1</sub>, y<sub>2i</sub>, y<sub>2i-1</sub>) into the partial-product selection of a radix-4 Booth multiplier.</p>"
       "<table><tr><th>w[2:0]</th><th>Multiple</th><th>neg</th><th>two</th><th>zero</th></tr>"
       "<tr><td>000, 111</td><td>0</td><td>0</td><td>0</td><td>1</td></tr><tr><td>001, 010</td><td>+1</td><td>0</td><td>0</td><td>0</td></tr>"
       "<tr><td>011</td><td>+2</td><td>0</td><td>1</td><td>0</td></tr><tr><td>100</td><td>-2</td><td>1</td><td>1</td><td>0</td></tr>"
       "<tr><td>101, 110</td><td>-1</td><td>1</td><td>0</td><td>0</td></tr></table>"
       "<p>Also output <code>pp</code>, the 10-bit two's-complement partial product <code>multiple &#215; x</code> for the 8-bit signed multiplicand <code>x</code>.</p>",
  starter="""module booth (
  input  logic signed [7:0] x,
  input  logic        [2:0] w,
  output logic              neg, two, zero,
  output logic signed [9:0] pp
);
endmodule
""",
  ref="""module booth(input signed [7:0] x, input [2:0] w, output neg, two, zero, output reg signed [9:0] pp);
  assign zero = w == 3'b000 || w == 3'b111;
  assign two = w == 3'b011 || w == 3'b100;
  assign neg = w[2] && !zero;
  always @* case (w)
    3'b001, 3'b010: pp = x;  3'b011: pp = x * 2;  3'b100: pp = -(x * 2);  3'b101, 3'b110: pp = -x;  default: pp = 0; endcase
endmodule
""",
  hint="The multiple is -2&#183;w[2] + w[1] + w[0]. Sign-extend x to 10 bits before doubling or negating."),

P(id="cmpmag", title="Magnitude comparator from slices", track="RTL design", area="Combinational", kind="implement", level=1, top="cmpmag", rst=None, ch="vol0.html#combo",
  spec="<p>Compare two 8-bit unsigned numbers and output exactly one of <code>gt</code>, <code>eq</code>, <code>lt</code>.</p>",
  starter="""module cmpmag (
  input  logic [7:0] a, b,
  output logic       gt, eq, lt
);
endmodule
""",
  ref="""module cmpmag(input [7:0] a, b, output gt, eq, lt);
  assign gt = a > b; assign eq = a == b; assign lt = a < b;
endmodule
""",
  hint="One subtraction gives all three: the borrow says lt, a zero result says eq."),

# ---------------------------------------------------------------- counters and sequencers
P(id="johnson", title="Johnson counter", track="RTL design", area="Sequential", kind="implement", level=1, top="johnson", rst=R, cycles=20, ch="vol0.html#seq",
  spec="<p>A 4-bit Johnson (twisted-ring) counter: each enabled cycle, shift left and feed the <b>inverted</b> MSB into bit 0. Reset to 0. The sequence is 0000, 0001, 0011, 0111, 1111, 1110, 1100, 1000, 0000 (8 states, glitch-free decode).</p>",
  starter="""module johnson (
  input  logic       clk, rst, en,
  output logic [3:0] q
);
endmodule
""",
  ref="""module johnson(input clk, rst, en, output reg [3:0] q);
  always @(posedge clk) if (rst) q <= 0; else if (en) q <= {q[2:0], ~q[3]};
endmodule
""",
  hint="One line: concatenate."),

P(id="graycnt", title="Gray-code counter", track="RTL design", area="Sequential", kind="implement", level=2, top="graycnt", rst=R, cycles=24, ch="vol0.html#fifocdc",
  spec="<p>A 4-bit counter whose output <code>g</code> is in Gray code (one bit changes per increment), as an asynchronous FIFO pointer needs. Reset to 0; count when <code>en</code>.</p>",
  starter="""module graycnt (
  input  logic       clk, rst, en,
  output logic [3:0] g
);
endmodule
""",
  ref="""module graycnt(input clk, rst, en, output [3:0] g);
  reg [3:0] b; always @(posedge clk) if (rst) b <= 0; else if (en) b <= b + 1'b1;
  assign g = b ^ (b >> 1);
endmodule
""",
  hint="Count in binary and convert; or register the Gray value (better for CDC: no combinational glitches on the crossing)."),

P(id="pwm", title="PWM generator", track="SoC", area="Peripherals", kind="implement", level=1, top="pwm", rst=R, cycles=24, ch="vol6.html#periph",
  spec="<p>A 4-bit free-running counter <code>cnt</code> counts 0..15 and wraps. Output <code>out</code> (combinational) is 1 while <code>cnt &lt; duty</code>, so <code>duty</code> = 0 is always off and 15 is on for 15 of 16 cycles. Reset clears the counter.</p>",
  starter="""module pwm (
  input  logic       clk, rst,
  input  logic [3:0] duty,
  output logic       out
);
endmodule
""",
  ref="""module pwm(input clk, rst, input [3:0] duty, output out);
  reg [3:0] cnt; always @(posedge clk) if (rst) cnt <= 0; else cnt <= cnt + 1'b1;
  assign out = cnt < duty;
endmodule
""",
  hint="A counter and a comparator. A real timer also double-buffers duty so a write mid-period cannot glitch the output."),

P(id="wdog", title="Watchdog timer", track="SoC", area="Peripherals", kind="implement", level=2, top="wdog", rst=R, cycles=24, ch="vol6.html#periph",
  spec="<p>A watchdog: a 3-bit down-counter loaded with 7 at reset and whenever <code>kick</code> is 1. Otherwise it counts down each cycle. When it is 0 and not kicked, <code>bark</code> goes to 1 and stays 1 until reset (a sticky flag, registered). The counter stays at 0.</p>",
  starter="""module wdog (
  input  logic clk, rst, kick,
  output logic bark
);
endmodule
""",
  ref="""module wdog(input clk, rst, kick, output reg bark);
  reg [2:0] c;
  always @(posedge clk)
    if (rst) begin c <= 7; bark <= 0; end
    else if (kick) c <= 7;
    else if (c != 0) c <= c - 1'b1;
    else bark <= 1;
endmodule
""",
  hint="Kick wins over everything except reset. The flag is set from the expired state, not from the transition."),

P(id="debounce", title="Debouncer", track="RTL design", area="Sequential", kind="implement", level=2, top="debounce", rst=R, cycles=20, ch="vol0.html#seq",
  spec="<p>Accept a new value of a noisy input <code>in</code> only after it has been stable for 4 consecutive cycles. A 2-bit counter counts cycles in which <code>in != out</code>; any cycle with <code>in == out</code> clears it; when the counter is 3 and <code>in != out</code> again, <code>out</code> takes <code>in</code> and the counter clears. Reset: <code>out = 0</code>, counter 0.</p>",
  starter="""module debounce (
  input  logic clk, rst, in,
  output logic out
);
endmodule
""",
  ref="""module debounce(input clk, rst, in, output reg out);
  reg [1:0] c;
  always @(posedge clk)
    if (rst) begin out <= 0; c <= 0; end
    else if (in == out) c <= 0;
    else if (c == 3) begin out <= in; c <= 0; end
    else c <= c + 1'b1;
endmodule
""",
  hint="Three cases per cycle: input agrees (clear), disagrees and the count is full (accept), disagrees otherwise (count)."),

# ---------------------------------------------------------------- RISC-V pipeline and memory
P(id="rvload", title="Load data alignment", track="Architecture", area="RISC-V datapath", kind="implement", level=2, top="rvload", rst=None, ch="vol1.html#single-cycle",
  spec="<p>The load unit receives the aligned 32-bit memory word <code>w</code> and the low address bits <code>a</code>; produce the register value for each load.</p>"
       "<table><tr><th>funct3</th><th>Load</th><th>Result</th></tr><tr><td>000</td><td>lb</td><td>byte a, sign-extended</td></tr>"
       "<tr><td>001</td><td>lh</td><td>half-word at a[1] (a[0] = 0), sign-extended</td></tr><tr><td>010</td><td>lw</td><td>w</td></tr>"
       "<tr><td>100</td><td>lbu</td><td>byte a, zero-extended</td></tr><tr><td>101</td><td>lhu</td><td>half-word, zero-extended</td></tr><tr><td>others</td><td>-</td><td>0</td></tr></table><p>Little-endian: byte 0 is <code>w[7:0]</code>.</p>",
  starter="""module rvload (
  input  logic [31:0] w,
  input  logic [1:0]  a,
  input  logic [2:0]  funct3,
  output logic [31:0] d
);
  assign d = '0;
endmodule
""",
  ref="""module rvload(input [31:0] w, input [1:0] a, input [2:0] funct3, output reg [31:0] d);
  wire [7:0] by = w >> (a * 8); wire [15:0] hw = a[1] ? w[31:16] : w[15:0];
  always @* case (funct3)
    0: d = {{24{by[7]}}, by}; 1: d = {{16{hw[15]}}, hw}; 2: d = w; 4: d = {24'd0, by}; 5: d = {16'd0, hw}; default: d = 0; endcase
endmodule
""",
  hint="Shift the word right by 8&#183;a first, then extend."),

P(id="rvstore", title="Store byte-enable and data", track="Architecture", area="RISC-V datapath", kind="implement", level=2, top="rvstore", rst=None, ch="vol1.html#single-cycle",
  spec="<p>Produce the 4-bit byte-enable <code>be</code> and the 32-bit write data <code>wd</code> (the store value replicated into the right lanes) for sb (funct3 = 000), sh (001), sw (010) at address low bits <code>a</code>. Other funct3: <code>be = 0</code>, <code>wd = 0</code>. The data is replicated into every lane, so lanes that are not enabled carry copies too.</p>"
       "<p>sb: <code>wd = {4{v[7:0]}}</code>, <code>be = 1 &lt;&lt; a</code>. sh: <code>wd = {2{v[15:0]}}</code>, <code>be = a[1] ? 1100 : 0011</code>. sw: <code>wd = v</code>, <code>be = 1111</code>.</p>",
  starter="""module rvstore (
  input  logic [31:0] v,
  input  logic [1:0]  a,
  input  logic [2:0]  funct3,
  output logic [3:0]  be,
  output logic [31:0] wd
);
  assign be = '0;
  assign wd = '0;
endmodule
""",
  ref="""module rvstore(input [31:0] v, input [1:0] a, input [2:0] funct3, output reg [3:0] be, output reg [31:0] wd);
  always @* case (funct3)
    0: begin be = 4'd1 << a; wd = {4{v[7:0]}}; end
    1: begin be = a[1] ? 4'b1100 : 4'b0011; wd = {2{v[15:0]}}; end
    2: begin be = 4'b1111; wd = v; end
    default: begin be = 0; wd = 0; end endcase
endmodule
""",
  hint="Replicating the data into every lane means the memory just picks lanes by byte-enable; no shifter needed."),

P(id="fwd", title="Forwarding unit", track="Architecture", area="RISC-V pipeline", kind="implement", level=2, top="fwd", rst=None, ch="vol1.html#pipeline",
  spec="<p>The forwarding unit of a 5-stage pipeline selects each ALU operand source.</p>"
       "<ul><li><code>fa = 2</code> when the EX/MEM instruction writes a register (<code>mem_we</code>), its <code>mem_rd != 0</code> and equals <code>ex_rs1</code>.</li>"
       "<li>else <code>fa = 1</code> when the MEM/WB instruction writes (<code>wb_we</code>), <code>wb_rd != 0</code> and equals <code>ex_rs1</code>.</li>"
       "<li>else <code>fa = 0</code> (register file). <code>fb</code>: the same for <code>ex_rs2</code>.</li></ul><p>The newer result (MEM) must win.</p>",
  starter="""module fwd (
  input  logic [4:0] ex_rs1, ex_rs2, mem_rd, wb_rd,
  input  logic       mem_we, wb_we,
  output logic [1:0] fa, fb
);
  assign fa = '0;
  assign fb = '0;
endmodule
""",
  ref="""module fwd(input [4:0] ex_rs1, ex_rs2, mem_rd, wb_rd, input mem_we, wb_we, output [1:0] fa, fb);
  assign fa = (mem_we && mem_rd != 0 && mem_rd == ex_rs1) ? 2 : (wb_we && wb_rd != 0 && wb_rd == ex_rs1) ? 1 : 0;
  assign fb = (mem_we && mem_rd != 0 && mem_rd == ex_rs2) ? 2 : (wb_we && wb_rd != 0 && wb_rd == ex_rs2) ? 1 : 0;
endmodule
""",
  hint="Two missed details break real cores: x0 must never be forwarded, and the MEM stage must have priority over WB."),

P(id="hazard", title="Load-use stall", track="Architecture", area="RISC-V pipeline", kind="implement", level=2, top="hazard", rst=None, ch="vol1.html#pipeline",
  spec="<p>Detect the load-use hazard: stall when the instruction in EX is a load (<code>ex_load</code>) whose destination <code>ex_rd</code> (not x0) is a source of the instruction in ID: <code>ex_rd == id_rs1</code> with <code>id_use1</code>, or <code>ex_rd == id_rs2</code> with <code>id_use2</code> (the use flags say whether the instruction really reads that register). Output <code>stall</code>; on a stall the pipeline holds PC and IF/ID and inserts a bubble, which is outside this block.</p>",
  starter="""module hazard (
  input  logic       ex_load, id_use1, id_use2,
  input  logic [4:0] ex_rd, id_rs1, id_rs2,
  output logic       stall
);
  assign stall = 1'b0;
endmodule
""",
  ref="""module hazard(input ex_load, id_use1, id_use2, input [4:0] ex_rd, id_rs1, id_rs2, output stall);
  assign stall = ex_load && ex_rd != 0 && ((id_use1 && ex_rd == id_rs1) || (id_use2 && ex_rd == id_rs2));
endmodule
""",
  hint="Without the use flags, an lui or jal whose rs fields happen to match would stall for nothing: correct but slow."),

P(id="csrrw", title="CSR read-modify-write", track="Architecture", area="RISC-V datapath", kind="implement", level=2, top="csrrw", rst=R, cycles=10, ch="vol1.html#traps",
  spec="<p>One 8-bit CSR with the Zicsr operations. When <code>en</code>: <code>rd_val</code> (combinational) is the old value; the new value is <code>src</code> (op = 01, csrrw), <code>old | src</code> (10, csrrs), <code>old &amp; ~src</code> (11, csrrc). Op 00 does nothing. As in RISC-V, csrrs/csrrc with <code>src == 0</code> must <b>not write</b> (here: the value stays; there is a <code>wrote</code> output, combinational, that is 1 only when a write really happens). Reset: CSR = 8'h00.</p>",
  starter="""module csrrw (
  input  logic       clk, rst, en,
  input  logic [1:0] op,
  input  logic [7:0] src,
  output logic [7:0] rd_val,
  output logic       wrote
);
endmodule
""",
  ref="""module csrrw(input clk, rst, en, input [1:0] op, input [7:0] src, output [7:0] rd_val, output wrote);
  reg [7:0] c; assign rd_val = c;
  assign wrote = en && (op == 1 || (op[1] && src != 0));
  wire [7:0] nv = op == 1 ? src : op == 2 ? (c | src) : (c & ~src);
  always @(posedge clk) if (rst) c <= 0; else if (wrote) c <= nv;
endmodule
""",
  hint="The 'no write when rs1 is x0' rule matters for CSRs with side effects on write."),

P(id="plru4", title="Tree pseudo-LRU for 4 ways", track="Architecture", area="Caches", kind="implement", level=3, top="plru4", rst=R, cycles=16, ch="vol4.html#caches",
  spec="<p>Three bits b0 (root), b1 (ways 0/1), b2 (ways 2/3) pick the victim of a 4-way set: <code>victim = b0 ? (b2 ? 3 : 2) : (b1 ? 1 : 0)</code> (combinational).</p>"
       "<p>On an access to way <code>w</code> (when <code>acc</code>), point the bits <b>away</b> from w: for w = 0: b0 = 1, b1 = 1; w = 1: b0 = 1, b1 = 0; w = 2: b0 = 0, b2 = 1; w = 3: b0 = 0, b2 = 0. The other bit is unchanged. Reset: all 0.</p>",
  starter="""module plru4 (
  input  logic       clk, rst, acc,
  input  logic [1:0] w,
  output logic [1:0] victim
);
endmodule
""",
  ref="""module plru4(input clk, rst, acc, input [1:0] w, output [1:0] victim);
  reg b0, b1, b2;
  assign victim = b0 ? (b2 ? 2'd3 : 2'd2) : (b1 ? 2'd1 : 2'd0);
  always @(posedge clk) if (rst) begin b0 <= 0; b1 <= 0; b2 <= 0; end
    else if (acc) begin b0 <= ~w[1]; if (!w[1]) b1 <= ~w[0]; else b2 <= ~w[0]; end
endmodule
""",
  hint="Each bit on the path from the root to the accessed way is set to point to the other half."),

P(id="tagcmp", title="Cache hit logic", track="Architecture", area="Caches", kind="implement", level=2, top="tagcmp", rst=None, ch="vol4.html#caches",
  spec="<p>A 2-way set-associative look-up. Each way has a valid bit and a 6-bit tag. Output <code>hit</code>, the one-hot <code>way</code> that hit (2 bits; 0 on a miss) and <code>dout</code>, the 8-bit data of the hitting way (0 on a miss). Assume both ways never hit at once.</p>",
  starter="""module tagcmp (
  input  logic [5:0] tag, tag0, tag1,
  input  logic       v0, v1,
  input  logic [7:0] d0, d1,
  output logic       hit,
  output logic [1:0] way,
  output logic [7:0] dout
);
endmodule
""",
  ref="""module tagcmp(input [5:0] tag, tag0, tag1, input v0, v1, input [7:0] d0, d1, output hit, output [1:0] way, output [7:0] dout);
  wire h0 = v0 && tag0 == tag, h1 = v1 && tag1 == tag;
  assign way = {h1, h0}; assign hit = h0 | h1;
  assign dout = ({8{h0}} & d0) | ({8{h1}} & d1);
endmodule
""",
  hint="An AND-OR mux driven by the one-hot hit vector is what real caches use: no priority encoder in the data path."),

P(id="plic", title="Interrupt priority select", track="SoC", area="Interrupts", kind="implement", level=2, top="prisel", rst=None, ch="vol6.html#plic",
  spec="<p>Four interrupt sources, each with a pending bit and a 2-bit priority (0 = never). Output <code>id</code>: the pending source with the highest priority, lowest index on a tie; 0..3 encoded as 1..4, and 0 when none qualifies. Output <code>irq</code> = 1 when the winner's priority is greater than <code>threshold</code>.</p>",
  starter="""module prisel (
  input  logic [3:0] pend,
  input  logic [1:0] p0, p1, p2, p3,
  input  logic [1:0] threshold,
  output logic [2:0] id,
  output logic       irq
);
endmodule
""",
  ref="""module prisel(input [3:0] pend, input [1:0] p0, p1, p2, p3, input [1:0] threshold, output reg [2:0] id, output irq);
  reg [1:0] best; integer i; reg [1:0] pr;
  always @* begin id = 0; best = 0;
    for (i = 0; i < 4; i = i + 1) begin
      pr = i == 0 ? p0 : i == 1 ? p1 : i == 2 ? p2 : p3;
      if (pend[i] && pr > best) begin best = pr; id = i + 1; end end end
  assign irq = id != 0 && best > threshold;
endmodule
""",
  hint="Scan from source 0 up, replacing only on a strictly greater priority: that gives lowest-index-wins on ties."),

# ---------------------------------------------------------------- protocols
P(id="i2cdet", title="I2C start and stop detector", track="Protocols", area="Serial", kind="implement", level=2, top="i2cdet", rst=R, cycles=16, ch="vol10.html#periphbus",
  spec="<p>Sampled versions of SCL and SDA arrive each clock. A <b>start</b> is SDA falling while SCL is high; a <b>stop</b> is SDA rising while SCL is high. Output one-cycle pulses <code>start</code> and <code>stop</code> (combinational from the current samples and the previous SDA; SCL must be high in both cycles). Previous SDA resets to 1 (bus idle).</p>",
  starter="""module i2cdet (
  input  logic clk, rst, scl, sda,
  output logic start, stop
);
endmodule
""",
  ref="""module i2cdet(input clk, rst, scl, sda, output start, stop);
  reg ps, pc; always @(posedge clk) if (rst) begin ps <= 1; pc <= 1; end else begin ps <= sda; pc <= scl; end
  assign start = scl && pc && ps && !sda;
  assign stop = scl && pc && !ps && sda;
endmodule
""",
  hint="Register both lines; reset previous SCL high too, since the bus idles high."),

P(id="spitx", title="SPI mode-0 transmitter", track="Protocols", area="Serial", kind="implement", level=3, top="spitx", rst=R, cycles=22, ch="vol6.html#periph",
  spec="<p>Send a byte MSB first, SPI mode 0, with SCLK = clk/2.</p><ul><li>Idle: <code>cs_n = 1</code>, <code>sclk = 0</code>, <code>mosi = 0</code>, <code>busy = 0</code>.</li>"
       "<li>On <code>go</code> while idle: capture <code>data</code>; next cycle <code>cs_n = 0</code>, <code>mosi</code> = bit 7, <code>sclk = 0</code>, <code>busy = 1</code>.</li>"
       "<li>Then alternate: a cycle with <code>sclk = 1</code> (receiver samples), a cycle with <code>sclk = 0</code> and <code>mosi</code> = next bit. After the 8th high phase, return to idle (<code>cs_n = 1</code>).</li></ul><p>All outputs registered. 1 + 16 cycles per byte.</p>",
  starter="""module spitx (
  input  logic       clk, rst, go,
  input  logic [7:0] data,
  output logic       cs_n, sclk, mosi, busy
);
endmodule
""",
  ref="""module spitx(input clk, rst, go, input [7:0] data, output reg cs_n, sclk, mosi, busy);
  reg [7:0] sh; reg [2:0] n;
  always @(posedge clk)
    if (rst) begin cs_n <= 1; sclk <= 0; mosi <= 0; busy <= 0; sh <= 0; n <= 0; end
    else if (!busy) begin
      if (go) begin busy <= 1; cs_n <= 0; sh <= data; mosi <= data[7]; n <= 0; sclk <= 0; end
    end else if (!sclk) sclk <= 1;
    else begin
      sclk <= 0;
      if (n == 7) begin busy <= 0; cs_n <= 1; mosi <= 0; end
      else begin n <= n + 1'b1; sh <= {sh[6:0], 1'b0}; mosi <= sh[6]; end
    end
endmodule
""",
  hint="Track the phase with sclk itself; shift on the falling edge so data is stable for the receiver's rising-edge sample."),

P(id="credit", title="Credit counter", track="Protocols", area="Flow control", kind="implement", level=2, top="credit", rst=R, cycles=20, ch="vol6.html#noc",
  spec="<p>A link sender may transmit only while it holds credits. Reset to 4 credits. Each cycle: <code>send</code> spends one credit (allowed only if <code>can_send</code>), <code>ret</code> returns one. Both together: count unchanged. A send without credit is ignored. <code>can_send = credits != 0</code>, combinational; <code>credits</code> 3 bits.</p>",
  starter="""module credit (
  input  logic       clk, rst, send, ret,
  output logic       can_send,
  output logic [2:0] credits
);
endmodule
""",
  ref="""module credit(input clk, rst, send, ret, output can_send, output reg [2:0] credits);
  assign can_send = credits != 0;
  wire s = send && can_send;
  always @(posedge clk) if (rst) credits <= 4; else credits <= credits + ret - s;
endmodule
""",
  hint="This is how PCIe, CHI and NoC links avoid overflowing the receiver's buffers without a ready wire."),

P(id="axilw", title="AXI4-Lite write slave", track="Protocols", area="AMBA", kind="implement", level=3, top="axilw", rst=R, cycles=10, ch="vol6.html#buses",
  spec="<p>A one-register (8-bit) AXI4-Lite write slave that accepts address and data in either order.</p>"
       "<ul><li><code>awready = !aw_got</code>, <code>wready = !w_got</code> (combinational from two internal flags).</li>"
       "<li>A handshake on AW sets <code>aw_got</code>; on W sets <code>w_got</code> and captures <code>wdata</code>.</li>"
       "<li>When both flags are set and <code>bvalid</code> is 0: write the register (from the captured data), set <code>bvalid</code>, clear both flags.</li>"
       "<li><code>bvalid</code> clears when <code>bready</code>. Output <code>r</code> is the register. Reset: everything 0.</li></ul>",
  starter="""module axilw (
  input  logic       clk, rst,
  input  logic       awvalid, wvalid, bready,
  input  logic [7:0] wdata,
  output logic       awready, wready, bvalid,
  output logic [7:0] r
);
endmodule
""",
  ref="""module axilw(input clk, rst, awvalid, wvalid, bready, input [7:0] wdata, output awready, wready, output reg bvalid, output reg [7:0] r);
  reg aw_got, w_got; reg [7:0] d;
  assign awready = !aw_got; assign wready = !w_got;
  always @(posedge clk)
    if (rst) begin aw_got <= 0; w_got <= 0; d <= 0; r <= 0; bvalid <= 0; end
    else begin
      if (awvalid && awready) aw_got <= 1;
      if (wvalid && wready) begin w_got <= 1; d <= wdata; end
      if (aw_got && w_got && !bvalid) begin r <= d; bvalid <= 1; aw_got <= 0; w_got <= 0; end
      else if (bvalid && bready) bvalid <= 0;
    end
endmodule
""",
  hint="Do not assume AW comes first: AXI allows the data before the address."),

# ---------------------------------------------------------------- DSP, ECC, CRC
P(id="mavg", title="Moving average of 4", track="DSP", area="Filters", kind="implement", level=2, top="mavg", rst=R, cycles=12, ch="vol7.html#fixedpt",
  spec="<p>Each cycle a new 6-bit sample <code>x</code> arrives. Output <code>y</code> (combinational) = (x + the previous three samples) / 4, truncated (8-bit sum, take bits [7:2]). The delay line resets to zero.</p>",
  starter="""module mavg (
  input  logic       clk, rst,
  input  logic [5:0] x,
  output logic [5:0] y
);
endmodule
""",
  ref="""module mavg(input clk, rst, input [5:0] x, output [5:0] y);
  reg [5:0] d1, d2, d3;
  always @(posedge clk) if (rst) begin d1 <= 0; d2 <= 0; d3 <= 0; end else begin d1 <= x; d2 <= d1; d3 <= d2; end
  wire [7:0] s = x + d1 + d2 + d3;
  assign y = s[7:2];
endmodule
""",
  hint="Make the sum 8 bits wide before adding, or the carries are lost. A running sum (add new, subtract oldest) scales better for long windows."),

P(id="hamenc", title="Hamming(7,4) encoder", track="Low power and security", area="ECC", kind="implement", level=2, top="hamenc", rst=None, ch="vol7.html#chcoding",
  spec="<p>Encode 4 data bits into a 7-bit Hamming code, positions 1..7 = c[0]..c[6]: c = {d3, d2, d1, p4, d0, p2, p1} where p1 = d0^d1^d3, p2 = d0^d2^d3, p4 = d1^d2^d3. (Parity bits sit at positions 1, 2, 4.)</p>",
  starter="""module hamenc (
  input  logic [3:0] d,
  output logic [6:0] c
);
  assign c = '0;
endmodule
""",
  ref="""module hamenc(input [3:0] d, output [6:0] c);
  wire p1 = d[0] ^ d[1] ^ d[3], p2 = d[0] ^ d[2] ^ d[3], p4 = d[1] ^ d[2] ^ d[3];
  assign c = {d[3], d[2], d[1], p4, d[0], p2, p1};
endmodule
""",
  hint="Each parity bit covers the positions whose index has that bit set: p1 covers 3, 5, 7; p2 covers 3, 6, 7; p4 covers 5, 6, 7."),

P(id="hamdec", title="Hamming(7,4) single-error correction", track="Low power and security", area="ECC", kind="implement", level=3, top="hamdec", rst=None, ch="vol7.html#chcoding",
  spec="<p>Decode the code of the previous problem with at most one flipped bit. Syndrome s = {s4, s2, s1} with s1 = c1^c3^c5^c7, s2 = c2^c3^c6^c7, s4 = c4^c5^c6^c7 (c<sub>k</sub> is position k, i.e. <code>c[k-1]</code>). A non-zero syndrome is the position of the flipped bit: flip it, then output the data bits <code>d = {c7, c6, c5, c3}</code> and <code>err = (s != 0)</code>.</p>",
  starter="""module hamdec (
  input  logic [6:0] c,
  output logic [3:0] d,
  output logic       err
);
endmodule
""",
  ref="""module hamdec(input [6:0] c, output [3:0] d, output err);
  wire s1 = c[0] ^ c[2] ^ c[4] ^ c[6], s2 = c[1] ^ c[2] ^ c[5] ^ c[6], s4 = c[3] ^ c[4] ^ c[5] ^ c[6];
  wire [2:0] s = {s4, s2, s1};
  wire [6:0] f = c ^ (s == 0 ? 7'd0 : 7'd1 << (s - 1));
  assign d = {f[6], f[5], f[4], f[2]}; assign err = s != 0;
endmodule
""",
  hint="Position k is bit k-1 of the vector: the off-by-one is the classic bug here."),

P(id="crc8", title="Serial CRC-8", track="Protocols", area="Serial", kind="implement", level=2, top="crc8", rst=R, cycles=20, ch="vol10.html#pcs",
  spec="<p>A bit-serial CRC-8 with polynomial x<sup>8</sup>+x<sup>2</sup>+x+1 (0x07), MSB first, initial value 0. Each cycle with <code>en</code>: <code>fb = crc[7] ^ din</code>; <code>crc &lt;= {crc[6:0], 1'b0} ^ (fb ? 8'h07 : 8'h00)</code>.</p>",
  starter="""module crc8 (
  input  logic       clk, rst, en, din,
  output logic [7:0] crc
);
endmodule
""",
  ref="""module crc8(input clk, rst, en, din, output reg [7:0] crc);
  wire fb = crc[7] ^ din;
  always @(posedge clk) if (rst) crc <= 0; else if (en) crc <= {crc[6:0], 1'b0} ^ (fb ? 8'h07 : 8'h00);
endmodule
""",
  hint="An LFSR whose feedback is XORed with the input bit; the polynomial's low bits say which stages take the feedback."),

P(id="parity", title="Byte parity with error flag", track="Low power and security", area="ECC", kind="implement", level=1, top="parchk", rst=None, ch="vol11.html#safety",
  spec="<p>Generate even parity <code>p</code> for an 8-bit byte (p makes the total number of ones even), and check a received byte <code>rx</code> with its received parity <code>rp</code>: <code>bad</code> = 1 when the 9 bits have odd parity.</p>",
  starter="""module parchk (
  input  logic [7:0] d, rx,
  input  logic       rp,
  output logic       p, bad
);
endmodule
""",
  ref="""module parchk(input [7:0] d, rx, input rp, output p, bad);
  assign p = ^d; assign bad = ^{rx, rp};
endmodule
""",
  hint="The reduction XOR <code>^x</code> is the parity of x."),

# ---------------------------------------------------------------- CDC (single-clock models)
P(id="sync2", title="Two-flop synchroniser and edge pulse", track="RTL design", area="CDC", kind="implement", level=1, top="sync2", rst=R, cycles=14, ch="vol0.html#fifocdc",
  spec="<p>Synchronise an asynchronous level <code>a</code> through two flops (<code>s1</code>, <code>s2</code>), then output <code>lvl = s2</code> and a one-cycle pulse <code>rise</code> when the synchronised level goes 0 &#8594; 1 (needs a third flop). All flops reset to 0.</p>",
  starter="""module sync2 (
  input  logic clk, rst, a,
  output logic lvl, rise
);
endmodule
""",
  ref="""module sync2(input clk, rst, a, output lvl, rise);
  reg s1, s2, s3;
  always @(posedge clk) if (rst) begin s1 <= 0; s2 <= 0; s3 <= 0; end else begin s1 <= a; s2 <= s1; s3 <= s2; end
  assign lvl = s2; assign rise = s2 & ~s3;
endmodule
""",
  hint="Never use s1 for logic: it may be metastable. Edge-detect after the synchroniser, not before."),

P(id="rstsync", title="Reset synchroniser", track="RTL design", area="CDC", kind="implement", level=2, top="rstsync", rst=("arst", 1), cycles=10, ch="vol6.html#clkrst",
  spec="<p>Asynchronous assert, synchronous de-assert: two flops with D of the first tied to 1, both cleared asynchronously by <code>arst</code>. <code>rst_n_out</code> is the second flop: it goes 0 immediately with <code>arst</code> and returns to 1 two clocks after <code>arst</code> is released.</p>",
  starter="""module rstsync (
  input  logic clk, arst,
  output logic rst_n_out
);
endmodule
""",
  ref="""module rstsync(input clk, arst, output rst_n_out);
  reg r1, r2;
  always @(posedge clk or posedge arst) if (arst) begin r1 <= 0; r2 <= 0; end else begin r1 <= 1; r2 <= r1; end
  assign rst_n_out = r2;
endmodule
""",
  hint="The asynchronous clear is in the sensitivity list; the release travels through the flops one clock at a time."),
]

# ---------------------------------------------------------------- more checkers
VERIFY2 = [
P(id="vonehot", title="Prove the FSM stays one-hot", track="Verification", area="Assertions", kind="verify", level=2, top="ring", rst=R, cycles=16, ch="vol0.html#fsm",
  spec="<p>The FSM <code>ring</code> keeps a one-hot state in <code>s</code> and rotates it when <code>step</code> (shown below). Write <code>ring_chk</code> to catch the hidden versions that: can reach the all-zero state; can hold two hot bits; rotate the wrong way.</p>",
  design="""module ring(input clk, rst, step, output reg [3:0] s);
  always @(posedge clk) if (rst) s <= 4'b0001; else if (step) s <= {s[2:0], s[3]};
endmodule
""",
  starter="""module ring_chk (
  input logic       clk, rst, step,
  input logic [3:0] s
);
  logic past_ok = 0;
  always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (1);
  end
endmodule
""",
  sol="""module ring_chk(input clk, rst, step, input [3:0] s);
  reg past_ok = 0; always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (s != 0 && (s & (s - 1'b1)) == 0);
    if (past_ok && $past(step)) assert (s == {$past(s[2:0]), $past(s[3])});
  end
endmodule
""",
  mutants=["""module ring(input clk, rst, step, output reg [3:0] s);
  always @(posedge clk) if (rst) s <= 4'b0001; else if (step) s <= {s[2:0], 1'b0};
endmodule
""", """module ring(input clk, rst, step, output reg [3:0] s);
  always @(posedge clk) if (rst) s <= 4'b0001; else if (step) s <= {s[2:0], s[3] | s[0]};
endmodule
""", """module ring(input clk, rst, step, output reg [3:0] s);
  always @(posedge clk) if (rst) s <= 4'b0001; else if (step) s <= {s[0], s[3:1]};
endmodule
"""],
  ports="clk, rst, step, s", wires="wire [3:0] s;", inputs="input clk, rst, step",
  hint="Two properties: the state is one-hot; a step moves the hot bit up by one, wrapping."),

P(id="vmutex", title="Mutual exclusion in a lock", track="Verification", area="Assertions", kind="verify", level=2, top="lock2", rst=R, cycles=16, ch="vol5.html#locks",
  spec="<p>Two requesters share a resource through <code>lock2</code>: <code>own0</code>/<code>own1</code> say who holds it; a holder keeps it until it releases (<code>rel</code>). Write <code>lock2_chk</code> that catches the hidden versions that: can grant both at once; drop ownership without a release; grant a requester that is not asking.</p>",
  design="""module lock2(input clk, rst, req0, req1, rel, output reg own0, own1);
  always @(posedge clk)
    if (rst) begin own0 <= 0; own1 <= 0; end
    else if ((own0 || own1) && rel) begin own0 <= 0; own1 <= 0; end
    else if (!own0 && !own1) begin if (req0) own0 <= 1; else if (req1) own1 <= 1; end
endmodule
""",
  starter="""module lock2_chk (
  input logic clk, rst, req0, req1, rel, own0, own1
);
  logic past_ok = 0;
  always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (1);
  end
endmodule
""",
  sol="""module lock2_chk(input clk, rst, req0, req1, rel, own0, own1);
  reg past_ok = 0; always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (!(own0 && own1));
    if (past_ok && $past(own0) && !$past(rel)) assert (own0);
    if (past_ok && $past(own1) && !$past(rel)) assert (own1);
    if (past_ok && !$past(own0) && own0) assert ($past(req0));
    if (past_ok && !$past(own1) && own1) assert ($past(req1));
  end
endmodule
""",
  mutants=["""module lock2(input clk, rst, req0, req1, rel, output reg own0, own1);
  always @(posedge clk)
    if (rst) begin own0 <= 0; own1 <= 0; end
    else if ((own0 || own1) && rel) begin own0 <= 0; own1 <= 0; end
    else begin if (req0 && !own1) own0 <= 1; if (req1 && !own0) own1 <= 1; end
endmodule
""", """module lock2(input clk, rst, req0, req1, rel, output reg own0, own1);
  always @(posedge clk)
    if (rst) begin own0 <= 0; own1 <= 0; end
    else if ((own0 || own1) && (rel || req1)) begin own0 <= 0; own1 <= 0; end
    else if (!own0 && !own1) begin if (req0) own0 <= 1; else if (req1) own1 <= 1; end
endmodule
""", """module lock2(input clk, rst, req0, req1, rel, output reg own0, own1);
  always @(posedge clk)
    if (rst) begin own0 <= 0; own1 <= 0; end
    else if ((own0 || own1) && rel) begin own0 <= 0; own1 <= 0; end
    else if (!own0 && !own1) begin if (req0) own0 <= 1; else if (req1 || rel) own1 <= 1; end
endmodule
"""],
  ports="clk, rst, req0, req1, rel, own0, own1", wires="wire own0, own1;", inputs="input clk, rst, req0, req1, rel",
  hint="Safety (never both), stability (ownership only ends by release), and legality (ownership only starts on a request)."),

P(id="vcredit", title="Never overflow the receiver", track="Verification", area="Protocol checkers", kind="verify", level=2, top="crd", rst=R, cycles=16, ch="vol6.html#noc",
  spec="<p>A credit counter <code>crd</code> starts at 3 credits (shown below). Write <code>crd_chk</code>: it must catch the hidden versions that send with zero credits, lose a credit when send and return coincide, and can exceed the initial 3 credits.</p>",
  design="""module crd(input clk, rst, send, ret, output reg [2:0] c, output ok);
  assign ok = c != 0;
  always @(posedge clk) if (rst) c <= 3; else c <= c + (ret && c != 3) - (send && ok);
endmodule
""",
  starter="""module crd_chk (
  input logic       clk, rst, send, ret, ok,
  input logic [2:0] c
);
  logic past_ok = 0;
  always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (1);
  end
endmodule
""",
  sol="""module crd_chk(input clk, rst, send, ret, ok, input [2:0] c);
  reg past_ok = 0; always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (c <= 3); assert (ok == (c != 0));
    if (past_ok) assert (c == $past(c) + ($past(ret) && $past(c) != 3) - ($past(send) && $past(c) != 0));
  end
endmodule
""",
  mutants=["""module crd(input clk, rst, send, ret, output reg [2:0] c, output ok);
  assign ok = 1;
  always @(posedge clk) if (rst) c <= 3; else c <= c + (ret && c != 3) - (send && ok);
endmodule
""", """module crd(input clk, rst, send, ret, output reg [2:0] c, output ok);
  assign ok = c != 0;
  always @(posedge clk) if (rst) c <= 3; else if (send && ok) c <= c - 1'b1; else if (ret && c != 3) c <= c + 1'b1;
endmodule
""", """module crd(input clk, rst, send, ret, output reg [2:0] c, output ok);
  assign ok = c != 0;
  always @(posedge clk) if (rst) c <= 3; else c <= c + ret - (send && ok);
endmodule
"""],
  ports="clk, rst, send, ret, c, ok", wires="wire [2:0] c; wire ok;", inputs="input clk, rst, send, ret",
  hint="Bounds, flag consistency, and the exact update rule against $past."),
]
