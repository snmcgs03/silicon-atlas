// p5_core.sv : five-stage RV32I + Zicsr pipeline with precise machine-mode traps
// and a selectable branch predictor (Volume 4).
//
// Differences from Volume 1's rv_core_pipe:
//   * every pipeline slot carries a valid bit, so bubbles are distinguishable from instructions;
//   * all exceptions are known by the EX stage (illegal, ecall, ebreak, misaligned target,
//     misaligned load/store), so EX is the single commit point for traps: the instruction in EX
//     and everything younger is squashed, everything older (MEM, WB) completes => precise;
//   * CSR instructions and MRET execute in EX, so a younger instruction can forward their result;
//   * the next pc is predicted in IF; EX checks the prediction and redirects only when it was wrong.
//
// BP selects the predictor:
//   0  always not-taken (Volume 1 behaviour: every taken branch/jump costs 2 cycles)
//   1  static: pre-decode in IF, predict JAL taken and backward branches taken
//   2  dynamic: 2-bit bimodal BHT + BTB (also covers JALR)
//   3  dynamic: gshare BHT + BTB + 4-entry return-address stack
module p5_core #(parameter logic [31:0] RESET_PC = 32'h8000_0000,
                 parameter int BP = 2,
                 parameter int BHT_BITS = 9,        // 512 two-bit counters
                 parameter int BTB_BITS = 6)        // 64 BTB entries
