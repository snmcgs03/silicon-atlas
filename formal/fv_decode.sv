// fv_decode.sv : the generated SoC's mask decode (GEN = 1, values from build/socgen/atlas: the reference map)
// equals the hand-written decode (GEN = 0) for every one of the 2^32 addresses. Proved by SAT (tools/socgen/prove_decode.sh).
module fv_decode (input logic [31:0] a, output logic ok);
  `include "decode_params.svh"          // SEN, SBASE, SMASK written by prove_decode.sh from the generated top
  logic [11:0] ref_sel, gen_sel;
  soc_apb_decode #(.NS(12))                                             hand (.a, .sel(ref_sel));
  soc_apb_decode #(.NS(12), .GEN(1'b1), .SEN(SEN), .SBASE(SBASE), .SMASK(SMASK)) gen (.a, .sel(gen_sel));
  assign ok = ref_sel == gen_sel;
endmodule
