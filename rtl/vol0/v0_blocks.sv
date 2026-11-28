`timescale 1ns/1ps
// v0_blocks.sv : Volume 0 combinational and sequential building blocks, one module each.
//   v0_prio     priority encoder (lowest set bit wins) with a valid flag
//   v0_barrel   barrel shifter: shift left / logical right / arithmetic right in log2(W) mux levels
//   v0_lfsr     Fibonacci LFSR, maximal length for W = 16 (taps 16,15,13,4)
//   v0_seqdet   Moore FSM: output 1 for one clock after the input sequence 1011 (overlapping)
//   v0_secded   Hamming SECDED (13,8): encode, then correct 1 flipped bit, detect 2
//   v0_rr_arb   round-robin arbiter, N requesters, one grant per clock, fair

// ---------------------------------------------------------------- priority encoder
module v0_prio #(parameter int N = 8) (
  input logic [N-1:0] req, output logic [$clog2(N)-1:0] idx, output logic valid);
  always_comb begin
    idx = '0; valid = 1'b0;
    for (int i = N - 1; i >= 0; i--)                // scan high to low: the last hit (lowest i) wins
      if (req[i]) begin idx = $clog2(N)'(i); valid = 1'b1; end
  end
endmodule

// ---------------------------------------------------------------- barrel shifter
module v0_barrel #(parameter int W = 32) (
  input logic [W-1:0] x, input logic [$clog2(W)-1:0] sh, input logic right, arith,
  output logic [W-1:0] y);
  localparam int L = $clog2(W);
  logic [L:0][W-1:0] st;
  logic [W-1:0] xr, yr;
  logic fill;
  // a right shift is a left shift of the bit-reversed word: one shifter, two reversals
  always_comb for (int i = 0; i < W; i++) xr[i] = x[W-1-i];
  assign fill = right & arith & x[W-1];
  assign st[0] = right ? xr : x;
  for (genvar l = 0; l < L; l++) begin : g_lvl
    localparam int D = 1 << l;                      // level l shifts by 2^l when sh[l] is set
    assign st[l+1] = sh[l] ? {st[l][W-1-D:0], {D{fill}}} : st[l];
  end
  always_comb for (int i = 0; i < W; i++) yr[i] = st[L][W-1-i];
  assign y = right ? yr : st[L];
endmodule

// ---------------------------------------------------------------- LFSR
module v0_lfsr (input logic clk, rst_n, en, output logic [15:0] q);
  wire fb = q[15] ^ q[14] ^ q[12] ^ q[3];          // x^16 + x^15 + x^13 + x^4 + 1
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) q <= 16'h0001;                      // any non-zero seed; all-zero is a lock-up state
    else if (en) q <= {q[14:0], fb};
endmodule

// ---------------------------------------------------------------- Moore sequence detector (1011)
module v0_seqdet (input logic clk, rst_n, x, output logic y);
  typedef enum logic [2:0] {S0, S1, S10, S101, S1011} st_t;   // state = longest suffix that is a prefix
  st_t s, n;
  always_comb begin
    unique case (s)
      S0:    n = x ? S1    : S0;
      S1:    n = x ? S1    : S10;
      S10:   n = x ? S101  : S0;
      S101:  n = x ? S1011 : S10;
      S1011: n = x ? S1    : S10;                   // overlap: "1011" ends in "1", then "10"
      default: n = S0;
    endcase
  end
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) s <= S0; else s <= n;
  assign y = (s == S1011);                          // Moore: output depends on the state only
endmodule

// ---------------------------------------------------------------- Hamming SECDED (13,8)
// Codeword positions 1..12: parity at 1,2,4,8, data at 3,5,6,7,9,10,11,12; bit 0 = overall parity.
module v0_secded_enc (input logic [7:0] d, output logic [12:0] c);
  logic [12:1] h;
  always_comb begin
    h = '0;
    {h[12], h[11], h[10], h[9], h[7], h[6], h[5], h[3]} = d;
    h[1] = h[3] ^ h[5] ^ h[7] ^ h[9] ^ h[11];
    h[2] = h[3] ^ h[6] ^ h[7] ^ h[10] ^ h[11];
    h[4] = h[5] ^ h[6] ^ h[7] ^ h[12];
    h[8] = h[9] ^ h[10] ^ h[11] ^ h[12];
    c = {h, ^h};
  end
endmodule

module v0_secded_dec (input logic [12:0] c, output logic [7:0] d, output logic corrected, double_err);
  logic [12:1] h;
  logic [3:0] syn;
  logic par;
  always_comb begin
    h = c[12:1];
    syn[0] = h[1] ^ h[3] ^ h[5] ^ h[7] ^ h[9] ^ h[11];
    syn[1] = h[2] ^ h[3] ^ h[6] ^ h[7] ^ h[10] ^ h[11];
    syn[2] = h[4] ^ h[5] ^ h[6] ^ h[7] ^ h[12];
    syn[3] = h[8] ^ h[9] ^ h[10] ^ h[11] ^ h[12];
    par = ^c;                                       // 0 if an even number of bits flipped
    corrected = 1'b0; double_err = 1'b0;
    if (syn != 0 && par) begin                      // one error at position syn: flip it back
      if (syn <= 4'd12) h[syn] = ~h[syn];
      corrected = 1'b1;
    end else if (syn == 0 && par) corrected = 1'b1; // the overall parity bit itself flipped
    else if (syn != 0) double_err = 1'b1;           // syndrome set but parity even: two errors
    d = {h[12], h[11], h[10], h[9], h[7], h[6], h[5], h[3]};
  end
endmodule

// ---------------------------------------------------------------- round-robin arbiter
module v0_rr_arb #(parameter int N = 4) (
  input logic clk, rst_n, input logic [N-1:0] req, output logic [N-1:0] gnt);
  logic [N-1:0] last;                               // one-hot: who was granted last
  always_comb begin
    gnt = '0;
    // search starting just after the last winner, wrapping around
    for (int k = 1; k <= N; k++) begin
      logic [$clog2(N)-1:0] i;
      i = '0;
      for (int j = 0; j < N; j++) if (last[j]) i = $clog2(N)'((j + k) % N);
      if (gnt == 0 && req[i]) gnt[i] = 1'b1;
    end
  end
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) last <= N'(1) << (N - 1);           // so requester 0 has priority first
    else if (gnt != 0) last <= gnt;
`ifdef FORMAL
  logic past_valid = 1'b0; always @(posedge clk) past_valid <= 1'b1;
  always @(posedge clk) if (past_valid && rst_n) assert (last != '0 && (last & (last - 1'b1)) == '0);   // state invariant
`endif
endmodule
