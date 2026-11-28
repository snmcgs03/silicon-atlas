// tt_um_silicon_atlas8.sv : Atlas-8 (Volume 0) in the Tiny Tapeout harness.
// Pins (Tiny Tapeout standard interface):
//   ui_in[7:0]    program byte to load                   uo_out[7:0]  OUT register (last OUT instruction)
//   uio_in[4:0]   load address                            uio_out[6]   out_valid (one clock per OUT)
//   uio_in[5]     load strobe: write ui_in to M[addr]      uio_out[7]   halted
//                 on each rising clock while rst_n is low  uio_oe       8'b1100_0000 (bits 7:6 outputs)
// Load the 32-byte program with rst_n low, release rst_n, and the program runs.
`default_nettype none
module tt_um_silicon_atlas8_eco (
  input  wire [7:0] ui_in,  output wire [7:0] uo_out,
  input  wire [7:0] uio_in, output wire [7:0] uio_out, output wire [7:0] uio_oe,
  input  wire ena, input wire clk, input wire rst_n);
  wire out_valid, halted, carry;
  v0_atlas8 cpu (.clk(clk), .rst_n(rst_n), .out(uo_out), .out_valid(out_valid), .halted(halted), .carry(carry),
                 .ld_we(uio_in[5] & ~rst_n), .ld_addr(uio_in[4:0]), .ld_data(ui_in));
  assign uio_out = {halted, out_valid, ~halted, 5'b0};   // ECO 1: uio[5] = running
  assign uio_oe  = 8'b1110_0000;                          // ECO 1: uio[5] becomes an output
  wire _unused = &{ena, carry, uio_in[7:6], 1'b0};
endmodule
