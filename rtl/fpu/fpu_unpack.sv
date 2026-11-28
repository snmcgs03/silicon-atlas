// fpu_unpack.sv : split an IEEE 754 single or double into sign, exponent and a normalised
// 53-bit significand, and classify it. A single arrives NaN-boxed in 64 bits; if the box is
// broken (upper 32 bits not all ones) the value is the canonical NaN, as the ISA requires.
//   finite nonzero values: value = sig * 2^(e - 52), with sig[52] = 1 (subnormals are normalised)
module fpu_unpack (
  input  logic [63:0] x,
  input  logic        fmt,               // 0 = single, 1 = double
  output logic [63:0] raw,               // the value's own bits (single: low 32 bits, upper zero)
  output logic        s, zero, inf, nan, snan, sub,
  output logic signed [15:0] e,
  output logic [52:0] sig
);
  logic [10:0] ex;
  logic [51:0] fr;
  logic        exmax;
  logic [5:0]  lz;
  always_comb begin
    if (!fmt) begin
      raw   = (x[63:32] == 32'hFFFF_FFFF) ? {32'b0, x[31:0]} : 64'h7FC0_0000;
      s     = raw[31];
      ex    = {3'b0, raw[30:23]};
      fr    = {raw[22:0], 29'b0};
      exmax = raw[30:23] == 8'hFF;
    end else begin
      raw   = x;
      s     = raw[63];
      ex    = raw[62:52];
      fr    = raw[51:0];
      exmax = raw[62:52] == 11'h7FF;
    end
    zero = (ex == 0) && (fr == 0);
    sub  = (ex == 0) && (fr != 0);
    inf  = exmax && (fr == 0);
    nan  = exmax && (fr != 0);
    snan = nan && !fr[51];                       // quiet bit = most significant fraction bit
    lz = 6'd0;
    for (int i = 0; i < 52; i++) if (fr[i]) lz = 6'(51 - i);
    if (sub) begin
      sig = {fr, 1'b0} << lz;                    // leading one moved to bit 52
      e   = -(fmt ? 16'sd1023 : 16'sd127) - $signed({10'b0, lz});
    end else begin
      sig = {1'b1, fr};
      e   = $signed({5'b0, ex}) - (fmt ? 16'sd1023 : 16'sd127);
    end
  end
endmodule
