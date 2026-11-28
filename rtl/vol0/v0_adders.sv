`timescale 1ns/1ps
// v0_adders.sv : Volume 0, chapter "Adders and multipliers".
// Three adders with the same interface, so the testbench and the synthesis script treat them alike:
//   v0_rca  ripple carry        : W full adders in a chain.          Depth ~ 2W gates,  area ~ 5W gates
//   v0_cla  carry lookahead     : 4-bit groups, group P/G, ripple between groups
//   v0_ks   Kogge-Stone prefix  : log2(W) levels of (G,P) combine.   Depth ~ 2log2(W), area ~ W log2(W)
// All three: s = a + b + cin, cout = carry out of bit W-1.

// ---------------------------------------------------------------- full adder
module v0_fa (input logic a, b, ci, output logic s, co);
  assign s  = a ^ b ^ ci;                 // sum: odd number of ones
  assign co = (a & b) | (ci & (a ^ b));   // carry: generate, or propagate an incoming carry
endmodule

// ---------------------------------------------------------------- ripple carry
module v0_rca #(parameter int W = 32) (
  input logic [W-1:0] a, b, input logic cin, output logic [W-1:0] s, output logic cout);
  logic [W:0] c;
  assign c[0] = cin;
  for (genvar i = 0; i < W; i++) begin : g_fa
    v0_fa fa (.a(a[i]), .b(b[i]), .ci(c[i]), .s(s[i]), .co(c[i+1]));
  end
  assign cout = c[W];
endmodule

// ---------------------------------------------------------------- carry lookahead (4-bit groups)
module v0_cla #(parameter int W = 32) (
  input logic [W-1:0] a, b, input logic cin, output logic [W-1:0] s, output logic cout);
  localparam int NG = W / 4;              // W must be a multiple of 4
  logic [W-1:0] g, p;                     // bit generate and propagate
  logic [W:0]   c;
  assign g = a & b;
  assign p = a ^ b;
  assign c[0] = cin;
  for (genvar k = 0; k < NG; k++) begin : g_grp
    localparam int B = 4 * k;
    // inside a group every carry is a two-level AND-OR of g, p and the group's carry in
    assign c[B+1] = g[B]   | (p[B]   & c[B]);
    assign c[B+2] = g[B+1] | (p[B+1] & g[B])   | (p[B+1] & p[B]   & c[B]);
    assign c[B+3] = g[B+2] | (p[B+2] & g[B+1]) | (p[B+2] & p[B+1] & g[B]) | (p[B+2] & p[B+1] & p[B] & c[B]);
    assign c[B+4] = g[B+3] | (p[B+3] & g[B+2]) | (p[B+3] & p[B+2] & g[B+1]) | (p[B+3] & p[B+2] & p[B+1] & g[B])
                  | (p[B+3] & p[B+2] & p[B+1] & p[B] & c[B]);
  end
  assign s = p ^ c[W-1:0];
  assign cout = c[W];
endmodule

// ---------------------------------------------------------------- Kogge-Stone parallel prefix
// Level l combines each position i with position i - 2^l:  (G,P)_i = (G_i | P_i & G_j, P_i & P_j).
// After log2(W) levels, G_i is the carry out of bit i (cin is folded in as bit -1's generate).
module v0_ks #(parameter int W = 32) (
  input logic [W-1:0] a, b, input logic cin, output logic [W-1:0] s, output logic cout);
  localparam int L = $clog2(W);
  logic [L:0][W-1:0] G;
  /* verilator lint_off UNUSEDSIGNAL */
  logic [L:0][W-1:0] P;                    // the last level's P is computed but not needed
  /* verilator lint_on UNUSEDSIGNAL */
  logic [W-1:0] p0;
  assign p0 = a ^ b;
  assign G[0] = (a & b) | {{(W-1){1'b0}}, p0[0] & cin};   // fold cin into position 0
  assign P[0] = p0;
  for (genvar l = 0; l < L; l++) begin : g_lvl
    localparam int D = 1 << l;
    for (genvar i = 0; i < W; i++) begin : g_bit
      if (i >= D) begin : g_comb
        assign G[l+1][i] = G[l][i] | (P[l][i] & G[l][i-D]);
        assign P[l+1][i] = P[l][i] & P[l][i-D];
      end else begin : g_pass
        assign G[l+1][i] = G[l][i];
        assign P[l+1][i] = P[l][i];
      end
    end
  end
  // carry into bit i = G[L][i-1] (bit 0 receives cin)
  assign s = p0 ^ {G[L][W-2:0], cin};
  assign cout = G[L][W-1];
endmodule
