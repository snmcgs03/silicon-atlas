module xls_parity32(
  input wire [31:0] x,
  output wire out
);
  assign out = ^x;
endmodule
