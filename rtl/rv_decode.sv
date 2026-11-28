// rv_decode.sv : RV32I + Zicsr instruction decoder (pure combinational logic)
// Turns the 32 instruction bits into the immediate and the control signals
// that steer the datapath. No state, no clock.
module rv_decode (
  input  logic [31:0] instr,
  output logic [31:0] imm,        // sign-extended immediate for this format
  output logic [3:0]  alu_op,     // {funct7[5], funct3}; see rv_alu.sv
  output logic [1:0]  a_sel,      // ALU input A: 0 = rs1, 1 = pc, 2 = zero
  output logic        b_sel,      // ALU input B: 0 = rs2, 1 = imm
  output logic [1:0]  wb_sel,     // write-back: 0 = ALU, 1 = memory, 2 = pc+4, 3 = CSR
  output logic        reg_write,  // instruction writes rd
  output logic        mem_read,   // load
  output logic        mem_write,  // store
  output logic        branch,     // conditional branch
  output logic        jal,
  output logic        jalr,
  output logic        csr_op,     // CSRRW/S/C[I]
  output logic        ecall,
  output logic        ebreak,
  output logic        mret,
  output logic        illegal     // not a valid RV32I/Zicsr instruction
);
  localparam logic [6:0] OP_LUI    = 7'b0110111, OP_AUIPC  = 7'b0010111,
                         OP_JAL    = 7'b1101111, OP_JALR   = 7'b1100111,
                         OP_BRANCH = 7'b1100011, OP_LOAD   = 7'b0000011,
                         OP_STORE  = 7'b0100011, OP_IMM    = 7'b0010011,
                         OP_REG    = 7'b0110011, OP_FENCE  = 7'b0001111,
                         OP_SYSTEM = 7'b1110011;

  wire [6:0] opcode = instr[6:0];
  wire [2:0] funct3 = instr[14:12];
  wire [6:0] funct7 = instr[31:25];

  // The five immediate layouts. Bit 31 is the sign bit in every one of them.
  wire [31:0] imm_i = {{20{instr[31]}}, instr[31:20]};
  wire [31:0] imm_s = {{20{instr[31]}}, instr[31:25], instr[11:7]};
  wire [31:0] imm_b = {{19{instr[31]}}, instr[31], instr[7], instr[30:25], instr[11:8], 1'b0};
  wire [31:0] imm_u = {instr[31:12], 12'b0};
  wire [31:0] imm_j = {{11{instr[31]}}, instr[31], instr[19:12], instr[20], instr[30:21], 1'b0};

  always_comb begin
    // Safe defaults: an instruction that changes nothing.
    imm = imm_i;  alu_op = 4'b0000;  a_sel = 2'd0;  b_sel = 1'b0;  wb_sel = 2'd0;
    reg_write = 1'b0;  mem_read = 1'b0;  mem_write = 1'b0;
    branch = 1'b0;  jal = 1'b0;  jalr = 1'b0;
    csr_op = 1'b0;  ecall = 1'b0;  ebreak = 1'b0;  mret = 1'b0;  illegal = 1'b0;

    unique case (opcode)
      OP_LUI:   begin imm = imm_u; a_sel = 2'd2; b_sel = 1'b1; reg_write = 1'b1; end   // 0 + imm
      OP_AUIPC: begin imm = imm_u; a_sel = 2'd1; b_sel = 1'b1; reg_write = 1'b1; end   // pc + imm
      OP_JAL:   begin imm = imm_j; jal = 1'b1; wb_sel = 2'd2; reg_write = 1'b1; end
      OP_JALR:  begin imm = imm_i; jalr = 1'b1; b_sel = 1'b1; wb_sel = 2'd2; reg_write = 1'b1;
                      illegal = (funct3 != 3'b000); end
      OP_BRANCH:begin imm = imm_b; branch = 1'b1;
                      illegal = (funct3 == 3'b010) || (funct3 == 3'b011); end
      OP_LOAD:  begin imm = imm_i; b_sel = 1'b1; mem_read = 1'b1; wb_sel = 2'd1; reg_write = 1'b1;
                      illegal = (funct3 == 3'b011) || (funct3 == 3'b110) || (funct3 == 3'b111); end
      OP_STORE: begin imm = imm_s; b_sel = 1'b1; mem_write = 1'b1;
                      illegal = (funct3[2] == 1'b1) || (funct3 == 3'b011); end
      OP_IMM:   begin imm = imm_i; b_sel = 1'b1; reg_write = 1'b1;
                      // Only the shifts look at funct7; SRAI is the one with bit 30 set.
                      alu_op = {(funct3 == 3'b101) & instr[30], funct3};
                      if (funct3 == 3'b001) illegal = (funct7 != 7'b0000000);
                      if (funct3 == 3'b101) illegal = (funct7 != 7'b0000000) && (funct7 != 7'b0100000);
                end
      OP_REG:   begin reg_write = 1'b1;
                      alu_op = {instr[30], funct3};
                      illegal = !((funct7 == 7'b0000000) ||
                                  (funct7 == 7'b0100000 && (funct3 == 3'b000 || funct3 == 3'b101)));
                end
      OP_FENCE: begin end                                   // FENCE is a NOP on a one-hart, in-order core
      OP_SYSTEM: begin
        if (funct3 == 3'b000) begin
          unique case (instr[31:7])
            25'b0000000_00000_00000_000_00000: ecall  = 1'b1;
            25'b0000000_00001_00000_000_00000: ebreak = 1'b1;
            25'b0011000_00010_00000_000_00000: mret   = 1'b1;
            25'b0001000_00101_00000_000_00000: ;             // WFI: legal to implement as a NOP
            default: illegal = 1'b1;
          endcase
        end else if (funct3 == 3'b100) begin
          illegal = 1'b1;
        end else begin
          csr_op = 1'b1; wb_sel = 2'd3; reg_write = 1'b1;
        end
      end
      default: illegal = 1'b1;
    endcase
  end
endmodule
