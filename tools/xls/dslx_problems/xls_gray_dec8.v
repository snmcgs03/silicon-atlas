module xls_gray_dec8(
  input wire [7:0] g,
  output wire [7:0] out
);
  assign out = g ^ {1'h0, g[7:1]} ^ {2'h0, g[7:2]} ^ {3'h0, g[7:3]} ^ {4'h0, g[7:4]} ^ {5'h00, g[7:5]} ^ {6'h00, g[7:6]} ^ {7'h00, g[7]};
endmodule
