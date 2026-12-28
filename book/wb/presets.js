/* Workbench examples: design, second design, stimulus, constraints. One example per idea; every one runs. */
const WB_PRESETS = {
'Accumulator (start here)': { tool: 'sim', A: `// A 4-bit accumulator with an enable and an asynchronous reset.
module top(input clk, input rst, input en, input [3:0] d,
           output reg [3:0] q, output full);
  always @(posedge clk or posedge rst)
    if (rst)     q <= 4'd0;
    else if (en) q <= q + d;
  assign full = &q;
endmodule`, stim: `# Stimulus: set inputs, step the clock, check outputs.
reset 2
set en=1 d=3
step 3
expect q=9
step
expect q=12 full=0
set d=3
step
expect q=15 full=1
random 40`, sdc: `create_clock -name clk -period 2.0 [get_ports clk]
set_input_delay 0.3 [all_inputs]
set_output_delay 0.3 [all_outputs]
set_clock_uncertainty 0.1` },
'FIFO, 4 entries': { tool: 'sim', A: `// Synchronous FIFO: extra pointer bit tells full from empty.
module top(input clk, input rst_n, input push, input pop,
           input [7:0] din, output [7:0] dout, output full, output empty);
  reg [7:0] mem [0:3];
  reg [2:0] wp, rp;
  assign full  = (wp[1:0] == rp[1:0]) && (wp[2] != rp[2]);
  assign empty = (wp == rp);
  assign dout  = mem[rp[1:0]];
  always @(posedge clk)
    if (!rst_n) begin wp <= 0; rp <= 0; end
    else begin
      if (push && !full) begin mem[wp[1:0]] <= din; wp <= wp + 1'b1; end
      if (pop && !empty) rp <= rp + 1'b1;
    end
endmodule`, stim: `reset rst_n 2
expect empty=1 full=0
show wp rp
set push=1 din=0x11
step
set din=0x22
step
set din=0x33
step
set din=0x44
step
expect full=1
set push=0 pop=1
expect dout=0x11
step
expect dout=0x22
repeat 3 {
  step
}
expect empty=1
random 60`, sdc: `create_clock -period 2.0 [get_ports clk]
set_input_delay 0.2 [all_inputs]
set_output_delay 0.2 [all_outputs]` },
'8-bit ALU (combinational)': { tool: 'atpg', A: `module top(input [7:0] a, b, input [1:0] op,
           output reg [7:0] y, output zero);
  always @*
    case (op)
      2'd0: y = a + b;
      2'd1: y = a - b;
      2'd2: y = a & b;
      default: y = a ^ b;
    endcase
  assign zero = (y == 8'd0);
endmodule`, stim: `set a=5 b=3 op=0
expect y=8 zero=0
set op=1
expect y=2
set a=3
expect y=0 zero=1
set op=2 a=0xf0 b=0x3c
expect y=0x30
random 100`, sdc: `set_input_delay 0.5 [all_inputs]
set_output_delay 0.5 [all_outputs]
create_clock -period 2.5 -name vclk` },
'Pipelining a multiplier chain': { tool: 'sta', A: `// y = a * b * c. The register p splits the two multipliers into two
// pipeline stages. In Timing, compare with the one-stage version:
//   replace the always block with   always @(posedge clk) y <= a * b * c;
module top(input clk, input [5:0] a, b, c, output reg [17:0] y);
  reg [11:0] p;
  reg [5:0]  c1;
  always @(posedge clk) begin
    p  <= a * b;        // stage 1
    c1 <= c;
    y  <= p * c1;       // stage 2
  end
endmodule`, stim: `set a=3 b=5 c=7
step 2
expect y=105
set a=63 b=63 c=63
step 2
expect y=250047
random 40`, sdc: `create_clock -period 3.0 [get_ports clk]
set_input_delay 0.2 [all_inputs]
set_output_delay 0.2 [all_outputs]` },
'Round-robin arbiter, 4 requesters': { tool: 'sim', A: `module top(input clk, input rst, input [3:0] req, output [3:0] gnt);
  reg [1:0] last;
  wire [7:0] dbl = {req, req} >> (last + 2'd1);
  wire [3:0] rot = dbl[3:0];
  wire [3:0] pick = rot & (~rot + 1'b1);           // lowest set bit
  wire [7:0] back = {pick, pick} << (last + 2'd1);
  assign gnt = back[7:4];
  always @(posedge clk)
    if (rst) last <= 2'd3;
    else if (|req) last <= gnt[3] ? 2'd3 : gnt[2] ? 2'd2 : gnt[1] ? 2'd1 : 2'd0;
endmodule`, stim: `reset 1
set req=0b1111
expect gnt=0b0001
step
expect gnt=0b0010
step
expect gnt=0b0100
step
expect gnt=0b1000
step
expect gnt=0b0001
set req=0b1010
expect gnt=0b0010
step
expect gnt=0b1000
step
expect gnt=0b0010
random 60`, sdc: `create_clock -period 1.0 [get_ports clk]` },
'Bus handshake FSM (FSM viewer)': { tool: 'fsm', A: `// A request/grant controller with deliberate faults for the FSM viewer to find:
// RETRY and HOLD pass control to each other but nothing enters them (unreachable),
// ERROR never leaves (dead end), and SPARE is declared but never used.
module top(input clk, input rst, input req, input gnt, input done, input err,
           output busy, output fault);
  localparam [2:0] IDLE = 3'd0, ASK = 3'd1, XFER = 3'd2, ERROR = 3'd3, RETRY = 3'd4, HOLD = 3'd5, SPARE = 3'd6;
  reg [2:0] st;
  always @(posedge clk)
    if (rst) st <= IDLE;
    else case (st)
      IDLE:  if (req) st <= ASK;
      ASK:   if (gnt) st <= XFER;
      XFER:  if (err) st <= ERROR; else if (done) st <= IDLE;
      ERROR: st <= ERROR;
      RETRY: if (gnt) st <= ASK; else st <= HOLD;
      HOLD:  st <= RETRY;
      default: st <= IDLE;
    endcase
  assign busy = st == ASK || st == XFER;
  assign fault = st == ERROR;
endmodule`, stim: `reset 1
set req=1 gnt=0 done=0 err=0
step
expect busy=1 fault=0
set gnt=1
step
expect busy=1
set done=1 gnt=0
step
expect busy=0 fault=0
set done=0
step
set gnt=1
step
expect busy=1
set err=1 gnt=0
step
expect fault=1 busy=0
set err=0 req=0
step 3
expect fault=1
random 20`, sdc: `create_clock -name clk -period 2.0 [get_ports clk]` },
'Hierarchy: adder from full adders (schematic)': { tool: 'schem', A: `// Open the schematic, then double-click u1 to see inside a full adder;
// click any block to find the line it came from.
module fa(input a, b, ci, output s, co);
  assign s  = a ^ b ^ ci;
  assign co = (a & b) | (ci & (a ^ b));
endmodule
module top(input [1:0] a, b, input ci, output [1:0] s, output co);
  wire c1;
  fa u0(.a(a[0]), .b(b[0]), .ci(ci), .s(s[0]), .co(c1));
  fa u1(.a(a[1]), .b(b[1]), .ci(c1), .s(s[1]), .co(co));
endmodule`, stim: `set a=1 b=1 ci=1
expect s=3 co=0
set a=2 b=1 ci=0
expect s=3 co=0
set a=3 b=1 ci=0
expect s=0 co=1
random 20`, sdc: `set_input_delay 0.2 [all_inputs]
set_output_delay 0.2 [all_outputs]` },
'Mod-10 counter with an assertion': { tool: 'prove', A: `// "Prove" checks every input sequence for N cycles after reset.
module top(input clk, rst, en, output reg [3:0] q);
  always @(posedge clk)
    if (rst) q <= 0;
    else if (en) q <= (q == 9) ? 4'd0 : q + 1'b1;
\`ifdef FORMAL
  always @(posedge clk) if (!rst) assert (q <= 9);
\`endif
endmodule`, stim: `reset 1
set en=1
repeat 12 {
  step
}
expect q=2`, sdc: `create_clock -period 1.0 [get_ports clk]` },
'Equivalence: two adders': { tool: 'equiv', A: `module top(input [7:0] a, b, output [8:0] s);
  assign s = a + b;
endmodule`, B: `// a ripple-carry adder written bit by bit
module top(input [7:0] a, b, output [8:0] s);
  wire [8:0] c;
  assign c[0] = 1'b0;
  genvar i;
  for (i = 0; i < 8; i = i + 1) begin : fa
    assign s[i]   = a[i] ^ b[i] ^ c[i];
    assign c[i+1] = (a[i] & b[i]) | (c[i] & (a[i] ^ b[i]));
  end
  assign s[8] = c[8];
endmodule`, stim: `set a=200 b=100
expect s=300
random 50`, sdc: `set_input_delay 0 [all_inputs]
create_clock -period 2.0 -name vclk` },
'Redundant logic (ATPG finds it)': { tool: 'atpg', A: `// y = a&b | a&~b&c | a&b&c simplifies to a&(b|c); the extra term
// hides a fault no test can detect. ATPG proves it redundant.
module top(input a, b, c, d, output y, output z);
  wire t1 = a & b;
  wire t2 = a & ~b & c;
  wire t3 = t1 & c;
  assign y = t1 | t2 | t3;
  assign z = (a ^ d) & (b | ~d);
endmodule`, stim: `set a=1 b=0 c=1 d=0
expect y=1
random 16`, sdc: `create_clock -period 1.0 -name vclk` },
};
const WB_SPICE = {
'CMOS inverter: switching': `* CMOS inverter driving 20 fF. Level-1 models (about a 150 nm process).
.model nm nmos level=1 vto=0.45 kp=270u lambda=0.1
.model pm pmos level=1 vto=-0.45 kp=90u lambda=0.1
vdd vdd 0 1.8
vin in 0 pulse(0 1.8 0.2n 50p 50p 1n 2n)
m1 out in 0 0 nm w=1u l=0.15u
m2 out in vdd vdd pm w=3u l=0.15u
cl out 0 20f
.tran 2p 4n
.end`,
'CMOS inverter: transfer curve (DC)': `* Sweep the input; the switching point moves with the P/N width ratio.
.model nm nmos level=1 vto=0.45 kp=270u lambda=0.1
.model pm pmos level=1 vto=-0.45 kp=90u lambda=0.1
vdd vdd 0 1.8
vin in 0 0
m1 out in 0 0 nm w=1u l=0.15u
m2 out in vdd vdd pm w=3u l=0.15u
.dc vin 0 1.8 0.01
.end`,
'RC low-pass: frequency response (AC)': `* Corner frequency 1/(2 pi R C) = 159 kHz
v1 in 0 dc 0 ac 1
r1 in out 1k
c1 out 0 1n
.ac dec 20 1k 100meg
.end`,
'3-stage ring oscillator': `* Three inverters in a ring: period = 2 x 3 x stage delay
.model nm nmos level=1 vto=0.45 kp=270u lambda=0.1
.model pm pmos level=1 vto=-0.45 kp=90u lambda=0.1
vdd vdd 0 1.8
.subckt inv a y vdd
m1 y a 0 0 nm w=1u l=0.15u
m2 y a vdd vdd pm w=3u l=0.15u
c1 y 0 10f
.ends
x1 n1 n2 vdd inv
x2 n2 n3 vdd inv
x3 n3 n1 vdd inv
.ic v(n1)=0 v(n2)=1.8 v(n3)=0
.tran 5p 3n uic
.end`,
'2-input NAND: worst-case fall': `* Both NMOS in series: the bottom input switching last is slower.
.model nm nmos level=1 vto=0.45 kp=270u lambda=0.1
.model pm pmos level=1 vto=-0.45 kp=90u lambda=0.1
vdd vdd 0 1.8
va a 0 1.8
vb b 0 pulse(0 1.8 0.2n 50p 50p 1n 2n)
m1 y a mid 0 nm w=2u l=0.15u
m2 mid b 0 0 nm w=2u l=0.15u
m3 y a vdd vdd pm w=3u l=0.15u
m4 y b vdd vdd pm w=3u l=0.15u
cl y 0 20f
.tran 2p 4n
.end`,
};
