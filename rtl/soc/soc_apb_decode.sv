// soc_apb_decode : address -> one-hot slot select. GEN = 0: the reference SoC's map, written out; GEN = 1: one
// mask compare per enabled slot (generated SoCs). formal/fv_decode.sv proves the two equal for the reference map.
module soc_apb_decode #(parameter int NS = 11, parameter bit GEN = 1'b0, parameter logic [NS-1:0] SEN = '0,
                        parameter logic [NS*32-1:0] SBASE = '0, parameter logic [NS*32-1:0] SMASK = '0) (
  input  logic [31:0]   a,
  output logic [NS-1:0] sel);
  always_comb begin
    sel = '0;
    if (GEN) begin
      for (int k = 0; k < NS; k++)
        if (SEN[k] && ((a & ~SMASK[k*32 +: 32]) == SBASE[k*32 +: 32])) sel[k] = 1'b1;
    end
    else if (a >= 32'h0000_1000 && a < 32'h0000_2000) sel[0] = 1'b1;
    else if (a >= 32'h0010_0000 && a < 32'h0010_1000) sel[1] = 1'b1;
    else if (a >= 32'h0200_0000 && a < 32'h0201_0000) sel[2] = 1'b1;
    else if (a >= 32'h0C00_0000 && a < 32'h1000_0000) sel[3] = 1'b1;
    else if (a >= 32'h1000_0000 && a < 32'h1000_1000) sel[4] = 1'b1;
    else if (a >= 32'h1006_0000 && a < 32'h1006_1000) sel[5] = 1'b1;
    else if (a >= 32'h1008_0000 && a < 32'h1008_1000) sel[6] = 1'b1;
    else if (a >= 32'h2000_0000 && a < 32'h3000_0000) sel[7] = 1'b1;
    else if (a >= 32'h1004_0000 && a < 32'h1004_1000 && NS > 8) sel[8] = 1'b1;
    else if (a >= 32'h1009_0000 && a < 32'h1009_1000 && NS > 9) sel[9] = 1'b1;
    else if (a < 32'h0000_1000 && NS > 10) sel[10] = 1'b1;
    else if (a >= 32'h100A_0000 && a < 32'h100A_1000 && NS > 11) sel[11] = 1'b1;
  end
endmodule
