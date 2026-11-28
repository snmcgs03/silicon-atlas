// fpu_round.sv : round an exact (or sticky-extended) result to single or double precision.
// Input: value = sig * 2^e, plus 'sticky' meaning "and something nonzero below bit 0".
// sig must be nonzero. Handles normal, subnormal, overflow; all five rounding modes;
// flags NX, UF (tininess detected after rounding, as RISC-V specifies) and OF.
module fpu_round #(parameter int W = 116) (
  input  logic                s,
  input  logic signed [15:0]  e,
  input  logic [W-1:0]        sig,
  input  logic                sticky,
  input  logic                fmt,       // 0 = single, 1 = double
  input  logic [2:0]          rm,
  output logic [63:0]         res,       // single results are NaN-boxed
  output logic [4:0]          flags      // NV DZ OF UF NX
);
  `include "fpu_defs.svh"
  logic [7:0]  lz;
  logic [W-1:0] n;                        // sig normalised: leading one at bit W-1
  logic signed [15:0] em, emin, emax, bias;
  logic [7:0]  p;                         // precision including the hidden bit
  logic [15:0] shamt;
  logic [2*W-1:0] y;
  logic [W-1:0] mant;
  logic        rb, st, lsb, inc, tiny, ovf, inc_full, carry_full;
  logic [63:0] packed0, packed1;
  logic [11:0] ef;                        // biased exponent field
  always_comb begin
    lz = 8'd0;
    for (int i = 0; i < W; i++) if (sig[i]) lz = 8'(W - 1 - i);
    n    = sig << lz;
    em   = e + 16'(W - 1) - $signed({8'b0, lz});    // value = 1.xxx * 2^em
    p    = fmt ? 8'd53 : 8'd24;
    emin = fmt ? -16'sd1022 : -16'sd126;
    emax = fmt ?  16'sd1023 :  16'sd127;
    bias = fmt ?  16'sd1023 :  16'sd127;

    // keep p bits (fewer if subnormal); the rest becomes round bit + sticky
    shamt = 16'(W) - {8'b0, p} + ((em < emin) ? 16'(emin - em) : 16'd0);
    if (shamt > 16'(W + 1)) shamt = 16'(W + 1);          // further shifts would lose the sticky bits
    y    = {n, {W{1'b0}}} >> shamt;
    mant = y[2*W-1:W];
    rb   = y[W-1];
    st   = (|y[W-2:0]) | sticky;
    lsb  = mant[0];
    case (rm)
      RM_RNE:  inc = rb & (st | lsb);
      RM_RTZ:  inc = 1'b0;
      RM_RDN:  inc = s & (rb | st);
      RM_RUP:  inc = !s & (rb | st);
      default: inc = rb;                                // RMM
    endcase

    // Tininess after rounding: tiny unless rounding to p bits with unbounded exponent
    // would carry the value up to the smallest normal number.
    begin : full_precision
      logic [2*W-1:0] yf; logic [W-1:0] mf; logic rbf, stf;
      yf  = {n, {W{1'b0}}} >> (16'(W) - {8'b0, p});
      mf  = yf[2*W-1:W]; rbf = yf[W-1]; stf = (|yf[W-2:0]) | sticky;
      case (rm)
        RM_RNE:  inc_full = rbf & (stf | mf[0]);
        RM_RTZ:  inc_full = 1'b0;
        RM_RDN:  inc_full = s & (rbf | stf);
        RM_RUP:  inc_full = !s & (rbf | stf);
        default: inc_full = rbf;
      endcase
      carry_full = inc_full && (mf == ({W{1'b1}} >> (W - p)));   // all p bits ones
    end
    tiny = (em < emin) && !((em == emin - 16'sd1) && carry_full);

    // pack {exponent field, fraction} and add the increment: a carry out of the fraction
    // moves into the exponent, which also turns a rounded-up subnormal into the smallest normal
    ef = (em < emin) ? 12'd0 : 12'(em + bias);
    if (fmt) packed0 = {1'b0, ef[10:0], mant[51:0]};
    else     packed0 = {33'b0, ef[7:0], mant[22:0]};
    packed1 = packed0 + {63'b0, inc};
    ovf = (em > emax) || (fmt ? packed1[62:52] == 11'h7FF : packed1[30:23] == 8'hFF);

    flags = 5'b0;
    flags[0] = rb | st;                                  // NX
    if (tiny && (rb | st)) flags[1] = 1'b1;              // UF
    if (ovf) begin
      flags[2] = 1'b1; flags[0] = 1'b1;                  // OF implies NX
      // round to infinity, or to the largest finite number when the mode rounds toward zero
      if (rm == RM_RNE || rm == RM_RMM || (rm == RM_RUP && !s) || (rm == RM_RDN && s))
        packed1 = fmt ? 64'h7FF0_0000_0000_0000 : 64'h7F80_0000;
      else
        packed1 = fmt ? 64'h7FEF_FFFF_FFFF_FFFF : 64'h7F7F_FFFF;
    end
    res = fmt ? {s, packed1[62:0]} : {32'hFFFF_FFFF, s, packed1[30:0]};
  end
endmodule
