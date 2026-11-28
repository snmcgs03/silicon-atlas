// xilinx_stubs.sv : behavioural stand-ins for the two Xilinx primitives in rtl/fpga/atlas_arty_top.sv, for
// simulation only (Vivado uses the real ones). MMCME2_BASE: CLKOUT0 = CLKIN1 / 2, LOCKED after 64 input clocks.
// STARTUPE2: USRCCLKO is the flash clock; the testbench reads it from the instance.
module MMCME2_BASE #(parameter real CLKIN1_PERIOD = 10.0, parameter real CLKFBOUT_MULT_F = 10.0,
                     parameter real CLKOUT0_DIVIDE_F = 20.0) (
  input logic CLKIN1, CLKFBIN, RST, PWRDWN,
  output logic CLKFBOUT, CLKOUT0, LOCKED,
  output logic CLKFBOUTB, CLKOUT0B, CLKOUT1, CLKOUT1B, CLKOUT2, CLKOUT2B, CLKOUT3, CLKOUT3B, CLKOUT4, CLKOUT5, CLKOUT6);
  int n = 0;
  initial begin CLKOUT0 = 0; LOCKED = 0; end
  always @(posedge CLKIN1) begin CLKOUT0 <= !CLKOUT0; if (n < 64) n <= n + 1; else LOCKED <= 1; end
  assign CLKFBOUT = CLKIN1;
endmodule
module STARTUPE2 #(parameter PROG_USR = "FALSE") (
  input logic USRCCLKO, USRCCLKTS, USRDONEO, USRDONETS, CLK, GSR, GTS, KEYCLEARB, PACK,
  output logic CFGCLK, CFGMCLK, EOS, PREQ);
  assign EOS = 1'b1;
endmodule