(
  input  logic        clk, rst_n,
  output logic [31:0] iaddr,
  input  logic [31:0] idata,
  output logic [31:0] daddr,
  output logic [31:0] dwdata,
  output logic [3:0]  dwstrb,
  output logic        dread,
  input  logic [31:0] drdata,
  input  logic        irq_soft, irq_timer, irq_ext,
  // statistics for the testbench
  output logic        retire,          // an instruction completed (WB)
  output logic        mispredict,      // EX redirected the front end
  output logic        is_cti           // EX holds a branch or jump
);
  localparam logic [31:0] NOP = 32'h0000_0013;

  logic        stall, redirect, trap;
  logic [31:0] redirect_pc;

  // =========================== IF + prediction ===========================
  logic [31:0] pc;
  assign iaddr = pc;

  // Pre-decode of the fetched instruction (used by BP = 1 and by the RAS).
  wire        f_jal    = idata[6:0] == 7'b1101111;
  wire        f_br     = idata[6:0] == 7'b1100011;
  wire        f_jalr   = idata[6:0] == 7'b1100111;
  wire [31:0] f_imm_j  = {{11{idata[31]}}, idata[31], idata[19:12], idata[20], idata[30:21], 1'b0};
  wire [31:0] f_imm_b  = {{19{idata[31]}}, idata[31], idata[7], idata[30:25], idata[11:8], 1'b0};
  wire        f_call   = (f_jal || f_jalr) && (idata[11:7] == 5'd1 || idata[11:7] == 5'd5);
  wire        f_ret    = f_jalr && idata[11:7] == 5'd0 && (idata[19:15] == 5'd1 || idata[19:15] == 5'd5);

  // Branch history table (2-bit counters), branch target buffer, global history, RAS.
  // The tables are RAM-like (no reset); only the BTB valid bits and the pointers are reset.
  logic [1:0]             bht     [2**BHT_BITS];
  logic [31:0]            btb_t   [2**BTB_BITS];
  logic [29-BTB_BITS:0]   btb_tag [2**BTB_BITS];
  logic [2**BTB_BITS-1:0] btb_v;
  logic [BHT_BITS-1:0]    ghr;
  logic [31:0]            ras [4];
  logic [1:0]             ras_top;
  initial for (int i = 0; i < 2**BHT_BITS; i++) bht[i] = 2'b01;     // weakly not taken

  wire [BTB_BITS-1:0] f_bidx = pc[BTB_BITS+1:2];
  wire                f_hit  = btb_v[f_bidx] && btb_tag[f_bidx] == pc[31:BTB_BITS+2];
  wire [BHT_BITS-1:0] f_hidx = (BP == 3) ? (pc[BHT_BITS+1:2] ^ ghr) : pc[BHT_BITS+1:2];
  logic        f_pred_taken;
  logic [31:0] f_pred_target;
  always_comb begin
    f_pred_taken = 1'b0; f_pred_target = pc + 32'd4;
    if (BP == 1) begin
      if (f_jal || (f_br && idata[31])) begin
        f_pred_taken = 1'b1; f_pred_target = pc + (f_jal ? f_imm_j : f_imm_b);
      end
    end else if (BP >= 2) begin
      if (BP == 3 && f_ret) begin f_pred_taken = 1'b1; f_pred_target = ras[ras_top - 2'd1]; end
      else if (f_hit && (f_jal || f_jalr || bht[f_hidx][1])) begin
        f_pred_taken = 1'b1; f_pred_target = btb_t[f_bidx];
      end
    end
  end

  always_ff @(posedge clk or negedge rst_n)
    if      (!rst_n)   pc <= RESET_PC;
    else if (redirect) pc <= redirect_pc;
    else if (!stall)   pc <= f_pred_target;

  // ------------------------- IF/ID --------------------------
  logic [31:0] ifid_pc, ifid_instr, ifid_pred_target;
  logic        ifid_valid, ifid_pred_taken;
  logic [BHT_BITS-1:0] ifid_hidx;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n)        begin ifid_valid <= 1'b0; ifid_instr <= NOP; ifid_pred_taken <= 1'b0; end
    else if (redirect) begin ifid_valid <= 1'b0; ifid_instr <= NOP; ifid_pred_taken <= 1'b0; end  // wrong path
    else if (!stall) begin
      ifid_valid <= 1'b1; ifid_pc <= pc; ifid_instr <= idata;
      ifid_pred_taken <= f_pred_taken; ifid_pred_target <= f_pred_target; ifid_hidx <= f_hidx;
    end

  // =========================== ID ===========================
  wire [4:0] id_rs1 = ifid_instr[19:15], id_rs2 = ifid_instr[24:20], id_rd = ifid_instr[11:7];
  logic [31:0] id_imm;
  logic [3:0]  id_alu_op;
  logic [1:0]  id_a_sel, id_wb_sel;
  logic        id_b_sel, id_reg_write, id_mem_read, id_mem_write, id_branch, id_jal, id_jalr;
  logic        id_csr_op, id_ecall, id_ebreak, id_mret, id_illegal;
  rv_decode u_decode (
    .instr(ifid_instr), .imm(id_imm), .alu_op(id_alu_op), .a_sel(id_a_sel), .b_sel(id_b_sel),
    .wb_sel(id_wb_sel), .reg_write(id_reg_write), .mem_read(id_mem_read), .mem_write(id_mem_write),
    .branch(id_branch), .jal(id_jal), .jalr(id_jalr), .csr_op(id_csr_op), .ecall(id_ecall),
    .ebreak(id_ebreak), .mret(id_mret), .illegal(id_illegal));

  logic        wb_reg_write;
  logic [4:0]  wb_rd;
  logic [31:0] wb_data;
  logic [31:0] id_rs1_val, id_rs2_val;
  rv_regfile #(.BYPASS(1'b1)) u_regfile (
    .clk, .we(wb_reg_write), .waddr(wb_rd), .wdata(wb_data),
    .raddr1(id_rs1), .raddr2(id_rs2), .rdata1(id_rs1_val), .rdata2(id_rs2_val));

  // ------------------------- ID/EX --------------------------
  logic [31:0] idex_pc, idex_instr, idex_rs1_val, idex_rs2_val, idex_imm, idex_pred_target;
  logic [4:0]  idex_rs1, idex_rs2, idex_rd;
  logic [3:0]  idex_alu_op;
  logic [1:0]  idex_a_sel, idex_wb_sel;
  logic        idex_valid, idex_b_sel, idex_reg_write, idex_mem_read, idex_mem_write;
  logic        idex_branch, idex_jal, idex_jalr, idex_csr, idex_ecall, idex_ebreak, idex_mret, idex_illegal;
  logic        idex_pred_taken;
  logic [BHT_BITS-1:0] idex_hidx;
  wire  [2:0]  idex_funct3 = idex_instr[14:12];

  assign stall = idex_valid && idex_mem_read && idex_rd != 5'd0 && ifid_valid &&
                 (idex_rd == id_rs1 || idex_rd == id_rs2);

  // A bubble only needs its valid bit and its side-effect controls cleared.
  task automatic idex_bubble();
    idex_valid <= 1'b0; idex_reg_write <= 1'b0; idex_mem_read <= 1'b0; idex_mem_write <= 1'b0;
    idex_branch <= 1'b0; idex_jal <= 1'b0; idex_jalr <= 1'b0; idex_csr <= 1'b0;
    idex_ecall <= 1'b0; idex_ebreak <= 1'b0; idex_mret <= 1'b0; idex_illegal <= 1'b0;
    idex_rd <= 5'd0; idex_rs1 <= 5'd0; idex_rs2 <= 5'd0; idex_instr <= NOP; idex_pred_taken <= 1'b0;
  endtask
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) idex_bubble();
    else if (redirect || stall || !ifid_valid) idex_bubble();
    else begin
      idex_valid <= 1'b1; idex_pc <= ifid_pc; idex_instr <= ifid_instr;
      idex_reg_write <= id_reg_write; idex_mem_read <= id_mem_read; idex_mem_write <= id_mem_write;
      idex_branch <= id_branch; idex_jal <= id_jal; idex_jalr <= id_jalr; idex_csr <= id_csr_op;
      idex_ecall <= id_ecall; idex_ebreak <= id_ebreak; idex_mret <= id_mret; idex_illegal <= id_illegal;
      idex_rd <= id_rd; idex_rs1 <= id_rs1; idex_rs2 <= id_rs2;
      idex_rs1_val <= id_rs1_val; idex_rs2_val <= id_rs2_val; idex_imm <= id_imm;
      idex_alu_op <= id_alu_op; idex_a_sel <= id_a_sel; idex_b_sel <= id_b_sel; idex_wb_sel <= id_wb_sel;
      idex_pred_taken <= ifid_pred_taken; idex_pred_target <= ifid_pred_target; idex_hidx <= ifid_hidx;
    end

  // =========================== EX ===========================
  logic [31:0] exmem_result;
  logic [4:0]  exmem_rd;
  logic        exmem_reg_write, exmem_mem_read;
  logic [1:0] fwd_a, fwd_b;
  always_comb begin
    fwd_a = 2'b00; fwd_b = 2'b00;
    if      (exmem_reg_write && exmem_rd != 5'd0 && exmem_rd == idex_rs1) fwd_a = 2'b10;
    else if (wb_reg_write    && wb_rd    != 5'd0 && wb_rd    == idex_rs1) fwd_a = 2'b01;
    if      (exmem_reg_write && exmem_rd != 5'd0 && exmem_rd == idex_rs2) fwd_b = 2'b10;
    else if (wb_reg_write    && wb_rd    != 5'd0 && wb_rd    == idex_rs2) fwd_b = 2'b01;
  end
  wire [31:0] ex_rs1 = (fwd_a == 2'b10) ? exmem_result : (fwd_a == 2'b01) ? wb_data : idex_rs1_val;
  wire [31:0] ex_rs2 = (fwd_b == 2'b10) ? exmem_result : (fwd_b == 2'b01) ? wb_data : idex_rs2_val;
  wire [31:0] alu_a = (idex_a_sel == 2'd1) ? idex_pc : (idex_a_sel == 2'd2) ? 32'b0 : ex_rs1;
  wire [31:0] alu_b = idex_b_sel ? idex_imm : ex_rs2;
  logic [31:0] alu_y;
  rv_alu u_alu (.op(idex_alu_op), .a(alu_a), .b(alu_b), .y(alu_y));

  logic cond;
  always_comb
    unique case (idex_funct3)
      3'b000: cond = ex_rs1 == ex_rs2;
      3'b001: cond = ex_rs1 != ex_rs2;
      3'b100: cond = $signed(ex_rs1) <  $signed(ex_rs2);
      3'b101: cond = $signed(ex_rs1) >= $signed(ex_rs2);
      3'b110: cond = ex_rs1 <  ex_rs2;
      default: cond = ex_rs1 >= ex_rs2;
    endcase

  wire        ex_taken  = idex_jal || idex_jalr || (idex_branch && cond);
  wire [31:0] ex_target = idex_jalr ? {alu_y[31:1], 1'b0} : idex_pc + idex_imm;
  wire [31:0] ex_next   = ex_taken ? ex_target : idex_pc + 32'd4;

  // ---- CSRs and traps, decided here ----
  logic [31:0] csr_rdata, trap_vector, mepc, irq_cause;
  logic        csr_illegal, irq_take;
  wire [31:0] ex_addr = alu_y;
  wire ld_mis = idex_mem_read  && ((idex_funct3[1:0] == 2'b10 && |ex_addr[1:0]) || (idex_funct3[1:0] == 2'b01 && ex_addr[0]));
  wire st_mis = idex_mem_write && ((idex_funct3[1:0] == 2'b10 && |ex_addr[1:0]) || (idex_funct3[1:0] == 2'b01 && ex_addr[0]));
  logic        exc;
  logic [31:0] exc_cause, exc_tval;
  always_comb begin
    exc = 1'b1; exc_tval = 32'b0; exc_cause = 32'd0;
    if      (idex_illegal || (idex_csr && csr_illegal)) begin exc_cause = 32'd2; exc_tval = idex_instr; end
    else if (ex_taken && ex_target[1])                  begin exc_cause = 32'd0; exc_tval = ex_target;  end
    else if (idex_ecall)                                begin exc_cause = 32'd11; end
    else if (idex_ebreak)                               begin exc_cause = 32'd3;  exc_tval = idex_pc; end
    else if (ld_mis)                                    begin exc_cause = 32'd4;  exc_tval = ex_addr; end
    else if (st_mis)                                    begin exc_cause = 32'd6;  exc_tval = ex_addr; end
    else exc = 1'b0;
  end
  wire irq_now = irq_take && idex_valid;                 // interrupts attach to a real instruction
  assign trap = idex_valid && (exc || irq_now);

  rv_csr u_csr (
    .clk, .rst_n, .csr_op(idex_csr && idex_valid), .funct3(idex_funct3), .addr(idex_instr[31:20]),
    .rs1_field(idex_rs1), .rs1_val(ex_rs1), .rdata(csr_rdata), .csr_illegal,
    .trap, .trap_cause(irq_now ? irq_cause : exc_cause), .trap_tval(irq_now ? 32'b0 : exc_tval),
    .trap_pc(idex_pc), .mret(idex_mret && idex_valid && !trap),
    .irq_soft, .irq_timer, .irq_ext, .irq_take, .irq_cause, .trap_vector, .mepc);

  // ---- redirect: trap, MRET, or a wrong prediction ----
  wire ex_cti = idex_branch || idex_jal || idex_jalr;
  wire wrong  = idex_valid && (idex_pred_taken ? (!ex_taken || ex_target != idex_pred_target) : ex_taken);
  always_comb begin
    redirect = 1'b0; redirect_pc = ex_next;
    if (trap)                         begin redirect = 1'b1; redirect_pc = trap_vector; end
    else if (idex_valid && idex_mret) begin redirect = 1'b1; redirect_pc = mepc; end
    else if (wrong)                   begin redirect = 1'b1; redirect_pc = ex_next; end
  end
  assign mispredict = idex_valid && !trap && wrong;
  assign is_cti     = idex_valid && ex_cti;

  // ---- predictor training (in EX, with the real outcome) ----
  wire [BTB_BITS-1:0] e_bidx = idex_pc[BTB_BITS+1:2];
  wire train  = idex_valid && !trap && ex_cti && BP >= 2;
  wire ras_up = BP == 3 && !stall && !redirect;
  always_ff @(posedge clk) begin
    if (train && idex_branch) begin
      if (ex_taken  && bht[idex_hidx] != 2'b11) bht[idex_hidx] <= bht[idex_hidx] + 2'd1;
      if (!ex_taken && bht[idex_hidx] != 2'b00) bht[idex_hidx] <= bht[idex_hidx] - 2'd1;
    end
    if (train && ex_taken) begin btb_tag[e_bidx] <= idex_pc[31:BTB_BITS+2]; btb_t[e_bidx] <= ex_target; end
    if (ras_up && f_call) ras[ras_top] <= pc + 32'd4;
  end
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin ghr <= '0; ras_top <= 2'd0; btb_v <= '0; end
    else begin
      if (train && ex_taken) btb_v[e_bidx] <= 1'b1;
      if (train && idex_branch && BP == 3) ghr <= {ghr[BHT_BITS-2:0], ex_taken};
      // The RAS is updated speculatively at fetch (only a hint: EX checks every target).
      if (ras_up && f_call)     ras_top <= ras_top + 2'd1;
      else if (ras_up && f_ret) ras_top <= ras_top - 2'd1;
    end

  wire [31:0] ex_result = (idex_jal || idex_jalr) ? idex_pc + 32'd4 : idex_csr ? csr_rdata : alu_y;

  // ------------------------- EX/MEM -------------------------
  logic [31:0] exmem_store_data;
  logic [2:0]  exmem_funct3;
  logic        exmem_mem_write, exmem_valid;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      exmem_valid <= 1'b0; exmem_reg_write <= 1'b0; exmem_mem_read <= 1'b0; exmem_mem_write <= 1'b0; exmem_rd <= 5'd0;
    end else if (trap || !idex_valid) begin      // a trapping instruction never reaches MEM
      exmem_valid <= 1'b0; exmem_reg_write <= 1'b0; exmem_mem_read <= 1'b0; exmem_mem_write <= 1'b0; exmem_rd <= 5'd0;
    end else begin
      exmem_valid <= 1'b1;
      exmem_reg_write <= idex_reg_write; exmem_mem_read <= idex_mem_read; exmem_mem_write <= idex_mem_write;
      exmem_rd <= idex_rd; exmem_result <= ex_result; exmem_store_data <= ex_rs2; exmem_funct3 <= idex_funct3;
    end

  // =========================== MEM ==========================
  logic [31:0] load_data;
  logic [3:0]  wstrb;
  logic        mis_unused;
  rv_lsu u_lsu (.funct3(exmem_funct3), .addr_lo(exmem_result[1:0]), .store_data(exmem_store_data),
                .mem_rdata(drdata), .mem_wdata(dwdata), .mem_wstrb(wstrb), .load_data, .misaligned(mis_unused));
  assign daddr  = {exmem_result[31:2], 2'b00};
  assign dread  = exmem_mem_read;
  assign dwstrb = exmem_mem_write ? wstrb : 4'b0000;

  // ------------------------- MEM/WB -------------------------
  logic wb_valid;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin wb_valid <= 1'b0; wb_reg_write <= 1'b0; wb_rd <= 5'd0; end
    else begin
      wb_valid <= exmem_valid; wb_reg_write <= exmem_reg_write; wb_rd <= exmem_rd;
      wb_data  <= exmem_mem_read ? load_data : exmem_result;
    end
  assign retire = wb_valid;
endmodule
