// rv_core_single.sv : single-cycle RV32I + Zicsr core with machine-mode traps.
// Every instruction is fetched, decoded, executed and committed in one clock.
// Memories are outside the core and must read combinationally.
module rv_core_single #(parameter logic [31:0] RESET_PC = 32'h0000_0000) (
  input  logic        clk, rst_n,
  // instruction memory
  output logic [31:0] iaddr,
  input  logic [31:0] idata,
  // data memory
  output logic [31:0] daddr,
  output logic [31:0] dwdata,
  output logic [3:0]  dwstrb,      // non-zero = write these bytes
  output logic        dread,
  input  logic [31:0] drdata,
  // interrupt request lines (level sensitive)
  input  logic        irq_soft, irq_timer, irq_ext
);
  // ---------------- fetch ----------------
  logic [31:0] pc, pc_next;
  wire  [31:0] pc_plus4 = pc + 32'd4;
  assign iaddr = pc;
  wire  [31:0] instr = idata;

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) pc <= RESET_PC;
    else        pc <= pc_next;

  // ---------------- decode ----------------
  wire [4:0] rs1 = instr[19:15], rs2 = instr[24:20], rd = instr[11:7];
  wire [2:0] funct3 = instr[14:12];

  logic [31:0] imm;
  logic [3:0]  alu_op;
  logic [1:0]  a_sel, wb_sel;
  logic        b_sel, reg_write, mem_read, mem_write, branch, jal, jalr;
  logic        csr_op, ecall, ebreak, mret, illegal;

  rv_decode u_decode (.*);

  logic [31:0] rs1_val, rs2_val, wb_data;
  logic        trap;
  rv_regfile #(.BYPASS(1'b0)) u_regfile (
    .clk, .we(reg_write && !trap), .waddr(rd), .wdata(wb_data),
    .raddr1(rs1), .raddr2(rs2), .rdata1(rs1_val), .rdata2(rs2_val));

  // ---------------- execute ----------------
  wire [31:0] alu_a = (a_sel == 2'd1) ? pc : (a_sel == 2'd2) ? 32'b0 : rs1_val;
  wire [31:0] alu_b = b_sel ? imm : rs2_val;
  logic [31:0] alu_y;
  rv_alu u_alu (.op(alu_op), .a(alu_a), .b(alu_b), .y(alu_y));

  // branch comparator
  wire eq  = (rs1_val == rs2_val);
  wire lt  = ($signed(rs1_val) < $signed(rs2_val));
  wire ltu = (rs1_val < rs2_val);
  logic cond;
  always_comb
    unique case (funct3)
      3'b000:  cond =  eq;    // BEQ
      3'b001:  cond = !eq;    // BNE
      3'b100:  cond =  lt;    // BLT
      3'b101:  cond = !lt;    // BGE
      3'b110:  cond =  ltu;   // BLTU
      default: cond = !ltu;   // BGEU
    endcase

  wire        taken     = jal || jalr || (branch && cond);
  wire [31:0] pc_target = jalr ? {alu_y[31:1], 1'b0}     // (rs1 + imm) with bit 0 cleared
                               : pc + imm;               // pc-relative

  // ---------------- memory ----------------
  logic [31:0] load_data;
  logic [3:0]  wstrb;
  logic        misaligned;
  rv_lsu u_lsu (.funct3, .addr_lo(alu_y[1:0]), .store_data(rs2_val), .mem_rdata(drdata),
                .mem_wdata(dwdata), .mem_wstrb(wstrb), .load_data, .misaligned);
  assign daddr  = {alu_y[31:2], 2'b00};
  assign dread  = mem_read && !trap;
  assign dwstrb = (mem_write && !trap) ? wstrb : 4'b0000;

  // ---------------- traps and CSRs ----------------
  logic [31:0] csr_rdata, irq_cause, trap_vector, mepc;
  logic        csr_illegal, irq_take;

  logic        exc;
  logic [31:0] exc_cause, exc_tval;
  always_comb begin
    exc = 1'b1; exc_cause = 32'd0; exc_tval = 32'b0;
    if      (illegal || csr_illegal)      begin exc_cause = 32'd2;  exc_tval = instr;     end
    else if (taken && pc_target[1])       begin exc_cause = 32'd0;  exc_tval = pc_target; end
    else if (ecall)                       begin exc_cause = 32'd11;                       end
    else if (ebreak)                      begin exc_cause = 32'd3;                        end
    else if (mem_read  && misaligned)     begin exc_cause = 32'd4;  exc_tval = alu_y;     end
    else if (mem_write && misaligned)     begin exc_cause = 32'd6;  exc_tval = alu_y;     end
    else                                  exc = 1'b0;
  end

  assign trap = irq_take || exc;            // an interrupt wins over the current instruction
  rv_csr u_csr (
    .clk, .rst_n, .csr_op, .funct3, .addr(instr[31:20]), .rs1_field(rs1), .rs1_val,
    .rdata(csr_rdata), .csr_illegal,
    .trap, .trap_cause(irq_take ? irq_cause : exc_cause), .trap_tval(irq_take ? 32'b0 : exc_tval),
    .trap_pc(pc), .mret(mret && !trap),
    .irq_soft, .irq_timer, .irq_ext, .irq_take, .irq_cause, .trap_vector, .mepc);

  // ---------------- write back and next pc ----------------
  always_comb
    unique case (wb_sel)
      2'd0:    wb_data = alu_y;
      2'd1:    wb_data = load_data;
      2'd2:    wb_data = pc_plus4;
      default: wb_data = csr_rdata;
    endcase

  always_comb begin
    if      (trap)  pc_next = trap_vector;
    else if (mret)  pc_next = mepc;
    else if (taken) pc_next = pc_target;
    else            pc_next = pc_plus4;
  end
endmodule
