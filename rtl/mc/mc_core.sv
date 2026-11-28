// mc_core.sv : multi-cycle RV32IMAFDC_Zicsr_Zifencei_Zba_Zbb_Zbc_Zbs_Zicond_Zve32f_Zvl128b core
// with M, S and U privilege modes, Sv32 virtual memory and 16-entry PMP.
//
// One memory port (instructions and data share it), so every instruction
// takes several clocks: fetch (1-2 accesses), execute, and for loads,
// stores and atomics one or two more accesses. Each access to a virtual
// address in S/U mode first walks the Sv32 page table (no TLB: every access
// walks; Volume 4 adds one). Memory reads are combinational.
//
//   FETCH  -> ACCESS(IF1) [-> ACCESS(IF2)] -> EXEC -> FETCH
//                                              |-> ACCESS(LOAD/STORE/LR/SC/AMO) [-> AMOW] -> FETCH
//                                              |-> DIV (33 clocks) -> FETCH
//                                              |-> FPU (1-60 clocks) -> FETCH
//                                              |-> VEC <-> ACCESS(VLOAD/VSTORE), one per element -> FETCH
//   ACCESS -> WALK -> WALK -> ACCESS   whenever translation is on and not done yet
module mc_core #(parameter logic [31:0] RESET_PC = 32'h8000_0000,
                                    parameter int TLB_N = 0,      // TLB entries; 0 = walk on every access
                                    parameter logic [31:0] HARTID = 32'd0,     // mhartid (multi-core, Volume 5)
                                    // RISC-V External Debug Support 0.13 (Volume 6): where the Debug Module's
                                    // park loop and its exception entry are (PULP riscv-dbg at base 0)
                                    parameter logic [31:0] DM_HALT = 32'h0000_0800,
                                    parameter logic [31:0] DM_EXC  = 32'h0000_0808,
                                    parameter int NTRIG = 2) (   // Sdtrig address triggers (mcontrol, type 2)
  input  logic        clk, rst_n,
  // single memory port
  output logic [31:0] mem_addr,
  output logic [31:0] mem_wdata,
  output logic [3:0]  mem_wstrb,     // non-zero: write these bytes
  output logic        mem_read,
  input  logic [31:0] mem_rdata,
  input  logic        mem_err,       // nothing at this physical address
  input  logic        mem_ready,     // the access completes this clock (tie to 1 for zero-wait memory)
  // multi-core support (Volume 5); a single-core system ties resv_kill to 0 and leaves the outputs open
  output logic        mem_lock,      // an AMO is between its read and its write: the cache must keep the line
  output logic        mem_atomic,    // this access is the data access of an LR, SC or AMO (for checkers)
  output logic [1:0]  mem_boff,      // byte offset of a data access (mem_addr is word-aligned): device reads
  output logic        resv_valid_o,  // the LR/SC reservation, so the cache can watch its line
  output logic [31:0] resv_addr_o,
  input  logic        resv_kill,     // another hart took the reserved line (or it left the cache): drop it
  // store buffer support (Volume 6); a system without a store buffer ties fence_ready to 1
  output logic        mem_fence,     // a FENCE or SYSTEM instruction is in EXEC: earlier stores must be visible
  input  logic        fence_ready,   // ... they are (the store buffer is empty)
  // interrupts and time
  input  logic        mtip, msip, meip, seip,
  input  logic        ssip_set, ssip_clr,     // platform supervisor software interrupt (e.g. ACLINT SSWI)
  input  logic [63:0] mtime,
  // debug (Volume 6): halt request from the Debug Module (level); tie to 0 without one
  input  logic        debug_req,
  output logic        debug_mode,
  output logic [31:0] insn,          // the instruction being executed (for monitors; replaces hierarchical refs)
  // retirement trace (for the testbench / co-simulation)
  output logic        retire,
  output logic [31:0] retire_pc,
  output logic [31:0] retire_insn
);
  `include "mc_defs.svh"
  `include "fpu_defs.svh"
  typedef enum logic [2:0] {S_FETCH, S_ACCESS, S_WALK, S_EXEC, S_DIV, S_AMOW, S_FPU, S_VEC} state_t;
  typedef enum logic [3:0] {K_IF1, K_IF2, K_LOAD, K_STORE, K_LR, K_SC, K_AMO, K_FLOAD, K_FSTORE,
                            K_VLOAD, K_VSTORE} kind_t;
  state_t state;
  kind_t  kind;

  logic [31:0] pc, ir, vaddr, paddr, pte_addr, amo_old;
  logic [15:0] ir_lo;              // first half of a 32-bit instruction that straddles a word
  logic        ilen2;              // current instruction is compressed
  logic        c_illegal;          // compressed encoding has no expansion
  logic        xlated;             // paddr is valid for vaddr
  logic        lvl;                // page-walk level: 1 = root table, 0 = leaf table
  logic        resv_valid;         // LR/SC reservation
  logic [31:0] resv_addr;
  logic        half2;              // FLD/FSD: second 32-bit half (the memory port is 32 bits)
  logic [31:0] fp_lo;              // FLD: first half

  // ---------------- register file ----------------
  logic [31:0] x [1:31];
  wire  [4:0]  rs1 = ir[19:15], rs2 = ir[24:20], rd = ir[11:7];
  wire  [31:0] r1 = (rs1 == 5'd0) ? 32'b0 : x[rs1];
  wire  [31:0] r2 = (rs2 == 5'd0) ? 32'b0 : x[rs2];
  logic        rd_we;
  logic [31:0] rd_val;
  always_ff @(posedge clk) if (rd_we && rd != 5'd0) x[rd] <= rd_val;

  // ---------------- floating-point registers (F, D): 32 x 64 bits ----------------
  logic [63:0] f [0:31];
  wire  [4:0]  rs3 = ir[31:27];
  wire  [63:0] fr1 = f[rs1], fr2 = f[rs2], fr3 = f[rs3];
  logic        f_we;
  logic [63:0] f_val;
  always_ff @(posedge clk) if (f_we) f[rd] <= f_val;

  // ---------------- privileged state ----------------
  logic [1:0]  priv, st_mpp;
  logic        st_mprv, st_sum, st_mxr, st_tvm, st_tw, st_tsr, satp_mode;
  logic [21:0] satp_ppn;
  logic [8*16-1:0]  pmpcfg;    // 16 entries, flattened
  logic [32*16-1:0] pmpaddr;
  logic        csr_we, csr_wr_intent, csr_illegal, csr_illegal_s, irq_pending;
  logic [31:0] csr_rdata_s;
  logic [31:0] csr_wdata, csr_rdata, trap_target, ret_target;
  logic [4:0]  irq_code;
  logic        trap, trap_irq, do_mret, do_sret;
  // debug mode state (External Debug Support 0.13, chapter 4)
  logic        dmode, step_done;
  logic        dcsr_ebreakm, dcsr_ebreaks, dcsr_ebreaku, dcsr_stepie, dcsr_step;
  logic [2:0]  dcsr_cause;
  logic [1:0]  dcsr_prv;
  logic [31:0] dpc, dscratch0, dscratch1;
  logic        dbg_enter, dbg_exc, dbg_ret;   // this clock: enter debug mode / exception in debug mode / DRET
  logic [2:0]  dbg_cause;
  assign debug_mode = dmode;
  assign insn = ir;
  // trigger module: NTRIG address-match triggers (Sdtrig mcontrol, type 2). Per trigger: enabled (type 2),
  // dmode (only debug mode may write it), action (0 = breakpoint exception, 1 = enter debug mode),
  // match (0 equal, 2 >=, 3 <), privilege enables m/s/u, execute/store/load; tdata2 = the address.
  localparam int TW = (NTRIG > 1) ? $clog2(NTRIG) : 1;
  logic [TW-1:0] tsel;
  logic [NTRIG-1:0] t_on, t_dmode, t_act, t_m, t_s, t_u, t_x, t_st, t_ld;
  logic [NTRIG-1:0][1:0]  t_match;     // packed: synthesises as plain flops (no memory inference)
  logic [NTRIG-1:0][31:0] t_addr;
  // tdata1 always reads type 2: a trigger that exists but is disabled has all its enables clear (type 0 would
  // tell the debugger there is no trigger at this tselect: OpenOCD stops counting there)
  function automatic logic [31:0] tdata1_rd(input logic [TW-1:0] k);
    return {4'd2, t_dmode[k], 6'd0, 1'b0, 1'b0, 1'b0, 2'b00, 3'b000, t_act[k], 1'b0, 2'b00, t_match[k],
            t_m[k], 1'b0, t_s[k], t_u[k], t_x[k], t_st[k], t_ld[k]};
  endfunction
  function automatic logic t_cmp(input logic [1:0] m, input logic [31:0] a, input logic [31:0] t);
    unique case (m)
      2'd0: return a == t;
      2'd2: return a >= t;
      2'd3: return a < t;
      default: return 1'b0;
    endcase
  endfunction
  // which triggers fire for this instruction: execute on its pc, load/store on its address (before the access)
  logic        trig_fire, trig_dbg;
  logic [31:0] da;                     // data address of this instruction (load, store or AMO)
  logic        is_ld, is_st;
  always_comb begin
    da = (cls == C_STORE || cls == C_FSTORE) ? st_addr : (cls == C_AMO) ? r1 : ld_addr;
    is_ld = cls == C_LOAD || cls == C_FLOAD || (cls == C_AMO && f5 == 5'b00010);
    is_st = cls == C_STORE || cls == C_FSTORE || (cls == C_AMO && f5 != 5'b00010);
    trig_fire = 1'b0; trig_dbg = 1'b0;
    if (!dmode)
      for (int k = 0; k < NTRIG; k++)
        if (t_on[k] && ((priv == 2'd3 && t_m[k]) || (priv == 2'd1 && t_s[k]) || (priv == 2'd0 && t_u[k])) &&
            ((t_x[k] && t_cmp(t_match[k], pc, t_addr[k])) || (t_ld[k] && is_ld && t_cmp(t_match[k], da, t_addr[k])) ||
             (t_st[k] && is_st && t_cmp(t_match[k], da, t_addr[k])))) begin
          trig_fire = 1'b1; if (t_act[k]) trig_dbg = 1'b1;
        end
  end
  logic [4:0]  trap_code;
  logic [31:0] trap_tval;
  logic [2:0]  frm;
  logic [1:0]  fs, vs;
  logic        vs_dirty;
  logic [4:0]  fp_flags_set;
  logic        fp_dirty;

  // ---- performance events, counted by mhpmcounter3-6 when mhpmevent selects them ----
  //   1 instruction-fetch wait cycle   2 data-access wait cycle   3 load done   4 store done
  //   5 control transfer retired (branch, jal, jalr)   6 atomic access done (LR, SC, AMO)   7 trap taken   8 fence wait cycle
  logic [8:1] hpm_ev;

  mc_csr #(.HARTID(HARTID)) u_csr (
    .clk, .rst_n, .addr(ir[31:20]), .we(csr_we), .wr_intent(csr_wr_intent), .wdata(csr_wdata),
    .rdata(csr_rdata_s), .illegal(csr_illegal_s),
    .trap, .trap_irq, .trap_code, .trap_tval, .trap_epc(pc), .trap_target,
    .mret(do_mret), .sret(do_sret), .ret_target,
    .dbg_enter, .dbg_ret, .dbg_prv(dcsr_prv),
    .mtip, .msip, .meip, .seip_ext(seip), .ssip_set, .ssip_clr, .irq_pending, .irq_code,
    .instret(retire), .hpm_ev, .mtime,
    .priv, .st_mprv, .st_sum, .st_mxr, .st_tvm, .st_tw, .st_tsr, .st_mpp,
    .satp_mode, .satp_ppn, .frm_o(frm), .fs_o(fs), .fflags_set(fp_flags_set), .fs_dirty(fp_dirty),
    .vs_o(vs), .vs_dirty,
    .pmpcfg_o(pmpcfg), .pmpaddr_o(pmpaddr));

  // ---------------- decode ----------------
  localparam logic [6:0] OP_LUI = 7'b0110111, OP_AUIPC = 7'b0010111, OP_JAL = 7'b1101111,
                         OP_JALR = 7'b1100111, OP_BRANCH = 7'b1100011, OP_LOAD = 7'b0000011,
                         OP_STORE = 7'b0100011, OP_IMM = 7'b0010011, OP_REG = 7'b0110011,
                         OP_FENCE = 7'b0001111, OP_SYSTEM = 7'b1110011, OP_AMO = 7'b0101111,
                         OP_LOADFP = 7'b0000111, OP_STOREFP = 7'b0100111, OP_MADD = 7'b1000011,
                         OP_MSUB = 7'b1000111, OP_NMSUB = 7'b1001011, OP_NMADD = 7'b1001111,
                         OP_FP = 7'b1010011, OP_V = 7'b1010111;
  wire [6:0] opcode = ir[6:0];
  wire [2:0] f3 = ir[14:12];
  wire [6:0] f7 = ir[31:25];
  wire [4:0] f5 = ir[31:27];

  wire [31:0] imm_i = {{20{ir[31]}}, ir[31:20]};
  wire [31:0] imm_s = {{20{ir[31]}}, ir[31:25], ir[11:7]};
  wire [31:0] imm_b = {{19{ir[31]}}, ir[31], ir[7], ir[30:25], ir[11:8], 1'b0};
  wire [31:0] imm_u = {ir[31:12], 12'b0};
  wire [31:0] imm_j = {{11{ir[31]}}, ir[31], ir[19:12], ir[20], ir[30:21], 1'b0};

  typedef enum logic [4:0] {C_ALU, C_LUI, C_AUIPC, C_JAL, C_JALR, C_BRANCH, C_LOAD, C_STORE,
                            C_AMO, C_DIV, C_CSR, C_ECALL, C_EBREAK, C_XRET, C_NOP, C_SFENCE,
                            C_FP, C_FLOAD, C_FSTORE, C_VEC, C_DRET} cls_t;
  cls_t    cls;
  logic [5:0] aop;
  logic    use_imm, illegal;

  always_comb begin
    cls = C_ALU; aop = A_ADD; use_imm = 1'b0; illegal = 1'b0;
    unique case (opcode)
      OP_LUI:    cls = C_LUI;
      OP_AUIPC:  cls = C_AUIPC;
      OP_JAL:    cls = C_JAL;
      OP_JALR:   begin cls = C_JALR;   illegal = (f3 != 3'b000); end
      OP_BRANCH: begin cls = C_BRANCH; illegal = (f3 == 3'b010 || f3 == 3'b011); end
      OP_LOAD:   begin cls = C_LOAD;   illegal = (f3 == 3'b011 || f3 == 3'b110 || f3 == 3'b111); end
      OP_STORE:  begin cls = C_STORE;  illegal = (f3 > 3'b010); end
      OP_IMM: begin
        use_imm = 1'b1;
        unique case (f3)
          3'b000: aop = A_ADD;  3'b010: aop = A_SLT;  3'b011: aop = A_SLTU;
          3'b100: aop = A_XOR;  3'b110: aop = A_OR;   3'b111: aop = A_AND;
          3'b001: unique case (f7)                                  // left-side shifts and Zbb unary
            7'b0000000: aop = A_SLL;
            7'b0100100: aop = A_BCLR;
            7'b0110100: aop = A_BINV;
            7'b0010100: aop = A_BSET;
            7'b0110000: unique case (rs2)
                          5'b00000: aop = A_CLZ;   5'b00001: aop = A_CTZ;   5'b00010: aop = A_CPOP;
                          5'b00100: aop = A_SEXTB; 5'b00101: aop = A_SEXTH;
                          default:  illegal = 1'b1;
                        endcase
            default: illegal = 1'b1;
          endcase
          default: unique case (f7)                                 // 101: right-side shifts
            7'b0000000: aop = A_SRL;
            7'b0100000: aop = A_SRA;
            7'b0110000: aop = A_ROR;
            7'b0100100: aop = A_BEXT;
            7'b0010100: begin aop = A_ORCB; illegal = (rs2 != 5'b00111); end
            7'b0110100: begin aop = A_REV8; illegal = (rs2 != 5'b11000); end
            default: illegal = 1'b1;
          endcase
        endcase
      end
      OP_REG: begin
        unique case ({f7, f3})
          {7'b0000000, 3'b000}: aop = A_ADD;   {7'b0100000, 3'b000}: aop = A_SUB;
          {7'b0000000, 3'b001}: aop = A_SLL;   {7'b0000000, 3'b010}: aop = A_SLT;
          {7'b0000000, 3'b011}: aop = A_SLTU;  {7'b0000000, 3'b100}: aop = A_XOR;
          {7'b0000000, 3'b101}: aop = A_SRL;   {7'b0100000, 3'b101}: aop = A_SRA;
          {7'b0000000, 3'b110}: aop = A_OR;    {7'b0000000, 3'b111}: aop = A_AND;
          {7'b0000001, 3'b000}: aop = A_MUL;   {7'b0000001, 3'b001}: aop = A_MULH;
          {7'b0000001, 3'b010}: aop = A_MULHSU;{7'b0000001, 3'b011}: aop = A_MULHU;
          {7'b0000001, 3'b100}, {7'b0000001, 3'b101},
          {7'b0000001, 3'b110}, {7'b0000001, 3'b111}: cls = C_DIV;
          {7'b0010000, 3'b010}: aop = A_SH1ADD;{7'b0010000, 3'b100}: aop = A_SH2ADD;
          {7'b0010000, 3'b110}: aop = A_SH3ADD;
          {7'b0100000, 3'b111}: aop = A_ANDN;  {7'b0100000, 3'b110}: aop = A_ORN;
          {7'b0100000, 3'b100}: aop = A_XNOR;
          {7'b0000101, 3'b001}: aop = A_CLMUL; {7'b0000101, 3'b010}: aop = A_CLMULR;
          {7'b0000101, 3'b011}: aop = A_CLMULH;
          {7'b0000101, 3'b100}: aop = A_MIN;   {7'b0000101, 3'b101}: aop = A_MINU;
          {7'b0000101, 3'b110}: aop = A_MAX;   {7'b0000101, 3'b111}: aop = A_MAXU;
          {7'b0000100, 3'b100}: begin aop = A_ZEXTH; illegal = (rs2 != 5'b0); end
          {7'b0110000, 3'b001}: aop = A_ROL;   {7'b0110000, 3'b101}: aop = A_ROR;
          {7'b0100100, 3'b001}: aop = A_BCLR;  {7'b0100100, 3'b101}: aop = A_BEXT;
          {7'b0110100, 3'b001}: aop = A_BINV;  {7'b0010100, 3'b001}: aop = A_BSET;
          {7'b0000111, 3'b101}: aop = A_CZEQZ; {7'b0000111, 3'b111}: aop = A_CZNEZ;
          default: illegal = 1'b1;
        endcase
      end
      OP_AMO: begin
        cls = C_AMO;
        unique case (f5)
          5'b00010, 5'b00011, 5'b00001, 5'b00000, 5'b00100, 5'b01100,
          5'b01000, 5'b10000, 5'b10100, 5'b11000, 5'b11100: illegal = (f3 != 3'b010);
          default: illegal = 1'b1;
        endcase
        if (f5 == 5'b00010 && rs2 != 5'b0) illegal = 1'b1;          // LR has no rs2
      end
      OP_FENCE:  begin cls = C_NOP; illegal = (f3 > 3'b001); end    // FENCE, FENCE.I (no caches)
      OP_LOADFP:  if (vec_is) begin cls = C_VEC; illegal = vec_illegal; end
                  else begin cls = C_FLOAD;  illegal = (f3 != 3'b010 && f3 != 3'b011) || fs == 2'b00; end
      OP_STOREFP: if (vec_is) begin cls = C_VEC; illegal = vec_illegal; end
                  else begin cls = C_FSTORE; illegal = (f3 != 3'b010 && f3 != 3'b011) || fs == 2'b00; end
      OP_V:       begin cls = C_VEC; illegal = vec_illegal; end
      OP_MADD, OP_MSUB, OP_NMSUB, OP_NMADD, OP_FP: begin cls = C_FP; illegal = fp_illegal; end
      OP_SYSTEM: begin
        if (f3 == 3'b000) begin
          unique casez (ir[31:7])
            25'b0000000_00000_00000_000_00000: cls = C_ECALL;
            25'b0000000_00001_00000_000_00000: cls = C_EBREAK;
            25'b0011000_00010_00000_000_00000: begin cls = C_XRET; illegal = (priv != 2'd3); end         // MRET
            25'b0001000_00010_00000_000_00000: begin cls = C_XRET;                                      // SRET
                                                     illegal = (priv == 2'd0) || (priv == 2'd1 && st_tsr); end
            25'b0001000_00101_00000_000_00000: cls = C_NOP;                                             // WFI
            25'b0111101_10010_00000_000_00000: begin cls = C_DRET; illegal = !dmode; end                // DRET
            25'b0001001_?????_?????_000_00000: begin cls = C_SFENCE;                                    // SFENCE.VMA
                                                     illegal = (priv == 2'd0) || (priv == 2'd1 && st_tvm); end
            default: illegal = 1'b1;
          endcase
        end else if (f3 == 3'b100) illegal = 1'b1;
        else begin cls = C_CSR; illegal = csr_illegal; end
      end
      default: illegal = 1'b1;
    endcase
  end

  // ---------------- floating-point decode ----------------
  logic [4:0] fp_op;
  logic       fp_int_src, fp_int_dst, fp_uns, fp_illegal, fp_use_rm;
  wire  [2:0] fp_rm = (f3 == 3'b111) ? frm : f3;          // DYN: the rounding mode in fcsr
  always_comb begin
    fp_op = F_ADD; fp_int_src = 1'b0; fp_int_dst = 1'b0; fp_uns = 1'b0; fp_illegal = ir[26]; // H, Q: no
    fp_use_rm = 1'b1;
    unique case (opcode)
      OP_MADD:  fp_op = F_MADD;
      OP_MSUB:  fp_op = F_MSUB;
      OP_NMSUB: fp_op = F_NMSUB;
      OP_NMADD: fp_op = F_NMADD;
      default: unique case (ir[31:27])
        5'b00000: fp_op = F_ADD;
        5'b00001: fp_op = F_SUB;
        5'b00010: fp_op = F_MUL;
        5'b00011: fp_op = F_DIV;
        5'b01011: begin fp_op = F_SQRT; if (rs2 != 5'd0) fp_illegal = 1'b1; end
        5'b00100: begin fp_use_rm = 1'b0;
                    if (f3 == 3'b000) fp_op = F_SGNJ; else if (f3 == 3'b001) fp_op = F_SGNJN;
                    else if (f3 == 3'b010) fp_op = F_SGNJX; else fp_illegal = 1'b1; end
        5'b00101: begin fp_use_rm = 1'b0;
                    if (f3 == 3'b000) fp_op = F_MIN; else if (f3 == 3'b001) fp_op = F_MAX; else fp_illegal = 1'b1; end
        5'b01000: begin fp_op = F_F2F; if (rs2 != {4'b0, !ir[25]}) fp_illegal = 1'b1; end   // S<-D or D<-S
        5'b10100: begin fp_use_rm = 1'b0; fp_int_dst = 1'b1;
                    if (f3 == 3'b010) fp_op = F_EQ; else if (f3 == 3'b001) fp_op = F_LT;
                    else if (f3 == 3'b000) fp_op = F_LE; else fp_illegal = 1'b1; end
        5'b11000: begin fp_op = F_F2I; fp_int_dst = 1'b1; fp_uns = rs2[0]; if (rs2[4:1] != 4'd0) fp_illegal = 1'b1; end
        5'b11010: begin fp_op = F_I2F; fp_int_src = 1'b1; fp_uns = rs2[0]; if (rs2[4:1] != 4'd0) fp_illegal = 1'b1; end
        5'b11100: begin fp_use_rm = 1'b0; fp_int_dst = 1'b1;
                    if (rs2 != 5'd0) fp_illegal = 1'b1;
                    if (f3 == 3'b000 && !ir[25]) fp_op = F_MVXF; else if (f3 == 3'b001) fp_op = F_CLASS;
                    else fp_illegal = 1'b1; end
        5'b11110: begin fp_use_rm = 1'b0; fp_int_src = 1'b1; fp_op = F_MVFX;
                    if (rs2 != 5'd0 || f3 != 3'b000 || ir[25]) fp_illegal = 1'b1; end
        default: fp_illegal = 1'b1;
      endcase
    endcase
    if (fp_use_rm && fp_rm > 3'd4) fp_illegal = 1'b1;     // reserved rounding mode (static or in frm)
    if (fs == 2'b00) fp_illegal = 1'b1;                    // FPU switched off in mstatus.FS
  end

  logic        fpu_start, fpu_busy, fpu_done;
  logic [63:0] fpu_result;
  logic [4:0]  fpu_flags;
  // The vector unit borrows the FPU in S_VEC (single precision, one element per operation).
  logic        v_fpu_start, v_fpu_uns;
  logic [4:0]  v_fpu_op;
  logic [2:0]  v_fpu_rm;
  logic [63:0] v_fpu_a, v_fpu_b, v_fpu_c;
  wire         in_vec = state == S_VEC;
  fpu u_fpu (.clk, .rst_n, .start(fpu_start || v_fpu_start),
             .op(in_vec ? v_fpu_op : fp_op), .fmt(in_vec ? 1'b0 : ir[25]), .rm(in_vec ? v_fpu_rm : fp_rm),
             .iunsigned(in_vec ? v_fpu_uns : fp_uns), .iw64(1'b0),
             .a(in_vec ? v_fpu_a : fp_int_src ? {32'b0, r1} : fr1), .b(in_vec ? v_fpu_b : fr2), .c(in_vec ? v_fpu_c : fr3),
             .busy(fpu_busy), .done(fpu_done), .result(fpu_result), .flags(fpu_flags));

  // ---------------- vector unit (Zve32f, VLEN = 128) ----------------
  logic        vec_is, vec_illegal, vec_done, vec_x_we, vec_f_we, vec_fs_dirty, vec_vs_dirty;
  logic        vec_exc, vec_mreq, vec_mwrite, vec_ff_ok, vec_mack, vec_mfault, vec_ff_cut;
  logic        vcsr_hit, vcsr_illegal;
  logic [31:0] vec_x_val, vec_exc_tval, vec_maddr, vec_mwdata, vcsr_rdata;
  logic [63:0] vec_f_val;
  logic [4:0]  vec_fflags, vec_exc_code;
  logic [3:0]  vec_mstrb;
  mc_vec u_vec (
    .clk, .rst_n, .ir, .xs1(r1), .xs2(r2), .fs1(fr1), .frm, .fs, .vs,
    .is_vec(vec_is), .illegal(vec_illegal),
    .start(state == S_EXEC && cls == C_VEC && !illegal && !c_illegal),
    .done(vec_done), .x_we(vec_x_we), .x_val(vec_x_val), .f_we(vec_f_we), .f_val(vec_f_val),
    .fflags(vec_fflags), .fs_dirty(vec_fs_dirty), .vs_dirty(vec_vs_dirty),
    .exc(vec_exc), .exc_code(vec_exc_code), .exc_tval(vec_exc_tval),
    .mreq(vec_mreq), .mwrite(vec_mwrite), .maddr(vec_maddr), .mwdata(vec_mwdata), .mstrb(vec_mstrb),
    .ff_ok(vec_ff_ok), .mack(vec_mack), .mrdata(mem_rdata), .mfault(vec_mfault), .ff_cut(vec_ff_cut),
    .fpu_start(v_fpu_start), .fpu_op(v_fpu_op), .fpu_rm(v_fpu_rm), .fpu_uns(v_fpu_uns),
    .fpu_a(v_fpu_a), .fpu_b(v_fpu_b), .fpu_c(v_fpu_c),
    .fpu_done(fpu_done && in_vec), .fpu_res(fpu_result), .fpu_flags(fpu_flags),
    .csr_addr(ir[31:20]), .csr_we(csr_we), .csr_wr_intent(csr_wr_intent), .csr_wdata(csr_wdata),
    .csr_hit(vcsr_hit), .csr_rdata(vcsr_rdata), .csr_illegal(vcsr_illegal));
  // debug CSRs (dcsr 7B0, dpc 7B1, dscratch0/1 7B2/7B3) live here, in the core: only legal in debug mode
  wire        dcsr_hit = ir[31:22] == 10'b0111_1011_00;     // 0x7B0 - 0x7B3
  logic [31:0] dbg_rdata;
  always_comb
    unique case (ir[21:20])
      2'd0: dbg_rdata = {4'd4, 12'b0, dcsr_ebreakm, 1'b0, dcsr_ebreaks, dcsr_ebreaku, dcsr_stepie,
                         2'b00, dcsr_cause, 1'b0, 1'b1, 1'b0, dcsr_step, dcsr_prv};   // xdebugver 4, mprven 1
      2'd1: dbg_rdata = dpc;
      2'd2: dbg_rdata = dscratch0;
      default: dbg_rdata = dscratch1;
    endcase
  // trigger module CSRs (Sdtrig): tselect 7A0, tdata1 7A1, tdata2 7A2, tdata3 7A3 (reads 0), tinfo 7A4
  wire        trig_hit_csr = ir[31:23] == 9'b0111_1010_0 && ir[22:20] <= 3'd4;   // 0x7A0 - 0x7A4
  logic [31:0] trig_rdata;
  always_comb
    unique case (ir[22:20])
      3'd0: trig_rdata = 32'(tsel);
      3'd1: trig_rdata = tdata1_rd(tsel);
      3'd2: trig_rdata = t_addr[tsel];
      3'd4: trig_rdata = 32'h0000_0004;                    // tinfo: only type 2 (mcontrol)
      default: trig_rdata = 32'h0;
    endcase
  assign csr_rdata   = dcsr_hit ? dbg_rdata : trig_hit_csr ? trig_rdata : vcsr_hit ? vcsr_rdata : csr_rdata_s;
  assign csr_illegal = dcsr_hit ? !dmode : trig_hit_csr ? (priv != 2'd3) : vcsr_hit ? vcsr_illegal : csr_illegal_s;

  // ---------------- execute ----------------
  logic [31:0] alu_y;
  mc_alu u_alu (.op(aop), .a(r1), .b(use_imm ? imm_i : r2), .y(alu_y));

  logic br_take;
  always_comb
    unique case (f3)
      3'b000: br_take = (r1 == r2);
      3'b001: br_take = (r1 != r2);
      3'b100: br_take = $signed(r1) < $signed(r2);
      3'b101: br_take = $signed(r1) >= $signed(r2);
      3'b110: br_take = r1 < r2;
      default: br_take = r1 >= r2;
    endcase

  wire [31:0] pc_next_seq = pc + (ilen2 ? 32'd2 : 32'd4);
  wire [31:0] ld_addr = r1 + imm_i;
  wire [31:0] st_addr = r1 + imm_s;

  // CSR read-modify-write value; CSRRS/C with rs1=x0 (or zimm=0) do not write.
  wire [31:0] csr_src = f3[2] ? {27'b0, rs1} : r1;
  assign csr_wr_intent = (f3[1:0] == 2'b01) || (rs1 != 5'd0);
  always_comb
    unique case (f3[1:0])
      2'b01:   csr_wdata = csr_src;
      2'b10:   csr_wdata = csr_rdata | csr_src;
      default: csr_wdata = csr_rdata & ~csr_src;
    endcase

  // divider
  logic div_start, div_busy, div_done;
  logic [31:0] div_y;
  mc_div u_div (.clk, .rst_n, .start(div_start), .kind(f3[1:0]), .a(r1), .b(r2),
                .busy(div_busy), .done(div_done), .result(div_y));

  // AMO arithmetic on the old memory value
  logic [31:0] amo_new;
  always_comb
    unique case (f5)
      5'b00001: amo_new = r2;                                                // SWAP
      5'b00000: amo_new = amo_old + r2;                                      // ADD
      5'b00100: amo_new = amo_old ^ r2;                                      // XOR
      5'b01100: amo_new = amo_old & r2;                                      // AND
      5'b01000: amo_new = amo_old | r2;                                      // OR
      5'b10000: amo_new = ($signed(amo_old) < $signed(r2)) ? amo_old : r2;   // MIN
      5'b10100: amo_new = ($signed(amo_old) < $signed(r2)) ? r2 : amo_old;   // MAX
      5'b11000: amo_new = (amo_old < r2) ? amo_old : r2;                     // MINU
      default:  amo_new = (amo_old < r2) ? r2 : amo_old;                     // MAXU
    endcase

  // ---------------- memory access path ----------------
  // Effective privilege: fetches use priv; data uses MPP when MPRV is set in M mode.
  wire        is_fetch = (kind == K_IF1) || (kind == K_IF2);
  wire [1:0]  eff_priv = (!is_fetch && st_mprv && priv == 2'd3) ? st_mpp : priv;
  wire        need_xlate = satp_mode && eff_priv != 2'd3 && !xlated;
  wire        is_write = (kind == K_STORE) || (kind == K_SC) || (kind == K_AMO) || (kind == K_FSTORE) || (kind == K_VSTORE);
  wire        is_vacc  = (kind == K_VLOAD) || (kind == K_VSTORE);
  wire [31:0] pa = xlated ? paddr : vaddr;

  // PMP: the data or instruction access, and (separately) the page-table read as S mode.
  logic pmp_ok, pmp_pt_ok;
  mc_pmp u_pmp    (.paddr(pa), .r(!is_fetch && !is_write), .w(is_write), .x(is_fetch),
                   .priv(eff_priv), .cfg(pmpcfg), .addr(pmpaddr), .ok(pmp_ok));
  mc_pmp u_pmp_pt (.paddr(pte_addr), .r(1'b1), .w(1'b0), .x(1'b0),
                   .priv(2'd1), .cfg(pmpcfg), .addr(pmpaddr), .ok(pmp_pt_ok));

  // Cause numbers for faults on this access.
  wire [4:0] c_access = is_fetch ? 5'd1  : is_write ? 5'd7  : 5'd5;
  wire [4:0] c_page   = is_fetch ? 5'd12 : is_write ? 5'd15 : 5'd13;

  // ---------------- TLB (Volume 4): caches leaf PTEs, fully associative ----------------
  localparam int TN = (TLB_N > 0) ? TLB_N : 1;
  logic          tlb_v    [TN];
  logic [19:0]   tlb_vpn  [TN];
  logic          tlb_mega [TN];
  logic [31:0]   tlb_pte  [TN];
  logic [7:0]    tlb_next;
  logic          tlb_hit, tlb_hmega;
  logic [31:0]   tlb_hpte;
  if (TLB_N > 0) begin : g_tlb
    always_comb begin
      tlb_hit = 1'b0; tlb_hpte = 32'b0; tlb_hmega = 1'b0;
      for (int i = 0; i < TN; i++)
        if (tlb_v[i] && (tlb_mega[i] ? tlb_vpn[i][19:10] == vaddr[31:22] : tlb_vpn[i] == vaddr[31:12])) begin
          tlb_hit = 1'b1; tlb_hpte = tlb_pte[i]; tlb_hmega = tlb_mega[i];
        end
    end
  end else begin : g_no_tlb
    assign tlb_hit = 1'b0; assign tlb_hpte = 32'b0; assign tlb_hmega = 1'b0;
  end
  wire use_tlb = (state == S_ACCESS) && need_xlate && tlb_hit;
  wire cur_lvl = use_tlb ? tlb_hmega : lvl;

  wire [31:0] pte = use_tlb ? tlb_hpte : mem_rdata;   // the leaf PTE: from the TLB or from memory
  // Sv32 page-table entry fields and the permission check on a leaf.
  wire pte_v = pte[0], pte_r = pte[1], pte_w = pte[2], pte_x = pte[3], pte_u = pte[4], pte_a = pte[6], pte_d = pte[7];
  wire pte_leaf = pte_r || pte_x;
  logic pte_fault;
  always_comb begin
    pte_fault = 1'b0;
    if (is_fetch)          pte_fault = !pte_x;
    else if (is_write)     pte_fault = !pte_w;
    else                   pte_fault = !(pte_r || (st_mxr && pte_x));
    if (eff_priv == 2'd0 && !pte_u) pte_fault = 1'b1;                         // U mode needs U pages
    if (eff_priv == 2'd1 && pte_u && (is_fetch || !st_sum)) pte_fault = 1'b1; // S mode: never run U pages
    if (cur_lvl && pte[19:10] != 10'b0) pte_fault = 1'b1;                     // misaligned superpage
    if (!pte_a || (is_write && !pte_d)) pte_fault = 1'b1;                     // Svade: software sets A/D
  end

  // Load data extraction
  logic [31:0] load_val;
  wire  [1:0]  bo = pa[1:0];
  always_comb begin
    logic [7:0] b; logic [15:0] h;
    b = mem_rdata[8*bo +: 8];
    h = bo[1] ? mem_rdata[31:16] : mem_rdata[15:0];
    unique case (f3)
      3'b000:  load_val = {{24{b[7]}}, b};
      3'b001:  load_val = {{16{h[15]}}, h};
      3'b100:  load_val = {24'b0, b};
      3'b101:  load_val = {16'b0, h};
      default: load_val = mem_rdata;
    endcase
  end

  // Instruction fetch: pick the halfword at vaddr, expand if compressed.
  wire [15:0] fhalf = vaddr[1] ? mem_rdata[31:16] : mem_rdata[15:0];
  logic [31:0] c_exp; logic c_bad;
  rvc_expand u_rvc (.c(fhalf), .i(c_exp), .illegal(c_bad));

  // ---------------- memory port drive ----------------
  logic        sc_ok;
  assign sc_ok = resv_valid && (resv_addr == pa);
  always_comb begin
    mem_addr = {pa[31:2], 2'b00}; mem_wdata = 32'b0; mem_wstrb = 4'b0; mem_read = 1'b0;
    if (state == S_WALK) begin
      mem_addr = pte_addr; mem_read = 1'b1;
    end else if (state == S_ACCESS && !need_xlate && pmp_ok) begin
      unique case (kind)
        K_STORE: begin
          unique case (f3[1:0])
            2'b00:   begin mem_wdata = {4{r2[7:0]}};  mem_wstrb = 4'b0001 << bo; end
            2'b01:   begin mem_wdata = {2{r2[15:0]}}; mem_wstrb = bo[1] ? 4'b1100 : 4'b0011; end
            default: begin mem_wdata = r2;            mem_wstrb = 4'b1111; end
          endcase
        end
        K_SC:    begin mem_wdata = r2; mem_wstrb = sc_ok ? 4'b1111 : 4'b0000; end
        K_FSTORE: begin mem_wdata = half2 ? fr2[63:32] : fr2[31:0]; mem_wstrb = 4'b1111; end
        K_VSTORE: begin mem_wdata = vec_mwdata; mem_wstrb = vec_mstrb; end
        default: mem_read = 1'b1;
      endcase
    end else if (state == S_AMOW) begin
      mem_wdata = amo_new; mem_wstrb = 4'b1111;
    end
  end

  // A memory access waits here until the memory (or cache) says it is done.
  wire stall_mem = ((mem_read || |mem_wstrb) && !mem_ready) || (mem_fence && !fence_ready);

  // ---------------- control: one big state machine ----------------
  // Combinational: what happens this clock (trap? retire? write rd?), then registered updates.
  logic        next_fetch;     // instruction finished: go fetch the next one
  logic [31:0] pc_new;

  always_comb begin
    trap = 1'b0; trap_irq = 1'b0; trap_code = 5'd0; trap_tval = 32'b0;
    rd_we = 1'b0; rd_val = 32'b0; csr_we = 1'b0; do_mret = 1'b0; do_sret = 1'b0;
    retire = 1'b0; next_fetch = 1'b0; pc_new = pc_next_seq; div_start = 1'b0;
    f_we = 1'b0; f_val = 64'b0; fpu_start = 1'b0; fp_flags_set = 5'b0; fp_dirty = 1'b0;
    vec_mack = 1'b0; vec_mfault = 1'b0; vec_ff_cut = 1'b0; vs_dirty = 1'b0;
    dbg_enter = 1'b0; dbg_exc = 1'b0; dbg_ret = 1'b0; dbg_cause = 3'd0;
    unique case (state)
      // between instructions: a halt request, then a finished single step, then interrupts (masked in debug
      // mode, and while stepping unless dcsr.stepie)
      S_FETCH: if (!dmode && debug_req) begin dbg_enter = 1'b1; dbg_cause = 3'd3; end
               else if (!dmode && step_done) begin dbg_enter = 1'b1; dbg_cause = 3'd4; end
               else if (irq_pending && !dmode && !(dcsr_step && !dcsr_stepie)) begin trap = 1'b1; trap_irq = 1'b1; trap_code = irq_code; end
      S_ACCESS: if (use_tlb) begin
        if (pte_fault) begin trap = 1'b1; trap_code = c_page; trap_tval = vaddr; end
      end else if (!need_xlate) begin
        if (!pmp_ok || mem_err) begin trap = 1'b1; trap_code = c_access; trap_tval = vaddr; end
        else unique case (kind)
          K_LOAD, K_LR: begin rd_we = 1'b1; rd_val = load_val; retire = 1'b1; next_fetch = 1'b1; end
          K_STORE:      begin retire = 1'b1; next_fetch = 1'b1; end
          K_SC:         begin rd_we = 1'b1; rd_val = {31'b0, !sc_ok}; retire = 1'b1; next_fetch = 1'b1; end
          K_FLOAD:      if (f3 == 3'b010 || half2) begin
                          f_we = 1'b1; fp_dirty = 1'b1; retire = 1'b1; next_fetch = 1'b1;
                          f_val = (f3 == 3'b010) ? {32'hFFFF_FFFF, mem_rdata} : {mem_rdata, fp_lo};   // FLW is NaN-boxed
                        end
          K_FSTORE:     if (f3 == 3'b010 || half2) begin retire = 1'b1; next_fetch = 1'b1; end
          K_VLOAD, K_VSTORE: vec_mack = 1'b1;                            // element done: back to S_VEC
          default: ;
        endcase
      end
      S_WALK: begin
        if (!pmp_pt_ok || mem_err)                         begin trap = 1'b1; trap_code = c_access; trap_tval = vaddr; end
        else if (!pte_v || (!pte_r && pte_w))              begin trap = 1'b1; trap_code = c_page;   trap_tval = vaddr; end
        else if (pte_leaf && pte_fault)                    begin trap = 1'b1; trap_code = c_page;   trap_tval = vaddr; end
        else if (!pte_leaf && !lvl)                        begin trap = 1'b1; trap_code = c_page;   trap_tval = vaddr; end
      end
      S_EXEC: begin
        if (trig_fire) begin                 // before the instruction executes (timing = 0)
          if (trig_dbg) begin dbg_enter = 1'b1; dbg_cause = 3'd2; end
          else begin trap = 1'b1; trap_code = 5'd3; trap_tval = pc; end
        end else if (c_illegal || illegal) begin
          trap = 1'b1; trap_code = 5'd2; trap_tval = ilen2 ? {16'b0, ir_lo} : ir;
        end else unique case (cls)
          C_ALU:    begin rd_we = 1'b1; rd_val = alu_y;          retire = 1'b1; next_fetch = 1'b1; end
          C_LUI:    begin rd_we = 1'b1; rd_val = imm_u;          retire = 1'b1; next_fetch = 1'b1; end
          C_AUIPC:  begin rd_we = 1'b1; rd_val = pc + imm_u;     retire = 1'b1; next_fetch = 1'b1; end
          C_JAL:    begin rd_we = 1'b1; rd_val = pc_next_seq; pc_new = pc + imm_j; retire = 1'b1; next_fetch = 1'b1; end
          C_JALR:   begin rd_we = 1'b1; rd_val = pc_next_seq; pc_new = (r1 + imm_i) & ~32'd1; retire = 1'b1; next_fetch = 1'b1; end
          C_BRANCH: begin if (br_take) pc_new = pc + imm_b;      retire = 1'b1; next_fetch = 1'b1; end
          C_LOAD:   if (f3[1:0] == 2'b10 ? |ld_addr[1:0] : f3[1:0] == 2'b01 ? ld_addr[0] : 1'b0)
                      begin trap = 1'b1; trap_code = 5'd4; trap_tval = ld_addr; end
          C_STORE:  if (f3[1:0] == 2'b10 ? |st_addr[1:0] : f3[1:0] == 2'b01 ? st_addr[0] : 1'b0)
                      begin trap = 1'b1; trap_code = 5'd6; trap_tval = st_addr; end
          C_AMO:    if (|r1[1:0]) begin trap = 1'b1; trap_code = (f5 == 5'b00010) ? 5'd4 : 5'd6; trap_tval = r1; end
          C_DIV:    div_start = 1'b1;
          C_FLOAD:  if (f3 == 3'b010 ? |ld_addr[1:0] : |ld_addr[2:0])
                      begin trap = 1'b1; trap_code = 5'd4; trap_tval = ld_addr; end
          C_FSTORE: if (f3 == 3'b010 ? |st_addr[1:0] : |st_addr[2:0])
                      begin trap = 1'b1; trap_code = 5'd6; trap_tval = st_addr; end
          C_FP:     fpu_start = 1'b1;
          C_VEC:    ;                                                   // the vector unit starts (u_vec.start)
          C_CSR:    begin csr_we = csr_wr_intent; rd_we = 1'b1; rd_val = csr_rdata; retire = 1'b1; next_fetch = 1'b1; end
          C_ECALL:  begin trap = 1'b1; trap_code = 5'd8 + {3'b0, priv}; end     // 8 U, 9 S, 11 M
          // EBREAK: in debug mode back to the park loop; with dcsr.ebreak{m,s,u} set for this privilege, enter
          // debug mode (dpc = the EBREAK); otherwise the breakpoint exception
          C_EBREAK: if (dmode) begin pc_new = DM_HALT; next_fetch = 1'b1; end
                    else if ((priv == 2'd3 && dcsr_ebreakm) || (priv == 2'd1 && dcsr_ebreaks) || (priv == 2'd0 && dcsr_ebreaku))
                      begin dbg_enter = 1'b1; dbg_cause = 3'd1; end
                    else begin trap = 1'b1; trap_code = 5'd3; trap_tval = pc; end
          C_DRET:   begin dbg_ret = 1'b1; pc_new = dpc; retire = 1'b1; next_fetch = 1'b1; end
          C_XRET:   begin if (ir[29]) do_mret = 1'b1; else do_sret = 1'b1;
                          pc_new = ret_target; retire = 1'b1; next_fetch = 1'b1; end
          default:  begin retire = 1'b1; next_fetch = 1'b1; end             // FENCE, FENCE.I, WFI, SFENCE.VMA
        endcase
      end
      S_DIV:  if (div_done) begin rd_we = 1'b1; rd_val = div_y; retire = 1'b1; next_fetch = 1'b1; end
      S_AMOW: begin rd_we = 1'b1; rd_val = amo_old; retire = 1'b1; next_fetch = 1'b1; end
      S_FPU:  if (fpu_done) begin
        if (fp_int_dst) begin rd_we = 1'b1; rd_val = fpu_result[31:0]; end
        else            begin f_we  = 1'b1; f_val  = fpu_result; end
        fp_flags_set = fpu_flags; fp_dirty = !fp_int_dst || (fpu_flags != 5'b0);
        retire = 1'b1; next_fetch = 1'b1;
      end
      S_VEC:  if (vec_exc) begin trap = 1'b1; trap_code = vec_exc_code; trap_tval = vec_exc_tval; end
              else if (vec_done) begin
                rd_we = vec_x_we; rd_val = vec_x_val; f_we = vec_f_we; f_val = vec_f_val;
                fp_flags_set = vec_fflags; fp_dirty = vec_fs_dirty;
                retire = 1'b1; next_fetch = 1'b1;
              end
      default: ;
    endcase
    // A fault on element > 0 of a fault-only-first load only shortens vl.
    if (trap && is_vacc && (state == S_ACCESS || state == S_WALK)) begin
      if (vec_ff_ok) begin trap = 1'b0; vec_ff_cut = 1'b1; end
      else vec_mfault = 1'b1;
    end
    vs_dirty = vec_vs_dirty;
    // an exception in debug mode updates no CSR: the hart goes to the Debug Module's exception entry
    if (dmode && trap) begin trap = 1'b0; dbg_exc = 1'b1; end
    if (stall_mem) begin                     // memory not ready: nothing happens this clock
      trap = 1'b0; rd_we = 1'b0; retire = 1'b0; next_fetch = 1'b0; csr_we = 1'b0;
      do_mret = 1'b0; do_sret = 1'b0; div_start = 1'b0; f_we = 1'b0; fpu_start = 1'b0; fp_dirty = 1'b0;
      vec_mack = 1'b0; vec_mfault = 1'b0; vec_ff_cut = 1'b0; vs_dirty = 1'b0;
      dbg_enter = 1'b0; dbg_exc = 1'b0; dbg_ret = 1'b0;
    end
  end

  // debug mode registers
  wire t_wok = csr_wdata[31:28] == 4'd2;   // a tdata1 write of type 2 (mcontrol)
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      dmode <= 1'b0; step_done <= 1'b0;
      {dcsr_ebreakm, dcsr_ebreaks, dcsr_ebreaku, dcsr_stepie, dcsr_step} <= '0;
      dcsr_cause <= 3'd0; dcsr_prv <= 2'd3; dpc <= '0; dscratch0 <= '0; dscratch1 <= '0;
      tsel <= '0; t_on <= '0; t_dmode <= '0; t_act <= '0; t_m <= '0; t_s <= '0; t_u <= '0; t_x <= '0; t_st <= '0; t_ld <= '0;
      t_match <= '0; t_addr <= '0;
    end else if (!stall_mem) begin
      if (dbg_enter) begin
        dmode <= 1'b1; step_done <= 1'b0; dpc <= pc; dcsr_cause <= dbg_cause; dcsr_prv <= priv;
      end else if (dbg_ret) dmode <= 1'b0;
      else if (!dmode && dcsr_step && (retire || trap)) step_done <= 1'b1;   // one instruction (or a trap) done
      if (csr_we && trig_hit_csr) begin
        if (ir[22:20] == 3'd0) begin if (csr_wdata < NTRIG) tsel <= TW'(csr_wdata); end
        else if (!t_dmode[tsel] || dmode) begin                 // a dmode trigger belongs to the debugger
          if (ir[22:20] == 3'd1) begin
            // WARL: a write of any other type leaves a disabled mcontrol (every enable clear)
            t_on[tsel] <= t_wok;
            t_dmode[tsel] <= t_wok && csr_wdata[27] && dmode;
            t_act[tsel] <= t_wok && csr_wdata[15:12] == 4'd1;
            t_match[tsel] <= (t_wok && (csr_wdata[10:7] == 4'd2 || csr_wdata[10:7] == 4'd3)) ? csr_wdata[8:7] : 2'd0;
            t_m[tsel] <= t_wok && csr_wdata[6]; t_s[tsel] <= t_wok && csr_wdata[4]; t_u[tsel] <= t_wok && csr_wdata[3];
            t_x[tsel] <= t_wok && csr_wdata[2]; t_st[tsel] <= t_wok && csr_wdata[1]; t_ld[tsel] <= t_wok && csr_wdata[0];
          end else if (ir[22:20] == 3'd2) t_addr[tsel] <= csr_wdata;
        end
      end
      if (csr_we && dcsr_hit) unique case (ir[21:20])
        2'd0: begin
          dcsr_ebreakm <= csr_wdata[15]; dcsr_ebreaks <= csr_wdata[13]; dcsr_ebreaku <= csr_wdata[12];
          dcsr_stepie <= csr_wdata[11]; dcsr_step <= csr_wdata[2];
          dcsr_prv <= csr_wdata[1:0] == 2'b10 ? dcsr_prv : csr_wdata[1:0];   // WARL: 10 is not a mode
        end
        2'd1: dpc <= {csr_wdata[31:1], 1'b0};
        2'd2: dscratch0 <= csr_wdata;
        default: dscratch1 <= csr_wdata;
      endcase
    end

  // LR sets the reservation; SC (success or not), traps and xRET clear it.
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) resv_valid <= 1'b0;
    else if (resv_kill) resv_valid <= 1'b0;        // checked first: also while an SC waits for the bus
    else if (stall_mem) ;
    else if (state == S_ACCESS && !need_xlate && !trap && kind == K_LR) begin resv_valid <= 1'b1; resv_addr <= pa; end
    else if ((state == S_ACCESS && !need_xlate && kind == K_SC) || trap || do_mret || do_sret) resv_valid <= 1'b0;

  // TLB fill after a successful walk; flush on SFENCE.VMA and on any write to satp.
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      tlb_next <= 8'd0;
      for (int i = 0; i < TN; i++) tlb_v[i] <= 1'b0;
    end else if (TLB_N > 0 && !stall_mem) begin
      if ((state == S_EXEC && cls == C_SFENCE && retire) || (csr_we && ir[31:20] == 12'h180)) begin
        for (int i = 0; i < TN; i++) tlb_v[i] <= 1'b0;
      end else if (state == S_WALK && !trap && pte_leaf) begin
        tlb_v[tlb_next] <= 1'b1; tlb_vpn[tlb_next] <= vaddr[31:12];
        tlb_mega[tlb_next] <= lvl; tlb_pte[tlb_next] <= mem_rdata;
        tlb_next <= (tlb_next == TN - 1) ? 8'd0 : tlb_next + 8'd1;   // round-robin replacement
      end
    end

  assign retire_pc = pc;
  assign retire_insn = ilen2 ? {16'b0, ir_lo} : ir;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= S_FETCH; pc <= RESET_PC; kind <= K_IF1; xlated <= 1'b0; lvl <= 1'b1;
      ir <= 32'h0000_0013; ir_lo <= '0; ilen2 <= 1'b0; c_illegal <= 1'b0;
    end else if (stall_mem) begin
      // hold every register until the access completes
    end else if (dbg_enter) begin
      pc <= DM_HALT; state <= S_FETCH;
    end else if (dbg_exc) begin
      pc <= DM_EXC; state <= S_FETCH;
    end else if (trap) begin
      pc <= trap_target; state <= S_FETCH;
    end else if (next_fetch) begin
      pc <= pc_new; state <= S_FETCH;
    end else begin
      unique case (state)
        S_FETCH: begin kind <= K_IF1; vaddr <= pc; xlated <= 1'b0; state <= S_ACCESS; end
        S_ACCESS: begin
          if (use_tlb) begin                                     // TLB hit: no walk
            paddr  <= tlb_hmega ? {pte[29:20], vaddr[21:0]} : {pte[29:10], vaddr[11:0]};
            xlated <= 1'b1;
          end else if (need_xlate) begin
            lvl <= 1'b1; state <= S_WALK;
            pte_addr <= {satp_ppn[19:0], 12'b0} + {20'b0, vaddr[31:22], 2'b00};
          end else unique case (kind)
            K_IF1: begin
              if (fhalf[1:0] != 2'b11) begin                         // compressed
                ir <= c_exp; ir_lo <= fhalf; ilen2 <= 1'b1; c_illegal <= c_bad; state <= S_EXEC;
              end else if (!vaddr[1]) begin                          // whole 32-bit word
                ir <= mem_rdata; ilen2 <= 1'b0; c_illegal <= 1'b0; state <= S_EXEC;
              end else begin                                         // straddles: fetch the next halfword
                ir_lo <= fhalf; kind <= K_IF2; vaddr <= pc + 32'd2; xlated <= 1'b0;
              end
            end
            K_IF2: begin ir <= {mem_rdata[15:0], ir_lo}; ilen2 <= 1'b0; c_illegal <= 1'b0; state <= S_EXEC; end
            K_AMO: begin amo_old <= mem_rdata; state <= S_AMOW; end
            K_FLOAD, K_FSTORE: begin                                 // FLD/FSD: now the upper word
              fp_lo <= mem_rdata; half2 <= 1'b1; vaddr <= vaddr + 32'd4; xlated <= 1'b0;
            end
            K_VLOAD, K_VSTORE: state <= S_VEC;
            default: ;
          endcase
        end
        S_WALK: begin
          if (pte_leaf) begin
            paddr  <= lvl ? {pte[29:20], vaddr[21:0]} : {pte[29:10], vaddr[11:0]};
            xlated <= 1'b1; state <= S_ACCESS;
          end else begin
            lvl <= 1'b0; pte_addr <= {pte[29:10], vaddr[21:12], 2'b00};
          end
        end
        S_EXEC: begin
          xlated <= 1'b0;
          unique case (cls)
            C_LOAD:  begin kind <= K_LOAD;  vaddr <= ld_addr; state <= S_ACCESS; end
            C_STORE: begin kind <= K_STORE; vaddr <= st_addr; state <= S_ACCESS; end
            C_AMO:   begin vaddr <= r1; state <= S_ACCESS;
                           kind <= (f5 == 5'b00010) ? K_LR : (f5 == 5'b00011) ? K_SC : K_AMO; end
            C_DIV:   state <= S_DIV;
            C_FLOAD: begin kind <= K_FLOAD;  vaddr <= ld_addr; half2 <= 1'b0; state <= S_ACCESS; end
            C_FSTORE:begin kind <= K_FSTORE; vaddr <= st_addr; half2 <= 1'b0; state <= S_ACCESS; end
            C_FP:    state <= S_FPU;
            C_VEC:   state <= S_VEC;
            default: ;
          endcase
        end
        S_VEC: if (vec_mreq) begin                                   // one element access through S_ACCESS
          kind <= vec_mwrite ? K_VSTORE : K_VLOAD; vaddr <= vec_maddr; xlated <= 1'b0; state <= S_ACCESS;
        end
        default: ;
      endcase
      if (vec_ff_cut) state <= S_VEC;
    end
  end
  // ---------------- multi-core support (Volume 5) ----------------
  // performance events (declared with the CSR unit above)
  wire acc_if = state == S_ACCESS && (kind == K_IF1 || kind == K_IF2);
  wire acc_done = state == S_ACCESS && !need_xlate && !stall_mem && !trap;
  assign hpm_ev[1] = acc_if && stall_mem;
  assign hpm_ev[2] = (state == S_ACCESS && !acc_if && stall_mem) || state == S_AMOW && stall_mem;
  assign hpm_ev[3] = acc_done && (kind == K_LOAD || kind == K_FLOAD);
  assign hpm_ev[4] = acc_done && (kind == K_STORE || kind == K_FSTORE);
  assign hpm_ev[5] = retire && (cls == C_BRANCH || cls == C_JAL || cls == C_JALR);
  assign hpm_ev[6] = acc_done && (kind == K_LR || kind == K_SC || kind == K_AMO);
  assign hpm_ev[7] = trap;
  assign hpm_ev[8] = mem_fence && !fence_ready;

  assign mem_lock = (state == S_ACCESS && !need_xlate && kind == K_AMO) || state == S_AMOW;
  // FENCE, FENCE.I, FENCE.TSO, and every SYSTEM instruction (CSR access, ECALL, xRET, WFI, SFENCE.VMA)
  // wait in EXEC until the store buffer has drained: simple and conservative (Volume 6).
  assign mem_fence = state == S_EXEC && (opcode == OP_FENCE || opcode == OP_SYSTEM);
  assign mem_boff = (state == S_ACCESS && kind != K_IF1 && kind != K_IF2) ? pa[1:0] : 2'b00;
  assign mem_atomic = (state == S_ACCESS && !need_xlate && (kind == K_LR || kind == K_SC || kind == K_AMO)) ||
                      state == S_AMOW;
  assign resv_valid_o = resv_valid;
  assign resv_addr_o  = resv_addr;
endmodule
