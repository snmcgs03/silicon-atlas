module xls_clz8(
  input wire [7:0] x,
  output wire [3:0] out
);
  wire bit;
  wire bit__1;
  wire bit__2;
  wire [1:0] lit_2_squeezed;
  wire or_379;
  wire [1:0] lit_3_squeezed;
  wire bit__3;
  wire or_384;
  wire bit__4;
  wire [2:0] lit_4_squeezed;
  wire or_388;
  wire bit__5;
  wire [2:0] lit_5_squeezed;
  wire [2:0] sel_391;
  wire or_392;
  wire bit__6;
  wire [2:0] lit_6_squeezed;
  wire or_396;
  wire [2:0] lit_7_squeezed;
  wire bit__7;
  wire [3:0] n;
  assign bit = x[7];
  assign bit__1 = x[6];
  assign bit__2 = x[5];
  assign lit_2_squeezed = 2'h2;
  assign or_379 = bit | bit__1 | bit__2;
  assign lit_3_squeezed = 2'h3;
  assign bit__3 = x[4];
  assign or_384 = or_379 | bit__3;
  assign bit__4 = x[3];
  assign lit_4_squeezed = 3'h4;
  assign or_388 = or_384 | bit__4;
  assign bit__5 = x[2];
  assign lit_5_squeezed = 3'h5;
  assign sel_391 = or_384 ? {1'h0, or_379 ? (bit | bit__1 ? {1'h0, ~bit} : lit_2_squeezed) : lit_3_squeezed} : lit_4_squeezed;
  assign or_392 = or_388 | bit__5;
  assign bit__6 = x[1];
  assign lit_6_squeezed = 3'h6;
  assign or_396 = or_392 | bit__6;
  assign lit_7_squeezed = 3'h7;
  assign bit__7 = x[0];
  assign n = or_396 | bit__7 ? {1'h0, or_396 ? (or_392 ? (or_388 ? sel_391 : lit_5_squeezed) : lit_6_squeezed) : lit_7_squeezed} : 4'h8;
  assign out = n;
endmodule
