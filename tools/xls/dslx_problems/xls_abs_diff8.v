module xls_abs_diff8(
  input wire [7:0] a,
  input wire [7:0] b,
  output wire [7:0] out
);
  wire [7:0] sub_19;
  wire [7:0] sub_20;
  assign sub_19 = b - a;
  assign sub_20 = a - b;
  assign out = a > b ? sub_20 : sub_19;
endmodule
