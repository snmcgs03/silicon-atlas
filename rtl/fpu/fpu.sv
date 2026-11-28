// fpu.sv : IEEE 754 floating-point unit for single and double precision (RISC-V F and D).
//
//   start (one clock) latches the operation and operands.
//   Every operation except divide and square root finishes in the next clock (done = 1).
//   FDIV and FSQRT iterate one result bit per clock: 59 and 57 clocks.
//
// Datapath: three unpackers (fpu_unpack), one fused multiply-add path that also performs
// add, subtract and multiply, an iterative divider/square root, conversions, and one shared
// rounder (fpu_round). Special values (NaN, infinity, zero) bypass the rounder.
//
// Operands and FP results are 64-bit register values; singles are NaN-boxed.
// Integer operands/results (conversions, compares, class, moves) are in the low bits:
// 32-bit integers sign-extended to 64, or full 64-bit integers when iw64 = 1.
module fpu (
  input  logic        clk, rst_n,
  input  logic        start,
  input  logic [4:0]  op,
  input  logic        fmt,          // format of the result (F2F: source is the other one)
  input  logic [2:0]  rm,           // a real rounding mode (the core resolves DYN)
  input  logic        iunsigned,    // F2I / I2F: integer is unsigned
  input  logic        iw64,         // F2I / I2F: integer is 64 bits (vector unit)
  input  logic [63:0] a, b, c,      // FP operands, or the integer operand in 'a' for I2F / MVFX
  output logic        busy, done,
  output logic [63:0] result,
  output logic [4:0]  flags         // NV DZ OF UF NX
);
  `include "fpu_defs.svh"
  localparam int W = 116;

  // ---------------- latched operation ----------------
  logic [4:0]  q_op;  logic q_fmt, q_uns, q_w64; logic [2:0] q_rm;
  logic [63:0] q_a, q_b, q_c;
  logic        phase1;                          // the clock after start
  logic        iter;                            // divide / square root in progress
  logic [6:0]  cnt;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin phase1 <= 1'b0; q_op <= F_ADD; end
    else begin
      phase1 <= start;
      if (start) begin
        q_op <= op; q_fmt <= fmt; q_rm <= rm; q_uns <= iunsigned; q_w64 <= iw64;
        q_a <= a; q_b <= b; q_c <= c;
      end
    end

  // ---------------- unpack ----------------
  wire fmt_a = (q_op == F_F2F) ? !q_fmt : q_fmt;          // F2F reads the other format
  logic [63:0] ra, rb, rc;
  logic sa, za, ia_, na, sna, suba, sb, zb, ib, nb, snb, subb, sc, zc, ic, nc, snc, subc;
  logic signed [15:0] ea, eb, ec;
  logic [52:0] ma, mb, mc;
  fpu_unpack ua (.x(q_a), .fmt(fmt_a), .raw(ra), .s(sa), .zero(za), .inf(ia_), .nan(na), .snan(sna), .sub(suba), .e(ea), .sig(ma));
  fpu_unpack ub (.x(q_b), .fmt(q_fmt), .raw(rb), .s(sb), .zero(zb), .inf(ib), .nan(nb), .snan(snb), .sub(subb), .e(eb), .sig(mb));
  fpu_unpack uc (.x(q_c), .fmt(q_fmt), .raw(rc), .s(sc), .zero(zc), .inf(ic), .nan(nc), .snan(snc), .sub(subc), .e(ec), .sig(mc));

  wire [63:0] QNAN = q_fmt ? 64'h7FF8_0000_0000_0000 : 64'hFFFF_FFFF_7FC0_0000;
  function automatic [63:0] box(input logic f, input logic [63:0] r);
    box = f ? r : {32'hFFFF_FFFF, r[31:0]};
  endfunction

  // ---------------- divide / square root iteration ----------------
  // div : q = floor(ma * 2^58 / mb), 59 bits, one bit per clock (restoring division)
  // sqrt: q = floor(sqrt(m' * 2^60)), 57 bits, two radicand bits per clock
  logic [58:0]  dq;
  logic [61:0]  drem;                           // partial remainder
  logic [113:0] rad;                            // remaining radicand bits (sqrt)
  logic         odd_e;
  wire          is_div = q_op == F_DIV;
  wire  [53:0]  ma_sq = (ea[0]) ? {ma, 1'b0} : {1'b0, ma};   // make the exponent even
  wire  [61:0]  sq_rem = {drem[59:0], rad[113:112]};
  wire  [61:0]  sq_trial = {1'b0, dq, 2'b01};
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin iter <= 1'b0; cnt <= 7'd0; end
    else if (phase1 && (q_op == F_DIV || q_op == F_SQRT) && special == 1'b0) begin
      iter <= 1'b1; dq <= '0;
      if (is_div) begin drem <= {9'b0, ma}; cnt <= 7'd59; end
      else        begin drem <= '0; rad <= {ma_sq, 60'b0}; cnt <= 7'd57; end
    end else if (iter) begin
      if (is_div) begin
        if (drem >= {9'b0, mb}) begin dq <= {dq[57:0], 1'b1}; drem <= (drem - {9'b0, mb}) << 1; end
        else                    begin dq <= {dq[57:0], 1'b0}; drem <= drem << 1; end
      end else begin
        if (sq_rem >= sq_trial) begin dq <= {dq[57:0], 1'b1}; drem <= sq_rem - sq_trial; end
        else                    begin dq <= {dq[57:0], 1'b0}; drem <= sq_rem; end
        rad <= rad << 2;
      end
      cnt <= cnt - 7'd1;
      if (cnt == 7'd1) iter <= 1'b0;
    end
  logic iter_q;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) iter_q <= 1'b0;
    else        iter_q <= iter;
  wire div_done = iter_q && !iter;              // the clock after the last iteration

  // ---------------- datapath (combinational, from the latched operation) ----------------
  logic        special;                         // result does not need rounding
  logic [63:0] sres;
  logic [4:0]  sflags;
  logic        r_s, r_st;
  logic signed [15:0] r_e;
  logic [W-1:0] r_sig;
  logic [63:0] rres;
  logic [4:0]  rflags;
  fpu_round #(.W(W)) u_round (.s(r_s), .e(r_e), .sig(r_sig), .sticky(r_st), .fmt(q_fmt), .rm(q_rm), .res(rres), .flags(rflags));

  // fused multiply-add: (-1)^sp * ma*mb * 2^(ea+eb-104)  +  (-1)^sc2 * mc * 2^(ec-52)
  logic        is_fma, use_c, neg_p, neg_c, sp, sc2, prod_zero, c_zero, prod_inf;
  logic [52:0] mb_eff;
  logic signed [15:0] eb_eff, mp, mtop, pos_p, pos_c;
  logic [105:0] prod;
  logic [W-1:0] pw, cw, sum;
  logic        sum_s;
  // integer conversion helpers
  logic [63:0] ival, imag;
  logic [64:0] ir, imax_pos, imax_neg;
  logic        ineg, irb, ist, iinc;
  logic [15:0] ish;
  logic [127:0] iy;
  logic        lt_ab, eq_ab;
  logic [62:0] mag_a, mag_b;

  function automatic [W-1:0] shr_jam(input logic [W-1:0] x, input logic signed [15:0] n);
    logic [W-1:0] m;
    if (n >= W) shr_jam = {{(W-1){1'b0}}, |x};
    else begin
      m = ~({W{1'b1}} << n);
      shr_jam = (x >> n) | {{(W-1){1'b0}}, |(x & m)};
    end
  endfunction

  // FMA-path temporaries (module level with defaults, so synthesis sees no latch)
  logic bnan, bsn, binf, bz, cnan, csn, cinf, cz, cs, zs;
  logic [52:0] mcc;
  logic signed [15:0] ecc;
  always_comb begin
    special = 1'b1; sres = QNAN; sflags = 5'b0;
    {bnan, bsn, binf, bz, cnan, csn, cinf, cz, cs, zs} = '0; mcc = '0; ecc = '0;
    r_s = 1'b0; r_e = '0; r_sig = '0; r_st = 1'b0;
    is_fma = 1'b0; use_c = 1'b0; neg_p = 1'b0; neg_c = 1'b0;
    mb_eff = mb; eb_eff = eb; sp = 1'b0; sc2 = 1'b0; prod_zero = 1'b0; c_zero = 1'b0; prod_inf = 1'b0;
    mp = '0; mtop = '0; pos_p = '0; pos_c = '0; prod = '0; pw = '0; cw = '0; sum = '0; sum_s = 1'b0;
    ival = '0; imag = '0; ir = '0; ineg = 1'b0; irb = 1'b0; ist = 1'b0; iinc = 1'b0; ish = '0; iy = '0;
    imax_pos = '0; imax_neg = '0;
    // ordering of two non-NaN values, -0 below +0 (for MIN/MAX)
    mag_a = q_fmt ? ra[62:0] : {32'b0, ra[30:0]};
    mag_b = q_fmt ? rb[62:0] : {32'b0, rb[30:0]};
    lt_ab = (sa != sb) ? sa : (sa ? (mag_a > mag_b) : (mag_a < mag_b));
    eq_ab = (ra == rb) || (za && zb);

    case (q_op)
      // ------------- add / sub / mul / fused multiply-add -------------
      F_ADD, F_SUB, F_MUL, F_MADD, F_MSUB, F_NMSUB, F_NMADD: begin
        is_fma = 1'b1;
        use_c  = q_op != F_MUL;
        neg_p  = q_op == F_NMSUB || q_op == F_NMADD;
        neg_c  = q_op == F_SUB || q_op == F_MSUB || q_op == F_NMADD;
      end
      default: ;
    endcase

    if (is_fma) begin : fma_path
      // ADD/SUB compute a*1 + b: operand "b" plays the addend, 1.0 the multiplier
      if (q_op == F_ADD || q_op == F_SUB) begin
        mb_eff = {1'b1, 52'b0}; eb_eff = 16'sd0; bnan = 1'b0; bsn = 1'b0; binf = 1'b0; bz = 1'b0;
        cnan = nb; csn = snb; cinf = ib; cz = zb; cs = sb; mcc = mb; ecc = eb;
        sp = sa ^ neg_p;
      end else begin
        bnan = nb; bsn = snb; binf = ib; bz = zb;
        cnan = nc; csn = snc; cinf = ic; cz = zc; cs = sc; mcc = mc; ecc = ec;
        sp = sa ^ sb ^ neg_p;
      end
      if (!use_c) begin cnan = 1'b0; csn = 1'b0; cinf = 1'b0; cz = 1'b1; end
      sc2 = cs ^ neg_c;
      prod_zero = za || bz;
      prod_inf  = ia_ || binf;
      c_zero = cz;
      if (na || bnan) begin
        sflags[4] = sna | bsn | csn;                         // invalid only for signalling NaNs
      end else if ((ia_ && bz) || (za && binf)) begin
        sflags[4] = 1'b1;                                    // infinity * 0
      end else if (cnan) begin
        sflags[4] = csn;
      end else if (prod_inf) begin
        if (cinf && sp != sc2) sflags[4] = 1'b1;             // inf - inf
        else sres = box(q_fmt, q_fmt ? {sp, 63'h7FF0_0000_0000_0000} : {32'b0, sp, 31'h7F80_0000});
      end else if (cinf) begin
        sres = box(q_fmt, q_fmt ? {sc2, 63'h7FF0_0000_0000_0000} : {32'b0, sc2, 31'h7F80_0000});
      end else begin
        // finite: align the exact product and the addend in a W-bit window, add, round once
        prod = ma * mb_eff;
        mp   = ea + eb_eff + 16'sd1;                          // weight of product bit 105
        if (prod_zero)  mtop = ecc;
        else if (c_zero) mtop = mp;
        else mtop = (mp > ecc) ? mp : ecc;
        pos_p = 16'sd9  - (mtop - mp);                       // where product bit 0 lands
        pos_c = 16'sd62 - (mtop - ecc);                      // where addend bit 0 lands
        if (prod_zero) pw = '0;
        else if (pos_p >= 0) pw = {{(W-106){1'b0}}, prod} << pos_p;
        else pw = shr_jam({{(W-106){1'b0}}, prod}, -pos_p);
        if (c_zero) cw = '0;
        else if (pos_c >= 0) cw = {{(W-53){1'b0}}, mcc} << pos_c;
        else cw = shr_jam({{(W-53){1'b0}}, mcc}, -pos_c);
        if (sp == sc2) begin sum = pw + cw; sum_s = sp; end
        else if (pw >= cw) begin sum = pw - cw; sum_s = sp; end
        else begin sum = cw - pw; sum_s = sc2; end
        if (sum == '0) begin : exact_zero                      // exact zero: sign rule of IEEE 754
          zs = (prod_zero && c_zero) ? ((sp == sc2) ? sp : (q_rm == RM_RDN))
             : (q_rm == RM_RDN);
          if (!use_c) zs = sp;
          sres = box(q_fmt, q_fmt ? {zs, 63'b0} : {32'b0, zs, 31'b0});
        end else begin
          special = 1'b0; r_s = sum_s; r_e = mtop - 16'sd114; r_sig = sum;
        end
      end
    end else begin
      case (q_op)
        F_DIV: begin
          if (na || nb) sflags[4] = sna | snb;
          else if ((ia_ && ib) || (za && zb)) sflags[4] = 1'b1;
          else if (ia_ || zb) begin
            if (zb && !ia_) sflags[3] = 1'b1;                   // divide by zero
            sres = box(q_fmt, q_fmt ? {sa ^ sb, 63'h7FF0_0000_0000_0000} : {32'b0, sa ^ sb, 31'h7F80_0000});
          end else if (za || ib)
            sres = box(q_fmt, q_fmt ? {sa ^ sb, 63'b0} : {32'b0, sa ^ sb, 31'b0});
          else begin
            special = 1'b0; r_s = sa ^ sb; r_e = ea - eb - 16'sd58;
            r_sig = {{(W-59){1'b0}}, dq}; r_st = drem != '0;
          end
        end
        F_SQRT: begin
          if (na) sflags[4] = sna;
          else if (za) sres = q_a;                               // sqrt(+-0) = +-0
          else if (sa) sflags[4] = 1'b1;                         // negative
          else if (ia_) sres = box(q_fmt, q_fmt ? 64'h7FF0_0000_0000_0000 : 64'h7F80_0000);
          else begin
            special = 1'b0; r_s = 1'b0;
            r_e = ((ea[0] ? ea - 16'sd53 : ea - 16'sd52) - 16'sd60) >>> 1;
            r_sig = {{(W-59){1'b0}}, dq}; r_st = drem != '0;
          end
        end
        F_MIN, F_MAX: begin
          sflags[4] = sna | snb;
          if (na && nb)      sres = QNAN;
          else if (na)       sres = box(q_fmt, rb);
          else if (nb)       sres = box(q_fmt, ra);
          else               sres = box(q_fmt, ((q_op == F_MIN) == lt_ab) ? ra : rb);
        end
        F_SGNJ:  sres = box(q_fmt, q_fmt ? {rb[63], ra[62:0]}          : {32'b0, rb[31], ra[30:0]});
        F_SGNJN: sres = box(q_fmt, q_fmt ? {!rb[63], ra[62:0]}         : {32'b0, !rb[31], ra[30:0]});
        F_SGNJX: sres = box(q_fmt, q_fmt ? {ra[63] ^ rb[63], ra[62:0]} : {32'b0, ra[31] ^ rb[31], ra[30:0]});
        F_EQ: begin
          sflags[4] = sna | snb;                                 // quiet compare
          sres = {63'b0, !(na || nb) && eq_ab};
        end
        F_LT, F_LE: begin
          sflags[4] = na | nb;                                   // signalling compares
          if (na || nb) sres = 64'b0;
          else sres = {63'b0, (q_op == F_LE) ? (eq_ab || (lt_ab && !(za && zb))) : (lt_ab && !eq_ab)};
        end
        F_CLASS: begin
          sres = 64'b0;
          if (na)              begin if (sna) sres[8] = 1'b1; else sres[9] = 1'b1; end
          else if (ia_)        sres[sa ? 0 : 7] = 1'b1;
          else if (za)         sres[sa ? 3 : 4] = 1'b1;
          else if (suba)       sres[sa ? 2 : 5] = 1'b1;
          else                 sres[sa ? 1 : 6] = 1'b1;
        end
        F_MVXF: sres = q_fmt ? q_a : {{32{q_a[31]}}, q_a[31:0]};    // raw bits, no NaN check
        F_MVFX: sres = q_fmt ? q_a : {32'hFFFF_FFFF, q_a[31:0]};
        F_F2F: begin
          if (na) sflags[4] = sna;
          else if (ia_) sres = box(q_fmt, q_fmt ? {sa, 63'h7FF0_0000_0000_0000} : {32'b0, sa, 31'h7F80_0000});
          else if (za)  sres = box(q_fmt, q_fmt ? {sa, 63'b0} : {32'b0, sa, 31'b0});
          else begin special = 1'b0; r_s = sa; r_e = ea - 16'sd52; r_sig = {{(W-53){1'b0}}, ma}; end
        end
        F_I2F: begin
          ival = q_w64 ? q_a : (q_uns ? {32'b0, q_a[31:0]} : {{32{q_a[31]}}, q_a[31:0]});
          ineg = !q_uns && ival[63];
          imag = ineg ? -ival : ival;
          if (imag == 64'b0) sres = box(q_fmt, 64'b0);
          else begin special = 1'b0; r_s = ineg; r_e = 16'sd0; r_sig = {{(W-64){1'b0}}, imag}; end
        end
        F_F2I: begin
          // round ma * 2^(ea-52) to an integer: keep the integer part, round bit, sticky
          if (ea > 16'sd63) begin ir = {1'b1, 64'b0}; end          // |value| >= 2^64: too large
          else if (ea >= 16'sd52) begin ir = {12'b0, ma} << (ea - 16'sd52); end
          else begin
            ish = (ea < -16'sd2) ? 16'd60 : 16'(16'sd52 - ea);    // >= 54 means below 0.25
            iy  = {11'b0, ma, 64'b0} >> ish;
            ir  = {1'b0, iy[127:64]};
            irb = iy[63]; ist = |iy[62:0];
            if (za) begin irb = 1'b0; ist = 1'b0; end
          end
          case (q_rm)
            RM_RNE:  iinc = irb & (ist | ir[0]);
            RM_RTZ:  iinc = 1'b0;
            RM_RDN:  iinc = sa & (irb | ist);
            RM_RUP:  iinc = !sa & (irb | ist);
            default: iinc = irb;
          endcase
          ir = ir + {64'b0, iinc};
          imax_pos = q_w64 ? (q_uns ? {1'b0, 64'hFFFF_FFFF_FFFF_FFFF} : {2'b0, 63'h7FFF_FFFF_FFFF_FFFF})
                           : (q_uns ? {33'b0, 32'hFFFF_FFFF}        : {34'b0, 31'h7FFF_FFFF});
          imax_neg = q_uns ? 65'b0 : (q_w64 ? {1'b0, 64'h8000_0000_0000_0000} : {33'b0, 32'h8000_0000});
          if (na || (!sa && (ia_ || ir > imax_pos))) begin
            sflags[4] = 1'b1;
            sres = q_w64 ? imax_pos[63:0] : {{32{imax_pos[31]}}, imax_pos[31:0]};
          end else if (sa && (ia_ || ir > imax_neg)) begin
            sflags[4] = 1'b1;
            sres = q_w64 ? (q_uns ? 64'b0 : 64'h8000_0000_0000_0000) : (q_uns ? 64'b0 : 64'hFFFF_FFFF_8000_0000);
          end else begin
            sflags[0] = irb | ist;
            ival = sa ? -ir[63:0] : ir[63:0];
            sres = q_w64 ? ival : {{32{ival[31]}}, ival[31:0]};
          end
        end
        default: ;
      endcase
    end
  end

  assign busy   = phase1 || iter || iter_q;
  wire   slow   = (q_op == F_DIV || q_op == F_SQRT) && !special;
  assign done   = (phase1 && !slow) || div_done;
  assign result = special ? sres : rres;
  assign flags  = special ? sflags : rflags;
endmodule
