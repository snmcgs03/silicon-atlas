// bad.sv with every lint finding fixed (Volume 32, Silicon Atlas). verilator --lint-only -Wall good.sv is silent.
module good (
  input  logic       clk, rst_n,
  input  logic [7:0] a, b,
  input  logic [1:0] sel,
  output logic [7:0] y,
  output logic [3:0] cnt,
  output logic       flag
);
  logic [8:0] t;                       // wide enough for the sum
  always_comb begin
    unique case (sel)
      2'd0:    y = a;
      2'd1:    y = b;
      2'd2:    y = a & b;
      default: y = a | b;              // every value covered: no latch
    endcase
  end
  assign t = {1'b0, a} + {1'b0, b};
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) cnt <= 4'd0;           // non-blocking in sequential logic
    else        cnt <= cnt + 4'd1;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) flag <= 1'b0;          // the same reset as its neighbours
    else        flag <= ^t;            // every bit of t used
endmodule
