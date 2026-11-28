// soc_rom.sv : part of the Volume 6 SoC (split from soc_periph.sv; one module per file).
// ---------------------------------------------------------------- boot ROM: 4 KiB, read-only
module soc_rom #(parameter int WORDS = 1024, parameter string INIT = "") (
  input  logic clk, psel, penable, pwrite, input logic [31:0] paddr, output logic [31:0] prdata, output logic pslverr);
  logic [31:0] rom [WORDS];
  initial begin for (int i = 0; i < WORDS; i++) rom[i] = 32'h0000_0013; if (INIT != "") $readmemh(INIT, rom); end
  assign prdata = rom[paddr[$clog2(WORDS)+1:2]];
  assign pslverr = psel && pwrite;                               // writes to ROM are errors
endmodule

