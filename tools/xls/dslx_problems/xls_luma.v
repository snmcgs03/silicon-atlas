module xls_luma(
  input wire [23:0] p,
  output wire [7:0] out
);
  // lint_off MULTIPLY
  function automatic [14:0] umul15b_8b_x_7b (input reg [7:0] lhs, input reg [6:0] rhs);
    begin
      umul15b_8b_x_7b = lhs * rhs;
    end
  endfunction
  // lint_on MULTIPLY
  // lint_off MULTIPLY
  function automatic [12:0] umul13b_8b_x_5b (input reg [7:0] lhs, input reg [4:0] rhs);
    begin
      umul13b_8b_x_5b = lhs * rhs;
    end
  endfunction
  // lint_on MULTIPLY
  wire [7:0] p_r;
  wire [14:0] umul_90;
  wire umul_37_TrailingBits_;
  wire [7:0] p_g;
  wire [14:0] umul_37_NarrowedMult_;
  wire [7:0] p_b;
  wire [14:0] add_99;
  wire [12:0] umul_102;
  wire [15:0] add_105;
  assign p_r = p[23:16];
  assign umul_90 = umul15b_8b_x_7b(p_r, 7'h4d);
  assign umul_37_TrailingBits_ = 1'h0;
  assign p_g = p[15:8];
  assign umul_37_NarrowedMult_ = umul15b_8b_x_7b(p_g, 7'h4b);
  assign p_b = p[7:0];
  assign add_99 = {umul_37_TrailingBits_, umul_90[14:1]} + umul_37_NarrowedMult_;
  assign umul_102 = umul13b_8b_x_5b(p_b, 5'h1d);
  assign add_105 = {add_99, umul_90[0]} + {3'h0, umul_102};
  assign out = add_105[15:8];
endmodule
