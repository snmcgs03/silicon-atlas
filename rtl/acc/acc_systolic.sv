// acc_systolic.sv : an output-stationary systolic array for INT8 matrix multiply (Volume 8).
//   C[N x N] = A[N x K] * B[K x N], 8-bit signed inputs, 32-bit accumulators, one MAC per PE per clock.
//   Row i of A enters PE (i, 0) from the left, delayed by i clocks; column j of B enters PE (0, j) from the top,
//   delayed by j clocks (the "skew"). Each PE multiplies the pair passing through it, adds to its own
//   accumulator, and passes A right and B down. After K + 2(N - 1) clocks every PE holds one element of C.
//   This is the structure of Google's TPU matrix unit (256 x 256 there, weight-stationary), scaled to N x N.
module acc_pe (input logic clk, rst_n, clear, en, input logic signed [7:0] a_in, b_in,
               output logic signed [7:0] a_out, b_out, output logic signed [31:0] acc);
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin a_out <= '0; b_out <= '0; acc <= '0; end
    else begin
      a_out <= a_in; b_out <= b_in;
      if (clear) acc <= '0;
      else if (en) acc <= acc + 32'(a_in * b_in);
    end
endmodule

module acc_systolic #(parameter int N = 4) (
  input  logic clk, rst_n,
  input  logic clear,                               // zero every accumulator (start of a new tile)
  input  logic en,                                  // a column of A and a row of B are on the inputs this clock
  input  logic signed [N-1:0][7:0] a_col,           // A[0..N-1][k]
  input  logic signed [N-1:0][7:0] b_row,           // B[k][0..N-1]
  output logic signed [N-1:0][N-1:0][31:0] c);      // c[i][j]
  // input skew: row i (column j) delayed by i (j) clocks; the enable travels with the data
  logic signed [N-1:0][7:0] a_sk, b_sk;
  logic [N-1:0] ea, eb;
  for (genvar i = 0; i < N; i++) begin : g_skew
    logic signed [i:0][7:0] da, db;
    logic [i:0] dea;
    always_ff @(posedge clk or negedge rst_n)
      if (!rst_n) begin da <= '0; db <= '0; dea <= '0; end
      else begin
        da[0] <= a_col[i]; db[0] <= b_row[i]; dea[0] <= en;
        for (int k = 1; k <= i; k++) begin da[k] <= da[k-1]; db[k] <= db[k-1]; dea[k] <= dea[k-1]; end
      end
    assign a_sk[i] = da[i]; assign b_sk[i] = db[i]; assign ea[i] = dea[i]; assign eb[i] = dea[i];
  end
  // the PE grid
  logic signed [N-1:0][N:0][7:0] ah;                // horizontal A wires
  logic signed [N:0][N-1:0][7:0] bv;                // vertical B wires
  for (genvar i = 0; i < N; i++) begin : g_row
    assign ah[i][0] = a_sk[i];
    for (genvar j = 0; j < N; j++) begin : g_col
      // the enable travels with A: PE (i, j) sees row i's data j clocks after PE (i, 0)
      logic e_in, e_out;
      if (j == 0) begin : g_e0 assign e_in = ea[i]; end
      else begin : g_e assign e_in = g_row[i].g_col[j-1].e_out; end
      always_ff @(posedge clk or negedge rst_n) if (!rst_n) e_out <= 1'b0; else e_out <= e_in;
      if (i == 0) begin : g_top assign bv[0][j] = b_sk[j]; end
      acc_pe pe (.clk, .rst_n, .clear, .en(e_in), .a_in(ah[i][j]), .b_in(bv[i][j]),
                 .a_out(ah[i][j+1]), .b_out(bv[i+1][j]), .acc(c[i][j]));
    end
  end
  wire unused = ^eb;
endmodule
