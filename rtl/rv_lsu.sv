// rv_lsu.sv : load/store unit. Memory is 32 bits wide with one write strobe
// per byte, so byte and halfword accesses have to be steered into the right
// byte lanes on a store and picked back out (and extended) on a load.
module rv_lsu (
  input  logic [2:0]  funct3,     // 000 B, 001 H, 010 W, 100 BU, 101 HU
  input  logic [1:0]  addr_lo,    // address bits [1:0]
  input  logic [31:0] store_data, // rs2
  input  logic [31:0] mem_rdata,  // the whole word read from memory
  output logic [31:0] mem_wdata,
  output logic [3:0]  mem_wstrb,  // which bytes a store would write
  output logic [31:0] load_data,
  output logic        misaligned
);
  always_comb begin
    unique case (funct3[1:0])
      2'b00:   begin mem_wdata = {4{store_data[7:0]}};  mem_wstrb = 4'b0001 << addr_lo;          misaligned = 1'b0; end
      2'b01:   begin mem_wdata = {2{store_data[15:0]}}; mem_wstrb = addr_lo[1] ? 4'b1100 : 4'b0011; misaligned = addr_lo[0]; end
      default: begin mem_wdata = store_data;            mem_wstrb = 4'b1111;                     misaligned = |addr_lo; end
    endcase
  end

  logic [7:0]  b;
  logic [15:0] h;
  always_comb begin
    b = mem_rdata[8*addr_lo +: 8];
    h = addr_lo[1] ? mem_rdata[31:16] : mem_rdata[15:0];
    unique case (funct3)
      3'b000:  load_data = {{24{b[7]}}, b};    // LB
      3'b001:  load_data = {{16{h[15]}}, h};   // LH
      3'b100:  load_data = {24'b0, b};         // LBU
      3'b101:  load_data = {16'b0, h};         // LHU
      default: load_data = mem_rdata;          // LW
    endcase
  end
endmodule
