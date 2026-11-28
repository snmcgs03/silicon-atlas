// mc_vec.sv : vector unit for the multi-cycle core.
// RISC-V "V" 1.0 as the Zve32f profile with VLEN = 128 (Zvl128b):
//   SEW 8/16/32, LMUL 1/8 .. 8, ELEN = 32, single-precision FP elements, all 32 vector registers.
//
// Element-serial: one element per clock for integer work, one element per FPU operation for FP,
// one element (one 32-bit memory access) per clock-pair for loads and stores. Every vector instruction
// therefore takes about vl clocks; the point of this unit is completeness and exactness. Making it fast
// (lanes, chaining, a banked register file) changes the sequencer and the datapath width, not the rules.
//
// Architectural behaviour follows the specification and matches Spike (the riscv-vector-tests suite
// is generated from Spike and run on this RTL):
//   * tail and inactive elements are left undisturbed (the "agnostic" policies allow this);
//   * arithmetic instructions are illegal when vstart != 0 (only loads/stores ever leave vstart != 0);
//   * vill = 1 encodes vtype = 0x8000_0000.
//
// Interface with the core (mc_core):
//   S_EXEC : the core asks is_vec/illegal; if legal it pulses start and moves to S_VEC.
//   S_VEC  : the unit runs. It finishes with done (the core retires, writing x/f if x_we/f_we),
//            raises exc (misaligned element: the core traps), or asks for a memory access (mreq):
//            the core translates, PMP-checks and performs it in S_ACCESS, then returns mack/mrdata,
//            or mfault (trap taken; vstart = element index), or ff_cut (fault-only-first, vl shrinks).
module mc_vec (
  input  logic        clk, rst_n,
  input  logic [31:0] ir,                       // instruction (stable until it retires)
  input  logic [31:0] xs1, xs2,                 // x[rs1], x[rs2]
  input  logic [63:0] fs1,                      // f[rs1]
  input  logic [2:0]  frm,                      // fcsr.frm
  input  logic [1:0]  fs, vs,                   // mstatus.FS, mstatus.VS
  output logic        is_vec,                   // ir is a vector instruction
  output logic        illegal,                  // ... and it is illegal now
  input  logic        start,
  output logic        done,
  output logic        x_we,  output logic [31:0] x_val,
  output logic        f_we,  output logic [63:0] f_val,
  output logic [4:0]  fflags,
  output logic        fs_dirty, vs_dirty,
  output logic        exc,   output logic [4:0]  exc_code, output logic [31:0] exc_tval,
  // memory, one element at a time through the core
  output logic        mreq,  output logic        mwrite,
  output logic [31:0] maddr, output logic [31:0] mwdata, output logic [3:0] mstrb,
  output logic        ff_ok,                    // a fault now would only shrink vl (fault-only-first, element > 0)
  input  logic        mack,  input  logic [31:0] mrdata,
  input  logic        mfault,                   // the access trapped
  input  logic        ff_cut,                   // the access faulted and ff_ok was set: vl = element index
  // the core's FPU, shared
  output logic        fpu_start, output logic [4:0] fpu_op, output logic [2:0] fpu_rm, output logic fpu_uns,
  output logic [63:0] fpu_a, fpu_b, fpu_c,
  input  logic        fpu_done,  input  logic [63:0] fpu_res, input logic [4:0] fpu_flags,
  // vector CSRs: vstart vxsat vxrm vcsr vl vtype vlenb
  input  logic [11:0] csr_addr, input logic csr_we, input logic csr_wr_intent, input logic [31:0] csr_wdata,
  output logic        csr_hit, output logic [31:0] csr_rdata, output logic csr_illegal
);
  `include "fpu_defs.svh"

  // =====================================================================================
  // Architectural state
  // =====================================================================================
  logic [7:0]  vl;                      // 0 .. 128
  logic [31:0] vtype;                   // 32'h8000_0000 when vill
  logic [6:0]  vstart;
  logic [1:0]  vxrm;
  logic        vxsat;
  logic [7:0]  vrf [0:511];             // v0..v31, 16 bytes each: register r byte b is vrf[16*r + b]

  wire              vill    = vtype[31];
  wire [1:0]        sew_l   = vtype[4:3];                  // SEW = 8 << sew_l
  wire signed [3:0] lmul_l  = {vtype[2], vtype[2:0]};      // LMUL = 2^lmul_l (-3 .. 3)
  wire signed [4:0] vlmax_l = 5'sd4 - $signed({3'b0, sew_l}) + lmul_l;
  wire [8:0]        vlmax   = vill ? 9'd0 : (9'd1 << vlmax_l[2:0]);   // VLEN/SEW*LMUL (4 .. 128)
  wire [4:0]        lr      = (lmul_l > 0) ? (5'd1 << lmul_l[1:0]) : 5'd1;   // registers in a group

  // =====================================================================================
  // Instruction fields
  // =====================================================================================
  localparam logic [6:0] OP_V = 7'b1010111, OP_LFP = 7'b0000111, OP_SFP = 7'b0100111;
  wire [6:0] opc = ir[6:0];
  wire [2:0] f3  = ir[14:12];
  wire [5:0] fn  = ir[31:26];
  wire       vm  = ir[25];
  wire [4:0] vs2 = ir[24:20], vs1 = ir[19:15], vd = ir[11:7];
  wire       is_ld  = opc == OP_LFP, is_st = opc == OP_SFP;
  wire       is_ldst = (is_ld || is_st) && (f3 == 3'b000 || f3 == 3'b101 || f3 == 3'b110 || f3 == 3'b111);
  wire       is_opv  = opc == OP_V;
  wire       opi = is_opv && (f3 == 3'b000 || f3 == 3'b011 || f3 == 3'b100);   // OPIVV OPIVI OPIVX
  wire       opm = is_opv && (f3 == 3'b010 || f3 == 3'b110);                   // OPMVV OPMVX
  wire       opf = is_opv && (f3 == 3'b001 || f3 == 3'b101);                   // OPFVV OPFVF
  wire       cfg = is_opv && f3 == 3'b111;
  assign is_vec = is_ldst || is_opv;

  // ---------------- legality helpers (register-group alignment and overlap, as in the spec) ----------------
  function automatic logic al(input logic [4:0] r, input int l);          // r is a multiple of 2^l
    al = (l <= 0) ? 1'b1 : ((r & ((5'd1 << l) - 5'd1)) == 5'd0);
  endfunction
  function automatic int gsz(input int l);                                // registers in an EMUL = 2^l group
    gsz = (l > 0) ? (1 << l) : 1;
  endfunction
  function automatic logic ovl(input int a, input int asz, input int b, input int bsz);
    ovl = (((a + asz > b + bsz) ? a + asz : b + bsz) - ((a < b) ? a : b)) < asz + bsz;
  endfunction
  function automatic logic ovlw(input int a, input int asz, input int b, input int bsz);  // widening exception
    if (a < b && ovl(a, asz, b, bsz) && !ovl(a, asz, b + bsz, bsz)) ovlw = 1'b0;
    else                                                             ovlw = ovl(a, asz, b, bsz);
  endfunction

  // =====================================================================================
  // Decode
  // =====================================================================================
  typedef enum logic [4:0] {K_NONE, K_CFG, K_LD, K_ST, K_INT, K_CMP, K_DIV, K_RED, K_MLOG, K_CPOP, K_FIRST,
                            K_MSET, K_IOTA, K_ID, K_MVXS, K_MOVS, K_FMVFS, K_SLUP, K_SLDN, K_SL1UP, K_SL1DN,
                            K_GATH, K_COMP, K_MVNR, K_FP, K_FCMP, K_FRED, K_FEST} kind_t;
  localparam logic [2:0] B_V = 3'd0, B_X = 3'd1, B_SI = 3'd2, B_UI = 3'd3, B_F = 3'd4;
  localparam logic [2:0] E_VL = 3'd0, E_ONE = 3'd1, E_NONE = 3'd2, E_MASK = 3'd3, E_WHOLE = 3'd4, E_NR = 3'd5;

  kind_t      k;
  logic       ill, msk, alu, need_vt, fpk, f16;
  logic [2:0] bsrc, evs;
  logic [1:0] ea_l, eb_l, ed_l;          // element widths (log2 bytes) of the vs2 operand, vs1 operand, vd
  // floating point
  logic [4:0] fop;
  logic       fswap, fmad, frtz, funs, fi2f, fnarrow, fwiden, fusum, fne;
  // loads and stores
  logic [1:0] mem_l, ix_l;               // memory element width, index width
  logic [3:0] nf;                        // fields per element (segment), 1 for non-segment
  logic       ldff, lindex, lstride, lwhole, lmask;
  logic [4:0] fstride;                   // register distance between fields

  int         emul_l, iemul_l, wl;   // scratch (EMULs as log2)

  always_comb begin
    k = K_NONE; ill = 1'b0; msk = !vm; alu = 1'b1; need_vt = 1'b1; fpk = 1'b0; f16 = 1'b0;
    bsrc = B_V; evs = E_VL; ea_l = sew_l; eb_l = sew_l; ed_l = sew_l;
    fop = F_ADD; fswap = 1'b0; fmad = 1'b0; frtz = 1'b0; funs = 1'b0; fi2f = 1'b0;
    fnarrow = 1'b0; fwiden = 1'b0; fusum = 1'b0; fne = 1'b0;
    mem_l = 2'd0; ix_l = 2'd0; nf = 4'd1; ldff = 1'b0; lindex = 1'b0; lstride = 1'b0; lwhole = 1'b0; lmask = 1'b0;
    fstride = 5'd1;
    emul_l = 0; iemul_l = 0; wl = 0;

    if (cfg) begin
      // vsetvli (bit31 = 0), vsetivli (bits 31:30 = 11), vsetvl (bits 31:25 = 1000000)
      k = K_CFG; alu = 1'b0; need_vt = 1'b0; msk = 1'b0; evs = E_NONE;
      ill = !(ir[31] == 1'b0 || ir[31:30] == 2'b11 || ir[31:25] == 7'b1000000);

    end else if (is_ldst) begin
      // ---------------- vector loads and stores ----------------
      alu = 1'b0;
      if (is_ld) k = K_LD; else k = K_ST;
      unique case (f3) 3'b000: mem_l = 2'd0; 3'b101: mem_l = 2'd1; default: mem_l = 2'd2; endcase
      if (f3 == 3'b111 || ir[28]) ill = 1'b1;                       // EEW = 64 > ELEN, or mew = 1
      nf = {1'b0, ir[31:29]} + 4'd1;
      unique case (ir[27:26])                                         // mop
        2'b00: unique case (vs2)                                      // unit stride: lumop / sumop
          5'b00000: ;                                                 // ordinary
          5'b10000: begin ldff = 1'b1; if (is_st) ill = 1'b1; end    // fault-only-first (loads)
          5'b01000: begin                                             // whole registers vl<nf>re<eew> / vs<nf>r
                      lwhole = 1'b1; need_vt = 1'b0; msk = 1'b0; evs = E_WHOLE;
                      if (!vm || !(nf == 4'd1 || nf == 4'd2 || nf == 4'd4 || nf == 4'd8)) ill = 1'b1;
                      if (is_st && f3 != 3'b000) ill = 1'b1;
                      if (!al(vd, (nf == 4'd8) ? 3 : (nf == 4'd4) ? 2 : (nf == 4'd2) ? 1 : 0)) ill = 1'b1;
                    end
          5'b01011: begin                                             // vlm.v / vsm.v
                      lmask = 1'b1; msk = 1'b0; evs = E_MASK;
                      if (!vm || f3 != 3'b000 || nf != 4'd1) ill = 1'b1;
                    end
          default: ill = 1'b1;
        endcase
        2'b10: lstride = 1'b1;
        default: lindex = 1'b1;                                       // 01 unordered, 11 ordered
      endcase
      if (!lwhole && !lmask) begin
        if (lindex) begin
          ix_l = mem_l;                                               // the width field is the index EEW
          iemul_l = $signed({1'b0, mem_l}) - $signed({1'b0, sew_l}) + lmul_l;
          if (iemul_l < -3 || iemul_l > 3) ill = 1'b1;
          fstride = lr;
          if ($signed({1'b0, nf}) * $signed({1'b0, lr}) > 8 || $signed({1'b0, vd}) + $signed({1'b0, nf}) * $signed({1'b0, lr}) > 32) ill = 1'b1;
          if (!al(vd, lmul_l) || !al(vs2, iemul_l)) ill = 1'b1;
          if (is_ld) for (int f = 0; f < 8; f++) if (f < nf) begin
            if (mem_l > sew_l) begin
              if ($signed({1'b0, vd}) + f * $signed({1'b0, lr}) != $signed({1'b0, vs2}) && ovl($signed({1'b0, vd}) + f * $signed({1'b0, lr}), $signed({1'b0, lr}), $signed({1'b0, vs2}), gsz(iemul_l))) ill = 1'b1;
            end else if (mem_l < sew_l) begin
              if (iemul_l < 0) begin if (ovl($signed({1'b0, vd}) + f * $signed({1'b0, lr}), $signed({1'b0, lr}), $signed({1'b0, vs2}), 1)) ill = 1'b1; end
              else if (ovlw($signed({1'b0, vd}) + f * $signed({1'b0, lr}), $signed({1'b0, lr}), $signed({1'b0, vs2}), gsz(iemul_l))) ill = 1'b1;
            end
            if (nf > 4'd1 && ovl($signed({1'b0, vd}) + f * $signed({1'b0, lr}), $signed({1'b0, lr}), $signed({1'b0, vs2}), gsz(iemul_l))) ill = 1'b1;
          end
        end else begin
          emul_l = $signed({1'b0, mem_l}) - $signed({1'b0, sew_l}) + lmul_l;
          if (emul_l < -3 || emul_l > 3) ill = 1'b1;
          fstride = gsz(emul_l);
          if ($signed({1'b0, nf}) * gsz(emul_l) > 8 || $signed({1'b0, vd}) + $signed({1'b0, nf}) * gsz(emul_l) > 32) ill = 1'b1;
          if (!al(vd, emul_l)) ill = 1'b1;
        end
        if (is_ld && !vm && vd == 5'd0) ill = 1'b1;                   // masked load cannot write v0
      end

    end else if (opi) begin
      // ---------------- OPIVV / OPIVX / OPIVI ----------------
      k = K_INT;
      bsrc = (f3 == 3'b000) ? B_V : (f3 == 3'b100) ? B_X : B_SI;
      unique case (fn)
        6'b000000, 6'b001001, 6'b001010, 6'b001011, 6'b100000, 6'b100001: ;                 // vadd vand vor vxor vsaddu vsadd
        6'b000010, 6'b000100, 6'b000101, 6'b000110, 6'b000111, 6'b100010, 6'b100011:          // vsub vmin[u] vmax[u] vssub[u]
                   if (f3 == 3'b011) ill = 1'b1;
        6'b000011: if (f3 == 3'b000) ill = 1'b1;                                              // vrsub
        6'b100101, 6'b101000, 6'b101001, 6'b101010, 6'b101011: if (f3 == 3'b011) bsrc = B_UI; // shifts
        6'b100111: if (f3 == 3'b011) begin                                                    // vmv<nr>r.v
                     k = K_MVNR; msk = 1'b0; evs = E_NR;
                     if (!vm || !(vs1 == 5'd0 || vs1 == 5'd1 || vs1 == 5'd3 || vs1 == 5'd7)) ill = 1'b1;
                     wl = (vs1 == 5'd7) ? 3 : (vs1 == 5'd3) ? 2 : (vs1 == 5'd1) ? 1 : 0;
                     if (!al(vd, wl) || !al(vs2, wl)) ill = 1'b1;
                   end                                                                        // else vsmul
        6'b001100: begin                                                                      // vrgather
                     k = K_GATH; if (f3 == 3'b011) bsrc = B_UI;
                     if (vd == vs2 || (f3 == 3'b000 && ovl(vd, lr, vs1, lr))) ill = 1'b1;
                   end
        6'b001110: if (f3 == 3'b000) begin                                                    // vrgatherei16.vv
                     k = K_GATH; eb_l = 2'd1;
                     iemul_l = 1 - $signed({1'b0, sew_l}) + lmul_l;
                     if (iemul_l < -3 || iemul_l > 3 || !al(vs1, iemul_l)) ill = 1'b1;
                     if (ovl(vd, lr, vs2, lr) || ovl(vd, lr, vs1, gsz(iemul_l))) ill = 1'b1;
                   end else begin                                                             // vslideup
                     k = K_SLUP; if (f3 == 3'b011) bsrc = B_UI;
                     if (vd == vs2) ill = 1'b1;
                   end
        6'b001111: begin k = K_SLDN; if (f3 == 3'b011) bsrc = B_UI; if (f3 == 3'b000) ill = 1'b1; end
        6'b010000: begin msk = 1'b0; if (vm || vd == 5'd0) ill = 1'b1; end                   // vadc
        6'b010010: begin msk = 1'b0; if (vm || vd == 5'd0 || f3 == 3'b011) ill = 1'b1; end   // vsbc
        6'b010001: k = K_CMP;                                                                 // vmadc
        6'b010011: begin k = K_CMP; if (f3 == 3'b011) ill = 1'b1; end                         // vmsbc
        6'b010111: begin msk = 1'b0; if (vm && vs2 != 5'd0) ill = 1'b1; end                  // vmerge / vmv.v
        6'b011000, 6'b011001, 6'b011100, 6'b011101: k = K_CMP;                                // vmseq vmsne vmsleu vmsle
        6'b011010, 6'b011011: begin k = K_CMP; if (f3 == 3'b011) ill = 1'b1; end             // vmsltu vmslt
        6'b011110, 6'b011111: begin k = K_CMP; if (f3 == 3'b000) ill = 1'b1; end             // vmsgtu vmsgt
        6'b101100, 6'b101101, 6'b101110, 6'b101111: begin                                     // vnsrl vnsra vnclipu vnclip
                     if (f3 == 3'b011) bsrc = B_UI;
                     ea_l = sew_l + 2'd1;
                     if (lmul_l > 2 || sew_l > 2'd1 || !al(vs2, lmul_l + 1) || !al(vd, lmul_l)) ill = 1'b1;
                     if (vd != vs2 && ovl(vd, lr, vs2, gsz(lmul_l + 1))) ill = 1'b1;
                     if (f3 == 3'b000 && !al(vs1, lmul_l)) ill = 1'b1;                      // .wv
                   end
        6'b110000, 6'b110001: begin                                                           // vwredsum[u]
                     k = K_RED; eb_l = sew_l + 2'd1; ed_l = sew_l + 2'd1;
                     if (f3 != 3'b000 || sew_l > 2'd1) ill = 1'b1;
                   end
        default: ill = 1'b1;
      endcase
      if (k == K_INT || k == K_GATH || k == K_SLUP || k == K_SLDN) begin                       // VI_CHECK_SSS
        if (!vm && vd == 5'd0) ill = 1'b1;
        if (fn[5:2] != 4'b1011) begin                                                         // (narrowing: above)
          if (!al(vd, lmul_l) || !al(vs2, lmul_l)) ill = 1'b1;
          if (f3 == 3'b000 && !(k == K_GATH && fn == 6'b001110) && !al(vs1, lmul_l)) ill = 1'b1;
        end
      end
      if (k == K_CMP) begin                                                                   // VI_CHECK_MSS
        if (vd != vs2 && ovl(vd, 1, vs2, lr)) ill = 1'b1;
        if (!al(vs2, lmul_l)) ill = 1'b1;
        if (f3 == 3'b000 && ((vd != vs1 && ovl(vd, 1, vs1, lr)) || !al(vs1, lmul_l))) ill = 1'b1;
        if (fn == 6'b010001 || fn == 6'b010011) msk = 1'b0;                                   // carry-in, not a mask
      end
      if (k == K_RED && !al(vs2, lmul_l)) ill = 1'b1;

    end else if (opm) begin
      // ---------------- OPMVV / OPMVX ----------------
      k = K_INT;
      bsrc = (f3 == 3'b010) ? B_V : B_X;
      casez (fn)
        6'b000???: begin k = K_RED; if (f3 != 3'b010 || !al(vs2, lmul_l)) ill = 1'b1; end
        6'b0010??, 6'b100100, 6'b100101, 6'b100110, 6'b100111,
        6'b101001, 6'b101011, 6'b101101, 6'b101111: ;
        6'b1000??: k = K_DIV;
        6'b001110: begin k = K_SL1UP; if (f3 != 3'b110 || vd == vs2) ill = 1'b1; end
        6'b001111: begin k = K_SL1DN; if (f3 != 3'b110) ill = 1'b1; end
        6'b010000: begin
                     msk = 1'b0;
                     if (f3 == 3'b010) unique case (vs1)
                       5'b00000: begin k = K_MVXS; evs = E_NONE; if (!vm) ill = 1'b1; end
                       5'b10000: begin k = K_CPOP; msk = !vm; end
                       5'b10001: begin k = K_FIRST; msk = !vm; end
                       default: ill = 1'b1;
                     endcase
                     else begin k = K_MOVS; evs = E_ONE; if (!vm || vs2 != 5'd0) ill = 1'b1; end
                   end
        6'b010010: begin                                                  // vzext / vsext .vf2 .vf4
                     if (f3 != 3'b010) ill = 1'b1;
                     unique case (vs1)
                       5'b00110, 5'b00111: begin ea_l = sew_l - 2'd1; wl = 1; end
                       5'b00100, 5'b00101: begin ea_l = sew_l - 2'd2; wl = 2; end
                       default: begin ill = 1'b1; wl = 3; end
                     endcase
                     if ($signed({1'b0, sew_l}) < wl || lmul_l - wl < -3 || vd == vs2) ill = 1'b1;
                     if (!al(vs2, lmul_l - wl)) ill = 1'b1;
                     if (lmul_l - wl < 0) begin if (ovl(vd, lr, vs2, 1)) ill = 1'b1; end
                     else if (ovlw(vd, lr, vs2, gsz(lmul_l - wl))) ill = 1'b1;
                   end
        6'b010100: begin
                     if (f3 != 3'b010) ill = 1'b1;
                     unique case (vs1)
                       5'b00001, 5'b00010, 5'b00011: begin k = K_MSET; if (vd == vs2) ill = 1'b1; end
                       5'b10000: begin k = K_IOTA; if (ovl(vd, lr, vs2, 1)) ill = 1'b1; end
                       5'b10001: begin k = K_ID; if (vs2 != 5'd0) ill = 1'b1; end
                       default: ill = 1'b1;
                     endcase
                   end
        6'b010111: begin k = K_COMP; msk = 1'b0;
                     if (f3 != 3'b010 || !vm || ovl(vd, lr, vs2, lr) || ovl(vd, lr, vs1, 1)) ill = 1'b1;
                     if (!al(vd, lmul_l) || !al(vs2, lmul_l)) ill = 1'b1; end
        6'b011???: begin k = K_MLOG; msk = 1'b0; if (f3 != 3'b010 || !vm) ill = 1'b1; end
        6'b1100??, 6'b111000, 6'b111010, 6'b111011, 6'b111100, 6'b111101, 6'b111111: ed_l = sew_l + 2'd1;
        6'b1101??: begin ed_l = sew_l + 2'd1; ea_l = sew_l + 2'd1; end
        6'b111110: begin ed_l = sew_l + 2'd1; if (f3 != 3'b110) ill = 1'b1; end
        default: ill = 1'b1;
      endcase
      if (fn[5:4] == 2'b11) begin                                         // widening: VI_CHECK_DSS / DDS
        if (lmul_l > 2 || sew_l > 2'd1 || !al(vd, lmul_l + 1)) ill = 1'b1;
        if (fn[5:2] == 4'b1101) begin                                     // .w forms: vs2 is wide
          if (!al(vs2, lmul_l + 1)) ill = 1'b1;
        end else begin
          if (!al(vs2, lmul_l)) ill = 1'b1;
          if (lmul_l < 0) begin if (ovl(vd, gsz(lmul_l + 1), vs2, 1)) ill = 1'b1; end
          else if (ovlw(vd, gsz(lmul_l + 1), vs2, lr)) ill = 1'b1;
        end
        if (f3 == 3'b010) begin
          if (!al(vs1, lmul_l)) ill = 1'b1;
          if (lmul_l < 0) begin if (ovl(vd, gsz(lmul_l + 1), vs1, 1)) ill = 1'b1; end
          else if (ovlw(vd, gsz(lmul_l + 1), vs1, lr)) ill = 1'b1;
        end
      end else if (k == K_INT || k == K_DIV || k == K_SL1UP || k == K_SL1DN || k == K_IOTA || k == K_ID) begin
        if (!al(vd, lmul_l) || (k != K_IOTA && k != K_ID && fn != 6'b010010 && !al(vs2, lmul_l))) ill = 1'b1;
        if ((k == K_INT || k == K_DIV) && f3 == 3'b010 && fn != 6'b010010 && !al(vs1, lmul_l)) ill = 1'b1;
      end
      if (!vm && vd == 5'd0 && (k == K_INT || k == K_DIV || k == K_SL1UP || k == K_SL1DN || k == K_IOTA ||
                                k == K_ID || k == K_MSET)) ill = 1'b1;
      if (k == K_CPOP || k == K_FIRST) ; // vs2 is a single mask register

    end else if (opf) begin
      // ---------------- OPFVV / OPFVF (single precision) ----------------
      k = K_FP; fpk = 1'b1;
      bsrc = (f3 == 3'b001) ? B_V : B_F;
      unique case (fn)
        6'b000000: fop = F_ADD;
        6'b000010: fop = F_SUB;
        6'b100111: begin fop = F_SUB; fswap = 1'b1; if (f3 == 3'b001) ill = 1'b1; end     // vfrsub
        6'b000100: fop = F_MIN;
        6'b000110: fop = F_MAX;
        6'b001000: fop = F_SGNJ;
        6'b001001: fop = F_SGNJN;
        6'b001010: fop = F_SGNJX;
        6'b100000: fop = F_DIV;
        6'b100001: begin fop = F_DIV; fswap = 1'b1; if (f3 == 3'b001) ill = 1'b1; end     // vfrdiv
        6'b100100: fop = F_MUL;
        6'b101000: begin fop = F_MADD;  fmad = 1'b1; end                                   // vfmadd
        6'b101001: begin fop = F_NMADD; fmad = 1'b1; end
        6'b101010: begin fop = F_MSUB;  fmad = 1'b1; end
        6'b101011: begin fop = F_NMSUB; fmad = 1'b1; end
        6'b101100: fop = F_MADD;                                                           // vfmacc
        6'b101101: fop = F_NMADD;
        6'b101110: fop = F_MSUB;
        6'b101111: fop = F_NMSUB;
        6'b000001: begin k = K_FRED; fop = F_ADD; fusum = 1'b1; end
        6'b000011: begin k = K_FRED; fop = F_ADD; end
        6'b000101: begin k = K_FRED; fop = F_MIN; end
        6'b000111: begin k = K_FRED; fop = F_MAX; end
        6'b011000: begin k = K_FCMP; fop = F_EQ; end                                       // vmfeq
        6'b011100: begin k = K_FCMP; fop = F_EQ; fne = 1'b1; end                           // vmfne
        6'b011001: begin k = K_FCMP; fop = F_LE; end                                       // vmfle
        6'b011011: begin k = K_FCMP; fop = F_LT; end                                       // vmflt
        6'b011101: begin k = K_FCMP; fop = F_LT; fswap = 1'b1; if (f3 == 3'b001) ill = 1'b1; end  // vmfgt
        6'b011111: begin k = K_FCMP; fop = F_LE; fswap = 1'b1; if (f3 == 3'b001) ill = 1'b1; end  // vmfge
        6'b001110: begin k = K_SL1UP; if (f3 != 3'b101 || vd == vs2) ill = 1'b1; end
        6'b001111: begin k = K_SL1DN; if (f3 != 3'b101) ill = 1'b1; end
        6'b010111: begin k = K_INT; msk = 1'b0;                                            // vfmerge / vfmv.v.f
                     if (f3 != 3'b101 || (vm && vs2 != 5'd0)) ill = 1'b1; end
        6'b010000: begin msk = 1'b0;
                     if (f3 == 3'b001) begin k = K_FMVFS; evs = E_NONE; if (!vm || vs1 != 5'd0) ill = 1'b1; end
                     else begin k = K_MOVS; evs = E_ONE; if (!vm || vs2 != 5'd0) ill = 1'b1; end
                   end
        6'b010011: begin                                                                   // VFUNARY1
                     if (f3 != 3'b001) ill = 1'b1;
                     unique case (vs1)
                       5'b00000: fop = F_SQRT;
                       5'b10000: fop = F_CLASS;
                       5'b00100, 5'b00101: k = K_FEST;                                    // vfrsqrt7 / vfrec7
                       default: ill = 1'b1;
                     endcase
                   end
        6'b010010: begin                                                                   // VFUNARY0: conversions
                     if (f3 != 3'b001) ill = 1'b1;
                     funs = !vs1[0];
                     unique case (vs1)
                       5'b00000, 5'b00001: fop = F_F2I;
                       5'b00110, 5'b00111: begin fop = F_F2I; frtz = 1'b1; end
                       5'b00010, 5'b00011: begin fop = F_I2F; fi2f = 1'b1; end
                       5'b01010, 5'b01011: begin fop = F_I2F; fi2f = 1'b1; fwiden = 1'b1; f16 = 1'b1;   // int16 -> f32
                                             ed_l = 2'd2; end
                       5'b10000, 5'b10001: begin fop = F_F2I; fnarrow = 1'b1; f16 = 1'b1; ea_l = 2'd2; end // f32 -> int16
                       5'b10110, 5'b10111: begin fop = F_F2I; fnarrow = 1'b1; f16 = 1'b1; ea_l = 2'd2; frtz = 1'b1; end
                       default: ill = 1'b1;
                     endcase
                   end
        default: ill = 1'b1;
      endcase
      // register checks
      if (fwiden) begin
        if (lmul_l > 2 || !al(vd, lmul_l + 1) || !al(vs2, lmul_l)) ill = 1'b1;
        if (lmul_l < 0) begin if (ovl(vd, gsz(lmul_l + 1), vs2, 1)) ill = 1'b1; end
        else if (ovlw(vd, gsz(lmul_l + 1), vs2, lr)) ill = 1'b1;
      end else if (fnarrow) begin
        if (lmul_l > 2 || !al(vs2, lmul_l + 1) || !al(vd, lmul_l)) ill = 1'b1;
        if (vd != vs2 && ovl(vd, lr, vs2, gsz(lmul_l + 1))) ill = 1'b1;
      end else if (k == K_FP || k == K_FEST || k == K_SL1UP || k == K_SL1DN || (k == K_INT)) begin
        if (!al(vd, lmul_l) || (!(k == K_INT && vm) && !al(vs2, lmul_l))) ill = 1'b1;
        if (f3 == 3'b001 && k == K_FP && fn[5:3] != 3'b010 && !al(vs1, lmul_l)) ill = 1'b1;
      end else if (k == K_FCMP) begin
        if ((vd != vs2 && ovl(vd, 1, vs2, lr)) || !al(vs2, lmul_l)) ill = 1'b1;
        if (f3 == 3'b001 && ((vd != vs1 && ovl(vd, 1, vs1, lr)) || !al(vs1, lmul_l))) ill = 1'b1;
      end else if (k == K_FRED && !al(vs2, lmul_l)) ill = 1'b1;
      if (!vm && vd == 5'd0 && (k == K_FP || k == K_FEST || k == K_SL1UP || k == K_SL1DN || k == K_INT)) ill = 1'b1;
    end else ill = 1'b1;
  end

  // Common requirements: VS on; a valid vtype; vstart = 0 for arithmetic; FP needs FS on, a valid frm and SEW = 32
  // (SEW = 16 for the int16 <-> f32 conversions).
  assign illegal = is_vec && (ill || vs == 2'b00 || (need_vt && vill) || (alu && vstart != 7'd0) ||
                   (fpk && (fs == 2'b00 || frm > 3'd4 || sew_l != (f16 ? 2'd1 : 2'd2))));

  // =====================================================================================
  // Sequencer state
  // =====================================================================================
  typedef enum logic [2:0] {V_IDLE, V_RUN, V_DIVW, V_FPUW, V_MEMW, V_FIN} vst_t;
  vst_t       st;
  logic [8:0] idx;          // element index
  logic [2:0] fld;          // segment field
  logic [8:0] cnt;          // vcpop / viota / vcompress counter
  logic [8:0] first;        // vfirst
  logic       found, any;   // vfirst / vmsbf.. ; an active element was reduced
  logic [31:0] acc;         // reduction accumulator
  logic [4:0]  fl;          // accrued FP flags

  // element count of this instruction
  logic [8:0] evl;
  always_comb
    unique case (evs)
      E_VL:    evl = {1'b0, vl};
      E_ONE:   evl = (vl != 8'd0) ? 9'd1 : 9'd0;
      E_NONE:  evl = 9'd0;
      E_MASK:  evl = ({1'b0, vl} + 9'd7) >> 3;
      E_WHOLE: evl = ({5'b0, nf} << 4) >> mem_l;
      default: evl = ({4'b0, vs1} + 9'd1) << (3'd4 - {1'b0, sew_l});                    // vmv<nr>r
    endcase

  // =====================================================================================
  // Operand fetch
  // =====================================================================================
  wire [31:0] fscal = (fs1[63:32] == 32'hFFFF_FFFF) ? fs1[31:0] : 32'h7FC0_0000;   // NaN-boxed single
  wire [31:0] off   = (bsrc == B_X) ? xs1 : {27'b0, vs1};                          // slide amount

  // index of the vs2 element to read, and whether it exists
  logic [32:0] src;
  logic [8:0]  aidx;
  logic        avalid;
  logic [1:0]  a_l;          // width used to read port A
  logic [31:0] Bport;        // vs1 element (for vrgather.vv the index)
  wire  [31:0] bidx = (eb_l == 2'd0) ? {24'b0, Bport[7:0]} : (eb_l == 2'd1) ? {16'b0, Bport[15:0]} : Bport;
  always_comb begin
    src = {24'b0, idx}; avalid = 1'b1; a_l = ea_l;
    unique case (k)
      K_SLUP:  src = {24'b0, idx} - {1'b0, off};
      K_SLDN:  begin src = {24'b0, idx} + {1'b0, off}; avalid = src < {24'b0, vlmax}; end
      K_SL1UP: src = {24'b0, idx} - 33'd1;
      K_SL1DN: src = {24'b0, idx} + 33'd1;
      K_GATH:  begin
                 unique case (bsrc)
                   B_V:     src = {1'b0, bidx};
                   B_X:     src = {1'b0, xs1};
                   default: src = {28'b0, vs1};
                 endcase
                 avalid = src < {24'b0, vlmax};
               end
      K_LD, K_ST: a_l = ix_l;
      default: ;
    endcase
    aidx = src[8:0];
  end

  // VRF read ports (continuous assignments: four element ports and four mask-byte ports)
  wire [9:0] a_ad = {vs2, 4'b0} + ({1'b0, aidx} << a_l);
  wire [9:0] b_ad = {vs1, 4'b0} + ({1'b0, idx} << eb_l);
  logic [4:0] w_reg; logic [8:0] w_idx; logic [1:0] w_l;            // destination element (and store data)
  wire [9:0] d_ad = {w_reg, 4'b0} + ({1'b0, w_idx} << w_l);
  wire [31:0] Araw = {vrf[a_ad[8:0] + 9'd3], vrf[a_ad[8:0] + 9'd2], vrf[a_ad[8:0] + 9'd1], vrf[a_ad[8:0]]};
  assign      Bport = {vrf[b_ad[8:0] + 9'd3], vrf[b_ad[8:0] + 9'd2], vrf[b_ad[8:0] + 9'd1], vrf[b_ad[8:0]]};
  wire [31:0] Draw = {vrf[d_ad[8:0] + 9'd3], vrf[d_ad[8:0] + 9'd2], vrf[d_ad[8:0] + 9'd1], vrf[d_ad[8:0]]};
  wire [8:0]  m0_ad = {5'd0, idx[6:3]};
  wire [8:0]  m2_ad = {vs2, 4'b0} + {5'd0, idx[6:3]};
  wire [8:0]  m1_ad = {vs1, 4'b0} + {5'd0, idx[6:3]};
  wire [8:0]  md_ad = {vd,  4'b0} + {5'd0, idx[6:3]};
  wire [7:0]  m0_by = vrf[m0_ad], m2_by = vrf[m2_ad], m1_by = vrf[m1_ad], md_by = vrf[md_ad];
  wire        v0b = m0_by[idx[2:0]], m2b = m2_by[idx[2:0]], m1b = m1_by[idx[2:0]];
  wire        active = !msk || v0b;
  logic       wbit;
  wire  [7:0] md_new = (md_by & ~(8'd1 << idx[2:0])) | ({7'b0, wbit} << idx[2:0]);

  // =====================================================================================
  // Integer element arithmetic
  // =====================================================================================
  function automatic logic [63:0] zx(input logic [31:0] v, input logic [1:0] l);
    unique case (l) 2'd0: zx = {56'b0, v[7:0]}; 2'd1: zx = {48'b0, v[15:0]}; default: zx = {32'b0, v}; endcase
  endfunction
  function automatic logic [63:0] sx(input logic [31:0] v, input logic [1:0] l);
    unique case (l) 2'd0: sx = {{56{v[7]}}, v[7:0]}; 2'd1: sx = {{48{v[15]}}, v[15:0]}; default: sx = {{32{v[31]}}, v}; endcase
  endfunction
  // Fixed-point rounding (vxrm): (v >> d) plus the rounding increment.
  function automatic logic [63:0] rnd(input logic [63:0] v, input int d, input logic [1:0] rm, input logic sgn);
    logic r;
    logic [63:0] below;
    logic signed [63:0] sv;
    below = (d > 1) ? (v & ((64'd1 << (d - 1)) - 64'd1)) : 64'd0;
    if (d == 0) r = 1'b0;
    else unique case (rm)
      2'd0: r = v[d - 1];                                         // rnu: round to nearest, ties up
      2'd1: r = v[d - 1] && (below != 64'd0 || v[d]);             // rne: ties to even
      2'd2: r = 1'b0;                                             // rdn: truncate
      default: r = !v[d] && ((v & ((64'd1 << d) - 64'd1)) != 64'd0);   // rod: jam to odd
    endcase
    if (sgn) begin sv = v; rnd = sv >>> d; end
    else     rnd = v >> d;
    rnd = rnd + {63'b0, r};
  endfunction

  logic [31:0] Bv;
  always_comb
    unique case (bsrc)
      B_V:     Bv = Bport;
      B_X:     Bv = xs1;
      B_SI:    Bv = {{27{vs1[4]}}, vs1};
      B_UI:    Bv = {27'b0, vs1};
      default: Bv = fscal;
    endcase

  logic signed [63:0] sA, sB, sD, sAcc, smax, smin, t;
  logic        [63:0] uA, uB, uD, uAcc, umax, r, pss, puu, psu, pus;
  logic               sat, cbit;
  int                 sw, shs, shw;
  always_comb begin
    sw  = 8 << sew_l;
    sA  = sx(Araw, ea_l);  uA = zx(Araw, ea_l);
    sB  = sx(Bv, sew_l);   uB = zx(Bv, sew_l);
    sD  = sx(Draw, ed_l);  uD = zx(Draw, ed_l);
    sAcc = sx(acc, ed_l);  uAcc = zx(acc, ed_l);
    smax = (64'sd1 <<< (sw - 1)) - 64'sd1;
    smin = -(64'sd1 <<< (sw - 1));
    umax = (64'd1 << sw) - 64'd1;
    shs = {26'b0, uB[5:0]} & (sw - 1);
    shw = {26'b0, uB[5:0]} & (2 * sw - 1);
    pss = sA * sB; puu = uA * uB; psu = sA * $signed({1'b0, uB}); pus = $signed({1'b0, uA}) * sB;
    r = 64'b0; sat = 1'b0; cbit = 1'b0; t = 64'sb0;
    if (opi) unique case (fn)
      6'b000000: r = uA + uB;
      6'b000010: r = uA - uB;
      6'b000011: r = uB - uA;
      6'b000100: r = (uA < uB) ? uA : uB;
      6'b000101: r = (sA < sB) ? sA : sB;
      6'b000110: r = (uA > uB) ? uA : uB;
      6'b000111: r = (sA > sB) ? sA : sB;
      6'b001001: r = uA & uB;
      6'b001010: r = uA | uB;
      6'b001011: r = uA ^ uB;
      6'b010000: r = uA + uB + {63'b0, v0b};                           // vadc
      6'b010010: r = uA - uB - {63'b0, v0b};                           // vsbc
      6'b010001: begin t = uA + uB + {63'b0, !vm && v0b}; cbit = t[sw]; end   // vmadc: carry out
      6'b010011: cbit = uA < uB + {63'b0, !vm && v0b};                         // vmsbc: borrow out
      6'b010111: r = (vm || v0b) ? uB : uA;                            // vmerge / vmv.v
      6'b011000: cbit = uA == uB;
      6'b011001: cbit = uA != uB;
      6'b011010: cbit = uA <  uB;
      6'b011011: cbit = sA <  sB;
      6'b011100: cbit = uA <= uB;
      6'b011101: cbit = sA <= sB;
      6'b011110: cbit = uA >  uB;
      6'b011111: cbit = sA >  sB;
      6'b100000: begin r = uA + uB; if (r > umax) begin r = umax; sat = 1'b1; end end             // vsaddu
      6'b100001: begin t = sA + sB; r = t;                                                      // vsadd
                   if (t > smax) begin r = smax; sat = 1'b1; end else if (t < smin) begin r = smin; sat = 1'b1; end end
      6'b100010: begin if (uA < uB) begin r = 64'd0; sat = 1'b1; end else r = uA - uB; end      // vssubu
      6'b100011: begin t = sA - sB; r = t;                                                      // vssub
                   if (t > smax) begin r = smax; sat = 1'b1; end else if (t < smin) begin r = smin; sat = 1'b1; end end
      6'b100101: r = uA << shs;
      6'b100111: if (sA == smin && sB == smin) begin r = smax; sat = 1'b1; end                 // vsmul
                 else r = rnd(pss, sw - 1, vxrm, 1'b1);
      6'b101000: r = uA >> shs;
      6'b101001: r = sA >>> shs;
      6'b101010: r = rnd(uA, shs, vxrm, 1'b0);                         // vssrl
      6'b101011: r = rnd(sA, shs, vxrm, 1'b1);                         // vssra
      6'b101100: r = uA >> shw;                                        // vnsrl
      6'b101101: r = sA >>> shw;                                       // vnsra
      6'b101110: begin r = rnd(uA, shw, vxrm, 1'b0); if (r > umax) begin r = umax; sat = 1'b1; end end   // vnclipu
      6'b101111: begin t = rnd(sA, shw, vxrm, 1'b1); r = t;                                            // vnclip
                   if (t > smax) begin r = smax; sat = 1'b1; end else if (t < smin) begin r = smin; sat = 1'b1; end end
      6'b110000: r = uAcc + uA;                                        // vwredsumu step
      6'b110001: r = sAcc + sA;                                        // vwredsum step
      default: ;
    endcase
    else if (opm) unique case (fn)
      6'b000000: r = uAcc + uA;                                        // vredsum step
      6'b000001: r = uAcc & uA;
      6'b000010: r = uAcc | uA;
      6'b000011: r = uAcc ^ uA;
      6'b000100: r = (uA < uAcc) ? uA : uAcc;
      6'b000101: r = (sA < sAcc) ? sA : sAcc;
      6'b000110: r = (uA > uAcc) ? uA : uAcc;
      6'b000111: r = (sA > sAcc) ? sA : sAcc;
      6'b001000: r = rnd(uA + uB, 1, vxrm, 1'b0);                      // vaaddu
      6'b001001: r = rnd(sA + sB, 1, vxrm, 1'b1);                      // vaadd
      6'b001010: r = rnd(uA - uB, 1, vxrm, 1'b0);                      // vasubu
      6'b001011: r = rnd(sA - sB, 1, vxrm, 1'b1);                      // vasub
      6'b010010: r = vs1[0] ? sA : uA;                                 // vsext / vzext
      6'b100100: r = puu >> sw;                                        // vmulhu
      6'b100101: r = pss;                                              // vmul
      6'b100110: r = psu >> sw;                                        // vmulhsu
      6'b100111: r = pss >> sw;                                        // vmulh
      6'b101001: r = sB * sD + sA;                                     // vmadd
      6'b101011: r = sA - sB * sD;                                     // vnmsub
      6'b101101: r = sD + pss;                                         // vmacc
      6'b101111: r = sD - pss;                                         // vnmsac
      6'b110000, 6'b110100: r = uA + uB;                               // vwaddu[.w]
      6'b110001, 6'b110101: r = sA + sB;                               // vwadd[.w]
      6'b110010, 6'b110110: r = uA - uB;                               // vwsubu[.w]
      6'b110011, 6'b110111: r = sA - sB;                               // vwsub[.w]
      6'b111000: r = puu;                                              // vwmulu
      6'b111010: r = psu;                                              // vwmulsu
      6'b111011: r = pss;                                              // vwmul
      6'b111100: r = uD + puu;                                         // vwmaccu
      6'b111101: r = uD + pss;                                         // vwmacc
      6'b111110: r = uD + psu;                                         // vwmaccus (rs1 unsigned, vs2 signed)
      6'b111111: r = uD + pus;                                         // vwmaccsu (vs1 signed, vs2 unsigned)
      default: ;
    endcase
    else if (opf) r = (vm || v0b) ? uB : uA;                           // vfmerge / vfmv.v.f
  end

  // mask-register logic (vmand.mm ...) and vmsbf / vmsif / vmsof
  logic mlog, mset;
  always_comb begin
    unique case (fn[2:0])
      3'b000:  mlog = m2b & !m1b;      // vmandn
      3'b001:  mlog = m2b & m1b;       // vmand
      3'b010:  mlog = m2b | m1b;       // vmor
      3'b011:  mlog = m2b ^ m1b;       // vmxor
      3'b100:  mlog = m2b | !m1b;      // vmorn
      3'b101:  mlog = !(m2b & m1b);    // vmnand
      3'b110:  mlog = !(m2b | m1b);    // vmnor
      default: mlog = !(m2b ^ m1b);    // vmxnor
    endcase
    if (found)    mset = 1'b0;
    else if (m2b) mset = vs1[1:0] != 2'b01;      // sbf: 0, sof: 1, sif: 1 at the first set bit
    else          mset = vs1[1:0] != 2'b10;      // sbf: 1, sif: 1, sof: 0 before it
  end

  // vfrec7 / vfrsqrt7
  logic [31:0] est_y; logic [4:0] est_fl;
  vec_est7 u_est (.a(Araw), .rsqrt(!vs1[0]), .rm(frm), .y(est_y), .flags(est_fl));

  // divider (vdiv[u], vrem[u]): operands extended to 32 bits, result truncated to SEW
  logic div_start, div_done; logic [31:0] div_y;
  mc_div u_vdiv (.clk, .rst_n, .start(div_start), .kind({fn[1], !fn[0]}),
                 .a(fn[0] ? sA[31:0] : uA[31:0]), .b(fn[0] ? sB[31:0] : uB[31:0]),
                 .busy(), .done(div_done), .result(div_y));

  // =====================================================================================
  // FPU operands
  // =====================================================================================
  localparam logic [31:0] BOX = 32'hFFFF_FFFF;
  logic [31:0] fia;                                     // integer source of vfcvt.f.x[u]
  always_comb begin
    fia = fwiden ? (funs ? {16'b0, Araw[15:0]} : {{16{Araw[15]}}, Araw[15:0]}) : Araw;
    fpu_op = fop; fpu_uns = funs; fpu_rm = frtz ? 3'd1 : frm;
    fpu_a = {BOX, Araw}; fpu_b = {BOX, Bv}; fpu_c = {BOX, Draw};
    if (k == K_FRED)        begin fpu_a = {BOX, acc};  fpu_b = {BOX, Araw}; end
    else if (fi2f)          fpu_a = {32'b0, fia};
    else if (fmad)          begin fpu_a = {BOX, Bv}; fpu_b = {BOX, Draw}; fpu_c = {BOX, Araw}; end   // vfmadd: vs1*vd + vs2
    else if (fop == F_MADD || fop == F_MSUB || fop == F_NMSUB || fop == F_NMADD)
                            begin fpu_a = {BOX, Bv}; fpu_b = {BOX, Araw}; fpu_c = {BOX, Draw}; end   // vfmacc: vs1*vs2 + vd
    else if (fswap)         begin fpu_a = {BOX, Bv}; fpu_b = {BOX, Araw}; end
  end

  // FP element result (vfncvt.x[u].f.w saturates the 32-bit conversion to 16 bits, raising only NV then)
  logic [31:0] fres; logic [4:0] fres_fl;
  always_comb begin
    fres = fpu_res[31:0]; fres_fl = fpu_flags;
    if (fnarrow) begin
      if (funs) begin
        if (fpu_res[31:0] > 32'h0000_FFFF) begin fres = 32'h0000_FFFF; fres_fl = 5'b10000; end
      end else begin
        if ($signed(fpu_res[31:0]) > 32'sh0000_7FFF)       begin fres = 32'h0000_7FFF; fres_fl = 5'b10000; end
        else if ($signed(fpu_res[31:0]) < -32'sh0000_8000) begin fres = 32'hFFFF_8000; fres_fl = 5'b10000; end
      end
    end
  end

  // vfredusum with no active element: a NaN start value becomes the canonical NaN (sNaN raises NV)
  wire acc_nan  = acc[30:23] == 8'hFF && acc[22:0] != 23'b0;
  wire acc_snan = acc_nan && !acc[22];

  // =====================================================================================
  // Loads and stores: the element address
  // =====================================================================================
  logic [1:0]  md_l;                     // data width in the registers
  wire  [31:0] aix = (ix_l == 2'd0) ? {24'b0, Araw[7:0]} : (ix_l == 2'd1) ? {16'b0, Araw[15:0]} : Araw;
  logic [31:0] ea;                       // effective address of (idx, fld)
  always_comb begin
    md_l = lindex ? sew_l : mem_l;
    if (lindex)       ea = xs1 + aix + ({29'b0, fld} << md_l);
    else if (lstride) ea = xs1 + xs2 * {23'b0, idx} + ({29'b0, fld} << md_l);
    else              ea = xs1 + ((({23'b0, idx} * {28'b0, (lwhole || lmask) ? 4'd1 : nf}) + {29'b0, fld}) << md_l);
  end
  wire        misal = (md_l == 2'd1 && ea[0]) || (md_l == 2'd2 && ea[1:0] != 2'b00);
  wire [3:0]  bmask = (md_l == 2'd0) ? 4'b0001 : (md_l == 2'd1) ? 4'b0011 : 4'b1111;
  wire [31:0] ld_val = mrdata >> {ea[1:0], 3'b000};
  wire [3:0]  nfm1 = (lwhole || lmask) ? 4'd0 : nf - 4'd1;

  // =====================================================================================
  // This clock's action
  // =====================================================================================
  logic        we_e, we_m, adv, go_fin, red_upd;
  logic [31:0] wd;
  always_comb begin
    we_e = 1'b0; we_m = 1'b0; wbit = 1'b0; adv = 1'b0; go_fin = 1'b0; red_upd = 1'b0; wd = r[31:0];
    w_reg = vd; w_idx = idx; w_l = ed_l;
    mreq = 1'b0; mwrite = is_st; maddr = ea; mwdata = 32'b0; mstrb = 4'b0;
    exc = 1'b0; exc_code = 5'd0; exc_tval = ea;
    fpu_start = 1'b0; div_start = 1'b0;
    if (k == K_LD || k == K_ST) begin
      w_reg = vd + fld * fstride; w_l = md_l;
      mwdata = Draw << {ea[1:0], 3'b000}; mstrb = bmask << ea[1:0];
    end
    if (k == K_COMP) w_idx = cnt;
    unique case (st)
      V_RUN: begin
        if (idx >= evl) go_fin = 1'b1;
        else if (!active) adv = 1'b1;
        else unique case (k)
          K_INT:   begin we_e = 1'b1; adv = 1'b1; end
          K_CMP:   begin we_m = 1'b1; wbit = cbit; adv = 1'b1; end
          K_MLOG:  begin we_m = 1'b1; wbit = mlog; adv = 1'b1; end
          K_MSET:  begin we_m = 1'b1; wbit = mset; adv = 1'b1; end
          K_RED:   begin red_upd = 1'b1; adv = 1'b1; end
          K_CPOP, K_FIRST: adv = 1'b1;
          K_IOTA:  begin we_e = 1'b1; wd = {23'b0, cnt}; adv = 1'b1; end
          K_ID:    begin we_e = 1'b1; wd = {23'b0, idx}; adv = 1'b1; end
          K_SLUP:  begin we_e = src[32] == 1'b0 && {24'b0, idx} >= {1'b0, off}; wd = Araw; adv = 1'b1; end
          K_SLDN, K_GATH: begin we_e = 1'b1; wd = avalid ? Araw : 32'b0; adv = 1'b1; end
          K_SL1UP: begin we_e = 1'b1; wd = (idx == 9'd0) ? Bv : Araw; adv = 1'b1; end
          K_SL1DN: begin we_e = 1'b1; wd = (idx == {1'b0, vl} - 9'd1) ? Bv : Araw; adv = 1'b1; end
          K_COMP:  begin we_e = m1b; wd = Araw; adv = 1'b1; end
          K_MVNR:  begin we_e = 1'b1; wd = Araw; adv = 1'b1; end
          K_MOVS:  begin we_e = 1'b1; wd = Bv; adv = 1'b1; end
          K_FEST:  begin we_e = 1'b1; wd = est_y; adv = 1'b1; end
          K_DIV:   div_start = 1'b1;
          K_FP, K_FCMP, K_FRED: fpu_start = 1'b1;
          K_LD, K_ST: begin
            if (misal) begin exc = 1'b1; exc_code = is_st ? 5'd6 : 5'd4; end
            else mreq = 1'b1;
          end
          default: go_fin = 1'b1;
        endcase
      end
      V_DIVW: if (div_done) begin we_e = 1'b1; wd = div_y; adv = 1'b1; end
      V_FPUW: if (fpu_done) begin
        if (k == K_FP)        begin we_e = 1'b1; wd = fres; end
        else if (k == K_FCMP) begin we_m = 1'b1; wbit = fpu_res[0] ^ fne; end
        adv = 1'b1;
      end
      V_MEMW: if (mack && k == K_LD) begin we_e = 1'b1; wd = ld_val; end
      V_FIN: if ((k == K_RED || k == K_FRED) && vl != 8'd0) begin
        we_e = 1'b1; w_idx = 9'd0; wd = acc;
        if (k == K_FRED && fusum && !any && acc_nan) wd = 32'h7FC0_0000;
      end
      default: ;
    endcase
  end

  // ---------------- vsetvl{i} ----------------
  logic [31:0] nvt; logic [31:0] avl; logic [7:0] nvl; logic nvill; logic [8:0] nvlmax;
  logic signed [3:0] nlm; logic [2:0] nsw; logic signed [4:0] nvl_l;
  always_comb begin
    if (ir[31] == 1'b0)          begin nvt = {21'b0, ir[30:20]}; avl = xs1; end            // vsetvli
    else if (ir[30])             begin nvt = {22'b0, ir[29:20]}; avl = {27'b0, vs1}; end   // vsetivli
    else                         begin nvt = xs2;                avl = xs1; end            // vsetvl
    nlm = {nvt[2], nvt[2:0]}; nsw = nvt[5:3];
    nvill = (nvt[31:8] != 24'b0) || nvt[2:0] == 3'b100 || nsw > 3'd2 ||
            (nlm < 0 && $signed({2'b0, nsw}) > 5'sd2 + nlm);       // SEW > ELEN * LMUL for fractional LMUL
    nvl_l  = 5'sd4 - $signed({2'b0, nsw}) + nlm;
    nvlmax = nvill ? 9'd0 : (9'd1 << nvl_l[2:0]);
    if (!ir[31] || !ir[30]) if (vd == 5'd0 && vs1 == 5'd0 && nvlmax != vlmax) begin nvill = 1'b1; nvlmax = 9'd0; end
    if (nvlmax == 9'd0)                                    nvl = 8'd0;
    else if (ir[31:30] == 2'b11)                           nvl = (avl > {23'b0, nvlmax}) ? nvlmax[7:0] : avl[7:0];
    else if (vd == 5'd0 && vs1 == 5'd0)                    nvl = vl;
    else if (vs1 == 5'd0)                                  nvl = nvlmax[7:0];
    else                                                   nvl = (avl > {23'b0, nvlmax}) ? nvlmax[7:0] : avl[7:0];
  end

  // =====================================================================================
  // Outputs to the core at completion
  // =====================================================================================
  always_comb begin
    done = st == V_FIN;
    x_we = 1'b0; x_val = 32'b0; f_we = 1'b0; f_val = 64'b0;
    if (done) unique case (k)
      K_CFG:   begin x_we = 1'b1; x_val = {24'b0, nvl}; end
      K_MVXS:  begin x_we = 1'b1; x_val = (sew_l == 2'd0) ? {{24{Araw[7]}}, Araw[7:0]} :
                                          (sew_l == 2'd1) ? {{16{Araw[15]}}, Araw[15:0]} : Araw; end
      K_CPOP:  begin x_we = 1'b1; x_val = {23'b0, cnt}; end
      K_FIRST: begin x_we = 1'b1; x_val = found ? {23'b0, first} : 32'hFFFF_FFFF; end
      K_FMVFS: begin f_we = 1'b1; f_val = {BOX, Araw}; end
      default: ;
    endcase
    fflags   = (done && k == K_FRED && fusum && !any && vl != 8'd0 && acc_snan) ? (fl | 5'b10000) : fl;
    fs_dirty = done && (fflags != 5'b0 || f_we);
    vs_dirty = (done && k != K_CFG) || (csr_we && csr_hit) || exc || mfault;
    ff_ok    = ldff && idx != 9'd0;
  end

  // ---------------- vector CSRs ----------------
  always_comb begin
    csr_hit = 1'b1; csr_rdata = 32'b0;
    unique case (csr_addr)
      12'h008: csr_rdata = {25'b0, vstart};
      12'h009: csr_rdata = {31'b0, vxsat};
      12'h00A: csr_rdata = {30'b0, vxrm};
      12'h00F: csr_rdata = {29'b0, vxrm, vxsat};
      12'hC20: csr_rdata = {24'b0, vl};
      12'hC21: csr_rdata = vtype;
      12'hC22: csr_rdata = 32'd16;                     // vlenb
      default: csr_hit = 1'b0;
    endcase
    csr_illegal = vs == 2'b00 || (csr_addr[11:10] == 2'b11 && csr_wr_intent);
  end

  // =====================================================================================
  // State update
  // =====================================================================================
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      st <= V_IDLE; vl <= 8'd0; vtype <= 32'h8000_0000; vstart <= 7'd0; vxrm <= 2'd0; vxsat <= 1'b0;
      idx <= 9'd0; fld <= 3'd0; cnt <= 9'd0; first <= 9'd0; found <= 1'b0; any <= 1'b0; acc <= 32'b0; fl <= 5'b0;
    end else begin
      // register file writes
      if (we_e) begin
                           vrf[d_ad[8:0]]         <= wd[7:0];
        if (w_l != 2'd0)   vrf[d_ad[8:0] + 9'd1]  <= wd[15:8];
        if (w_l == 2'd2) begin vrf[d_ad[8:0] + 9'd2] <= wd[23:16]; vrf[d_ad[8:0] + 9'd3] <= wd[31:24]; end
      end
      if (we_m) vrf[md_ad] <= md_new;
      // vector CSR writes (from CSR instructions)
      if (csr_we && csr_hit) unique case (csr_addr)
        12'h008: vstart <= csr_wdata[6:0];
        12'h009: vxsat  <= csr_wdata[0];
        12'h00A: vxrm   <= csr_wdata[1:0];
        12'h00F: begin vxrm <= csr_wdata[2:1]; vxsat <= csr_wdata[0]; end
        default: ;
      endcase
      if (we_e && k == K_INT && sat) vxsat <= 1'b1;

      unique case (st)
        V_IDLE: if (start) begin
          st <= V_RUN; fld <= 3'd0; cnt <= 9'd0; found <= 1'b0; any <= 1'b0; fl <= 5'b0; first <= 9'd0;
          idx <= (k == K_LD || k == K_ST) ? {2'b0, vstart} : 9'd0;
          acc <= bidx;                                                       // vs1[0] (idx is 0 here)
        end
        V_RUN: begin
          if (exc) begin st <= V_IDLE; vstart <= idx[6:0]; idx <= 9'd0; end
          else if (go_fin) st <= V_FIN;
          else if (mreq) st <= V_MEMW;
          else if (div_start) st <= V_DIVW;
          else if (fpu_start) st <= V_FPUW;
          if (adv) idx <= idx + 9'd1;
          if (adv && active && idx < evl) unique case (k)
            K_RED:   begin acc <= r[31:0]; any <= 1'b1; end
            K_CPOP:  if (m2b) cnt <= cnt + 9'd1;
            K_FIRST: if (m2b && !found) begin found <= 1'b1; first <= idx; end
            K_MSET:  if (m2b) found <= 1'b1;
            K_IOTA:  if (m2b) cnt <= cnt + 9'd1;
            K_COMP:  if (m1b) cnt <= cnt + 9'd1;
            K_FEST:  fl <= fl | est_fl;
            default: ;
          endcase
        end
        V_DIVW: if (div_done) begin idx <= idx + 9'd1; st <= V_RUN; end
        V_FPUW: if (fpu_done) begin
          idx <= idx + 9'd1; st <= V_RUN; fl <= fl | fres_fl;
          if (k == K_FRED) begin acc <= fpu_res[31:0]; any <= 1'b1; end
        end
        V_MEMW: begin
          if (ff_cut) begin vl <= idx[7:0]; st <= V_FIN; end
          else if (mfault) begin st <= V_IDLE; vstart <= idx[6:0]; idx <= 9'd0; end
          else if (mack) begin
            st <= V_RUN;
            if (fld == nfm1[2:0]) begin fld <= 3'd0; idx <= idx + 9'd1; end
            else fld <= fld + 3'd1;
          end
        end
        V_FIN: begin
          st <= V_IDLE; vstart <= 7'd0; idx <= 9'd0;
          if (k == K_CFG) begin vl <= nvl; vtype <= nvill ? 32'h8000_0000 : nvt; end
        end
        default: st <= V_IDLE;
      endcase
    end
  end
endmodule
