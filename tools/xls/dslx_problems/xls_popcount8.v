module xls_popcount8(
  input wire [7:0] x,
  output wire [3:0] out
);
  wire [1:0] add_272;
  wire [1:0] add_273;
  wire [1:0] add_274;
  wire [1:0] add_275;
  wire [2:0] add_280;
  wire [2:0] add_281;
  wire [3:0] add_286;
  assign add_272 = {1'h0, x[0]} + {1'h0, x[1]};
  assign add_273 = {1'h0, x[2]} + {1'h0, x[3]};
  assign add_274 = {1'h0, x[4]} + {1'h0, x[5]};
  assign add_275 = {1'h0, x[6]} + {1'h0, x[7]};
  assign add_280 = {1'h0, add_272} + {1'h0, add_273};
  assign add_281 = {1'h0, add_274} + {1'h0, add_275};
  assign add_286 = {1'h0, add_280} + {1'h0, add_281};
  assign out = add_286;
endmodule
