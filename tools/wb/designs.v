module acc(input clk, input rst, input en, input [3:0] d, output reg [3:0] q, output y);
  always @(posedge clk or posedge rst) if (rst) q <= 0; else if (en) q <= q + d;
  assign y = &q;
endmodule
module alu8(input [7:0] a, b, input [1:0] op, output reg [7:0] y, output z);
  always @* case (op) 2'd0: y = a + b; 2'd1: y = a - b; 2'd2: y = a & b; default: y = a ^ b; endcase
  assign z = (y == 0);
endmodule
module fifo4(input clk, input rst_n, input push, input pop, input [7:0] din, output [7:0] dout, output full, output empty);
  reg [7:0] mem [0:3]; reg [2:0] wp, rp;
  assign full = (wp[1:0] == rp[1:0]) && (wp[2] != rp[2]); assign empty = (wp == rp); assign dout = mem[rp[1:0]];
  always @(posedge clk) begin
    if (!rst_n) begin wp <= 0; rp <= 0; end
    else begin if (push && !full) begin mem[wp[1:0]] <= din; wp <= wp + 1; end
               if (pop && !empty) rp <= rp + 1; end
  end
endmodule
