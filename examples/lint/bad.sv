// Classic RTL mistakes, for the lint chapter of Volume 32 (Silicon Atlas).
// Run: verilator --lint-only -Wall bad.sv
module bad (
  input  logic       clk, rst_n,
  input  logic [7:0] a, b,
  input  logic [1:0] sel,
  output logic [7:0] y,
  output logic [3:0] cnt,
  output logic       flag
);
  logic [7:0] t;
  logic       spare;        // declared, never used
  logic       ghost;        // read, never driven
  // 1. incomplete case in combinational logic: a latch for y
  always_comb begin
    case (sel)
      2'd0: y = a;
      2'd1: y = b;
      2'd2: y = a & b;
    endcase
  end
  // 2. width mismatch: 9-bit sum into 8 bits
  assign t = a + b + 8'd1 + {1'b0, a[7:1]} + 9'd0;
  // 3. blocking assignment in sequential logic
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) cnt = 4'd0;
    else        cnt = cnt + 1'b1;
  // 4. a flop with no reset next to flops with reset (flagged by reset-checking tools, not by this lint)
  always_ff @(posedge clk) flag <= t[0] ^ ghost;
  // 5. spare is never used; 6. ghost is never driven
endmodule
