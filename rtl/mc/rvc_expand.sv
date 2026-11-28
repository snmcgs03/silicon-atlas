// rvc_expand.sv : C extension (Zca, RV32) decompressor.
// Every 16-bit instruction is an abbreviation of exactly one 32-bit
// instruction, so the whole C extension is this one combinational table:
// the rest of the core never sees a compressed instruction.
// Includes the floating-point loads and stores of Zcf (C.FLW, C.FSW, C.FLWSP, C.FSWSP)
// and Zcd (C.FLD, C.FSD, C.FLDSP, C.FSDSP).
module rvc_expand (
  input  logic [15:0] c,          // the 16-bit instruction (c[1:0] != 2'b11)
  output logic [31:0] i,          // equivalent 32-bit instruction
  output logic        illegal
);
  // Three-bit register fields name x8..x15 (s0-s1, a0-a5): the most used registers.
  wire [4:0] rd_p  = {2'b01, c[4:2]};    // rd'/rs2' in bits 4:2
  wire [4:0] rs1_p = {2'b01, c[9:7]};    // rs1'/rd' in bits 9:7
  wire [4:0] rd    = c[11:7];            // full register field (CR/CI formats)
  wire [4:0] rs2   = c[6:2];

  // Immediates, reassembled from their scattered bits (see the chapter figure).
  wire [11:0] imm_ci   = {{7{c[12]}}, c[6:2]};                                     // C.ADDI, C.LI, C.ANDI
  wire [11:0] imm_lwsp = {4'b0, c[3:2], c[12], c[6:4], 2'b00};                     // C.LWSP  offset[7:2]
  wire [11:0] imm_swsp = {4'b0, c[8:7], c[12:9], 2'b00};                           // C.SWSP  offset[7:2]
  wire [11:0] imm_lw   = {5'b0, c[5], c[12:10], c[6], 2'b00};                      // C.LW/SW offset[6:2]
  wire [11:0] imm_ld   = {4'b0, c[6:5], c[12:10], 3'b000};                       // C.FLD/FSD offset[7:3]
  wire [11:0] imm_ldsp = {3'b0, c[4:2], c[12], c[6:5], 3'b000};                   // C.FLDSP offset[8:3]
  wire [11:0] imm_sdsp = {3'b0, c[9:7], c[12:10], 3'b000};                        // C.FSDSP offset[8:3]
  wire [11:0] imm_4spn = {2'b0, c[10:7], c[12:11], c[5], c[6], 2'b00};             // C.ADDI4SPN nzuimm[9:2]
  wire [11:0] imm_16sp = {{3{c[12]}}, c[4:3], c[5], c[2], c[6], 4'b0000};          // C.ADDI16SP nzimm[9:4]
  wire [20:0] imm_j    = {{10{c[12]}}, c[8], c[10:9], c[6], c[7], c[2], c[11], c[5:3], 1'b0};
  wire [12:0] imm_b    = {{5{c[12]}}, c[6:5], c[2], c[11:10], c[4:3], 1'b0};
  wire [19:0] imm_lui  = {{15{c[12]}}, c[6:2]};                                    // C.LUI nzimm[17:12]

  // Builders for the 32-bit formats.
  function automatic logic [31:0] I(input logic [11:0] im, input logic [4:0] r1, input logic [2:0] f3, input logic [4:0] d, input logic [6:0] op);
    I = {im, r1, f3, d, op};
  endfunction
  function automatic logic [31:0] S(input logic [11:0] im, input logic [4:0] r2, input logic [4:0] r1, input logic [2:0] f3, input logic [6:0] op);
    S = {im[11:5], r2, r1, f3, im[4:0], op};
  endfunction
  function automatic logic [31:0] R(input logic [6:0] f7, input logic [4:0] r2, input logic [4:0] r1, input logic [2:0] f3, input logic [4:0] d, input logic [6:0] op);
    R = {f7, r2, r1, f3, d, op};
  endfunction
  function automatic logic [31:0] B(input logic [12:0] im, input logic [4:0] r2, input logic [4:0] r1, input logic [2:0] f3);
    B = {im[12], im[10:5], r2, r1, f3, im[4:1], im[11], 7'b1100011};
  endfunction
  function automatic logic [31:0] J(input logic [20:0] im, input logic [4:0] d);
    J = {im[20], im[10:1], im[11], im[19:12], d, 7'b1101111};
  endfunction

  localparam logic [6:0] LOAD = 7'b0000011, STORE = 7'b0100011, OPIMM = 7'b0010011,
                         OP = 7'b0110011, LUI = 7'b0110111, JALR = 7'b1100111,
                         LOADFP = 7'b0000111, STOREFP = 7'b0100111;

  always_comb begin
    i = 32'h0; illegal = 1'b0;
    unique case ({c[1:0], c[15:13]})
      // ---------------- quadrant 0 ----------------
      5'b00_000: begin                                             // C.ADDI4SPN
                   i = I(imm_4spn, 5'd2, 3'b000, rd_p, OPIMM);
                   illegal = (imm_4spn == 12'b0);                  // also catches the all-zero word
                 end
      5'b00_001: i = I(imm_ld, rs1_p, 3'b011, rd_p, LOADFP);       // C.FLD
      5'b00_010: i = I(imm_lw, rs1_p, 3'b010, rd_p, LOAD);         // C.LW
      5'b00_011: i = I(imm_lw, rs1_p, 3'b010, rd_p, LOADFP);       // C.FLW
      5'b00_101: i = S(imm_ld, rd_p, rs1_p, 3'b011, STOREFP);      // C.FSD
      5'b00_111: i = S(imm_lw, rd_p, rs1_p, 3'b010, STOREFP);      // C.FSW
      5'b00_110: i = S(imm_lw, rd_p, rs1_p, 3'b010, STORE);        // C.SW
      // ---------------- quadrant 1 ----------------
      5'b01_000: i = I(imm_ci, rd, 3'b000, rd, OPIMM);             // C.ADDI (C.NOP when rd = 0)
      5'b01_001: i = J(imm_j, 5'd1);                               // C.JAL (RV32 only)
      5'b01_010: i = I(imm_ci, 5'd0, 3'b000, rd, OPIMM);           // C.LI
      5'b01_011: begin
                   if (rd == 5'd2) begin                           // C.ADDI16SP
                     i = I(imm_16sp, 5'd2, 3'b000, 5'd2, OPIMM);
                     illegal = (imm_16sp == 12'b0);
                   end else begin                                  // C.LUI
                     i = {imm_lui, rd, LUI};
                     illegal = ({c[12], c[6:2]} == 6'b0);
                   end
                 end
      5'b01_100: begin
                   unique case (c[11:10])
                     2'b00: begin i = R(7'b0000000, c[6:2], rs1_p, 3'b101, rs1_p, OPIMM); illegal = c[12]; end // C.SRLI
                     2'b01: begin i = R(7'b0100000, c[6:2], rs1_p, 3'b101, rs1_p, OPIMM); illegal = c[12]; end // C.SRAI
                     2'b10: i = I(imm_ci, rs1_p, 3'b111, rs1_p, OPIMM);                                   // C.ANDI
                     default: begin
                       illegal = c[12];                            // RV64 C.SUBW/C.ADDW, Zcb forms
                       unique case (c[6:5])
                         2'b00: i = R(7'b0100000, rd_p, rs1_p, 3'b000, rs1_p, OP);   // C.SUB
                         2'b01: i = R(7'b0000000, rd_p, rs1_p, 3'b100, rs1_p, OP);   // C.XOR
                         2'b10: i = R(7'b0000000, rd_p, rs1_p, 3'b110, rs1_p, OP);   // C.OR
                         default: i = R(7'b0000000, rd_p, rs1_p, 3'b111, rs1_p, OP); // C.AND
                       endcase
                     end
                   endcase
                 end
      5'b01_101: i = J(imm_j, 5'd0);                               // C.J
      5'b01_110: i = B(imm_b, 5'd0, rs1_p, 3'b000);                // C.BEQZ
      5'b01_111: i = B(imm_b, 5'd0, rs1_p, 3'b001);                // C.BNEZ
      // ---------------- quadrant 2 ----------------
      5'b10_000: begin i = R(7'b0000000, c[6:2], rd, 3'b001, rd, OPIMM); illegal = c[12]; end  // C.SLLI
      5'b10_010: begin i = I(imm_lwsp, 5'd2, 3'b010, rd, LOAD); illegal = (rd == 5'd0); end      // C.LWSP
      5'b10_100: begin
                   if (!c[12]) begin
                     if (rs2 == 5'd0) begin i = I(12'b0, rd, 3'b000, 5'd0, JALR); illegal = (rd == 5'd0); end // C.JR
                     else              i = R(7'b0, rs2, 5'd0, 3'b000, rd, OP);                           // C.MV
                   end else begin
                     if (rs2 == 5'd0 && rd == 5'd0) i = 32'h0010_0073;                                  // C.EBREAK
                     else if (rs2 == 5'd0)          i = I(12'b0, rd, 3'b000, 5'd1, JALR);               // C.JALR
                     else                           i = R(7'b0, rs2, rd, 3'b000, rd, OP);               // C.ADD
                   end
                 end
      5'b10_110: i = S(imm_swsp, rs2, 5'd2, 3'b010, STORE);        // C.SWSP
      5'b10_001: i = I(imm_ldsp, 5'd2, 3'b011, rd, LOADFP);        // C.FLDSP
      5'b10_011: i = I(imm_lwsp, 5'd2, 3'b010, rd, LOADFP);        // C.FLWSP
      5'b10_101: i = S(imm_sdsp, rs2, 5'd2, 3'b011, STOREFP);      // C.FSDSP
      5'b10_111: i = S(imm_swsp, rs2, 5'd2, 3'b010, STOREFP);      // C.FSWSP
      default:   illegal = 1'b1;                                   // reserved
    endcase
  end
endmodule
