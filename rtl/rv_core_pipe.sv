// rv_core_pipe.sv : classic five-stage RV32I pipeline (IF, ID, EX, MEM, WB)
// with full forwarding, a one-cycle load-use stall, and branches resolved in EX
// (two wrong-path instructions are flushed when a branch or jump is taken).
// It has no CSRs or traps: SYSTEM instructions flow through as NOPs.
module rv_core_pipe #(parameter logic [31:0] RESET_PC = 32'h0000_0000) (
  input  logic        clk, rst_n,
  output logic [31:0] iaddr,
  input  logic [31:0] idata,
  output logic [31:0] daddr,
  output logic [31:0] dwdata,
  output logic [3:0]  dwstrb,
  output logic        dread,
  input  logic [31:0] drdata
);
  localparam logic [31:0] NOP = 32'h0000_0013;       // addi x0, x0, 0

  logic        stall;          // load-use hazard: hold PC and IF/ID, bubble into ID/EX
  logic        flush;          // taken branch/jump in EX: squash IF/ID and ID/EX
  logic [31:0] ex_target;

  // =========================== IF ===========================
  logic [31:0] pc;
  assign iaddr = pc;
  always_ff @(posedge clk or negedge rst_n)
    if      (!rst_n) pc <= RESET_PC;
    else if (flush)  pc <= ex_target;
    else if (!stall) pc <= pc + 32'd4;

  // ------------------------- IF/ID --------------------------
  logic [31:0] ifid_pc, ifid_instr;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n)      begin ifid_pc <= 32'b0; ifid_instr <= NOP; end
    else if (flush)  begin ifid_pc <= 32'b0; ifid_instr <= NOP; end   // squash the wrong-path fetch
    else if (!stall) begin ifid_pc <= pc;    ifid_instr <= idata; end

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
  wire id_nop = id_csr_op || id_ecall || id_ebreak || id_mret || id_illegal;  // unsupported here

  logic        wb_reg_write;
  logic [4:0]  wb_rd;
  logic [31:0] wb_data;
  logic [31:0] id_rs1_val, id_rs2_val;
  rv_regfile #(.BYPASS(1'b1)) u_regfile (
    .clk, .we(wb_reg_write), .waddr(wb_rd), .wdata(wb_data),
    .raddr1(id_rs1), .raddr2(id_rs2), .rdata1(id_rs1_val), .rdata2(id_rs2_val));

  // ------------------------- ID/EX --------------------------
  logic [31:0] idex_pc, idex_rs1_val, idex_rs2_val, idex_imm;
  logic [4:0]  idex_rs1, idex_rs2, idex_rd;
  logic [2:0]  idex_funct3;
  logic [3:0]  idex_alu_op;
  logic [1:0]  idex_a_sel;
  logic        idex_b_sel, idex_reg_write, idex_mem_read, idex_mem_write;
  logic        idex_branch, idex_jal, idex_jalr;

  // Load-use hazard: the instruction in EX is a load and the one in ID reads its rd.
  assign stall = idex_mem_read && (idex_rd != 5'd0) &&
                 (idex_rd == id_rs1 || idex_rd == id_rs2);

  // A bubble: the control signals of an instruction that does nothing.
  task automatic bubble();
    idex_reg_write <= 1'b0; idex_mem_read <= 1'b0; idex_mem_write <= 1'b0;
    idex_branch <= 1'b0; idex_jal <= 1'b0; idex_jalr <= 1'b0;
    idex_rd <= 5'd0; idex_rs1 <= 5'd0; idex_rs2 <= 5'd0;
    idex_pc <= 32'b0; idex_rs1_val <= 32'b0; idex_rs2_val <= 32'b0; idex_imm <= 32'b0;
    idex_funct3 <= 3'b0; idex_alu_op <= 4'b0; idex_a_sel <= 2'd0; idex_b_sel <= 1'b0;
  endtask
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) bubble();
    else if (flush || stall || id_nop) bubble();           // insert a bubble
    else begin
      idex_reg_write <= id_reg_write; idex_mem_read <= id_mem_read; idex_mem_write <= id_mem_write;
      idex_branch <= id_branch; idex_jal <= id_jal; idex_jalr <= id_jalr;
      idex_rd <= id_rd; idex_rs1 <= id_rs1; idex_rs2 <= id_rs2;
      idex_pc <= ifid_pc; idex_rs1_val <= id_rs1_val; idex_rs2_val <= id_rs2_val; idex_imm <= id_imm;
      idex_funct3 <= ifid_instr[14:12]; idex_alu_op <= id_alu_op;
      idex_a_sel <= id_a_sel; idex_b_sel <= id_b_sel;
    end

  // =========================== EX ===========================
  logic [31:0] exmem_result;
  logic [4:0]  exmem_rd;
  logic        exmem_reg_write, exmem_mem_read;

  // Forwarding: the newest value wins, so EX/MEM is checked before MEM/WB.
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

  wire eq  = (ex_rs1 == ex_rs2);
  wire lt  = ($signed(ex_rs1) < $signed(ex_rs2));
  wire ltu = (ex_rs1 < ex_rs2);
  logic cond;
  always_comb
    unique case (idex_funct3)
      3'b000:  cond =  eq;
      3'b001:  cond = !eq;
      3'b100:  cond =  lt;
      3'b101:  cond = !lt;
      3'b110:  cond =  ltu;
      default: cond = !ltu;
    endcase

  assign flush     = idex_jal || idex_jalr || (idex_branch && cond);
  assign ex_target = idex_jalr ? {alu_y[31:1], 1'b0} : idex_pc + idex_imm;
  // JAL/JALR write the return address, everything else the ALU output.
  wire [31:0] ex_result = (idex_jal || idex_jalr) ? idex_pc + 32'd4 : alu_y;

  // ------------------------- EX/MEM -------------------------
  logic [31:0] exmem_store_data;
  logic [2:0]  exmem_funct3;
  logic        exmem_mem_write;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      exmem_reg_write <= 1'b0; exmem_mem_read <= 1'b0; exmem_mem_write <= 1'b0;
      exmem_rd <= 5'd0; exmem_result <= 32'b0; exmem_store_data <= 32'b0; exmem_funct3 <= 3'b0;
    end else begin
      exmem_reg_write <= idex_reg_write; exmem_mem_read <= idex_mem_read;
      exmem_mem_write <= idex_mem_write;
      exmem_rd <= idex_rd; exmem_result <= ex_result;
      exmem_store_data <= ex_rs2;                       // forwarded value, not the stale one
      exmem_funct3 <= idex_funct3;
    end

  // =========================== MEM ==========================
  logic [31:0] load_data;
  logic [3:0]  wstrb;
  logic        misaligned_unused;
  rv_lsu u_lsu (.funct3(exmem_funct3), .addr_lo(exmem_result[1:0]), .store_data(exmem_store_data),
                .mem_rdata(drdata), .mem_wdata(dwdata), .mem_wstrb(wstrb), .load_data,
                .misaligned(misaligned_unused));
  assign daddr  = {exmem_result[31:2], 2'b00};
  assign dread  = exmem_mem_read;
  assign dwstrb = exmem_mem_write ? wstrb : 4'b0000;

  // ------------------------- MEM/WB -------------------------
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin wb_reg_write <= 1'b0; wb_rd <= 5'd0; wb_data <= 32'b0; end
    else begin
      wb_reg_write <= exmem_reg_write;
      wb_rd        <= exmem_rd;
      wb_data      <= exmem_mem_read ? load_data : exmem_result;   // WB mux, done early
    end
  // =========================== WB ===========================
  // wb_reg_write / wb_rd / wb_data drive the register file write port above.
endmodule
