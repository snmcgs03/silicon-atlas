module xls_sat_add8(
  input wire [7:0] a,
  input wire [7:0] b,
  output wire [7:0] out
);
  wire [8:0] s;
  assign s = {1'h0, a} + {1'h0, b};
  assign out = s[8] ? 8'hff : s[7:0];
endmodule
