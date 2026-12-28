module xls_max3(
  input wire [7:0] a,
  input wire [7:0] b,
  input wire [7:0] c,
  output wire [7:0] out
);
  wire [7:0] m;
  assign m = a > b ? a : b;
  assign out = m > c ? m : c;
endmodule
