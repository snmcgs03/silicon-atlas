module xls_bitrev8(
  input wire [7:0] x,
  output wire [7:0] out
);
  assign out = {x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7]};
endmodule
