// mc_alu.sv : integer execution unit for RV32I + M (multiply) + Zba/Zbb/Zbc/Zbs + Zicond.
// Division is not here: it is iterative and lives in mc_div.sv.
module mc_alu (
  input  logic [5:0]  op,          // one of the A_* codes in mc_defs.svh
  input  logic [31:0] a, b,
  output logic [31:0] y
);
  `include "mc_defs.svh"
  wire [4:0] sh = b[4:0];

  // 33x33 signed products cover MULH (s x s), MULHSU (s x u) and MULHU (u x u).
  wire signed [32:0] as = {a[31], a}, au = {1'b0, a};
  wire signed [32:0] bs = {b[31], b}, bu = {1'b0, b};
  wire signed [65:0] p_ss = as * bs, p_su = as * bu, p_uu = au * bu;

  // Carry-less multiply: XOR instead of ADD when summing the partial products.
  logic [63:0] cl;
  always_comb begin
    cl = 64'b0;
    for (int k = 0; k < 32; k++) if (b[k]) cl ^= ({32'b0, a} << k);
  end

  logic [5:0] lz, tz, pc;
  always_comb begin
    lz = 6'd32; for (int k = 0;  k < 32; k++) if (a[k]) lz = 6'(31 - k);   // last hit = highest set bit
    tz = 6'd32; for (int k = 31; k >= 0; k--) if (a[k]) tz = 6'(k);       // last hit = lowest set bit
    pc = 6'd0;  for (int k = 0;  k < 32; k++) pc += {5'b0, a[k]};
  end

  always_comb begin
    unique case (op)
      A_ADD:    y = a + b;
      A_SUB:    y = a - b;
      A_SLL:    y = a << sh;
      A_SLT:    y = {31'b0, $signed(a) < $signed(b)};
      A_SLTU:   y = {31'b0, a < b};
      A_XOR:    y = a ^ b;
      A_SRL:    y = a >> sh;
      A_SRA:    y = $unsigned($signed(a) >>> sh);
      A_OR:     y = a | b;
      A_AND:    y = a & b;
      A_MUL:    y = p_uu[31:0];                 // low half is the same for every signedness
      A_MULH:   y = p_ss[63:32];
      A_MULHSU: y = p_su[63:32];
      A_MULHU:  y = p_uu[63:32];
      A_SH1ADD: y = (a << 1) + b;
      A_SH2ADD: y = (a << 2) + b;
      A_SH3ADD: y = (a << 3) + b;
      A_ANDN:   y = a & ~b;
      A_ORN:    y = a | ~b;
      A_XNOR:   y = ~(a ^ b);
      A_CLZ:    y = {26'b0, lz};
      A_CTZ:    y = {26'b0, tz};
      A_CPOP:   y = {26'b0, pc};
      A_MAX:    y = ($signed(a) < $signed(b)) ? b : a;
      A_MAXU:   y = (a < b) ? b : a;
      A_MIN:    y = ($signed(a) < $signed(b)) ? a : b;
      A_MINU:   y = (a < b) ? a : b;
      A_SEXTB:  y = {{24{a[7]}}, a[7:0]};
      A_SEXTH:  y = {{16{a[15]}}, a[15:0]};
      A_ZEXTH:  y = {16'b0, a[15:0]};
      A_ROL:    y = (a << sh) | (a >> (6'd32 - {1'b0, sh}));
      A_ROR:    y = (a >> sh) | (a << (6'd32 - {1'b0, sh}));
      A_ORCB:   y = {{8{|a[31:24]}}, {8{|a[23:16]}}, {8{|a[15:8]}}, {8{|a[7:0]}}};
      A_REV8:   y = {a[7:0], a[15:8], a[23:16], a[31:24]};
      A_CLMUL:  y = cl[31:0];
      A_CLMULH: y = cl[63:32];
      A_CLMULR: y = cl[62:31];
      A_BCLR:   y = a & ~(32'b1 << sh);
      A_BEXT:   y = {31'b0, a[sh]};
      A_BINV:   y = a ^ (32'b1 << sh);
      A_BSET:   y = a | (32'b1 << sh);
      A_CZEQZ:  y = (b == 32'b0) ? 32'b0 : a;
      A_CZNEZ:  y = (b != 32'b0) ? 32'b0 : a;
      A_PASSB:  y = b;
      default:  y = 32'b0;
    endcase
  end
endmodule
