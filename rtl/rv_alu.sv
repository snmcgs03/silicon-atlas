// rv_alu.sv : the ten RV32I arithmetic/logic operations.
// op = {funct7[5], funct3}, so the decoder needs no translation table.
module rv_alu (
  input  logic [3:0]  op,
  input  logic [31:0] a, b,
  output logic [31:0] y
);
  always_comb begin
    unique case (op)
      4'b0_000: y = a + b;                               // ADD / ADDI
      4'b1_000: y = a - b;                               // SUB
      4'b0_001: y = a << b[4:0];                         // SLL
      4'b0_010: y = {31'b0, $signed(a) < $signed(b)};    // SLT
      4'b0_011: y = {31'b0, a < b};                      // SLTU
      4'b0_100: y = a ^ b;                               // XOR
      4'b0_101: y = a >> b[4:0];                         // SRL
      4'b1_101: y = $unsigned($signed(a) >>> b[4:0]);    // SRA
      4'b0_110: y = a | b;                               // OR
      4'b0_111: y = a & b;                               // AND
      default:  y = 32'b0;
    endcase
  end
endmodule
