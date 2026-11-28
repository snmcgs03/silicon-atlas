// fv_plic_arb.sv : the tree arbiter (rtl/soc/soc_plic_arb.sv) equals the specification - the chain the PLIC
// used before: scan sources 1..31, take one only if strictly higher than the best so far - for every input
// (31 pending, 31 enable, 31 x 3 priority and 3 threshold bits: 2^158 cases). Proved by SAT (Yosys).
module fv_plic_arb (input logic [31:0] pend, en, input logic [95:0] pr, input logic [2:0] thr, output logic ok);
  logic [2:0] prio [32];
  for (genvar i = 0; i < 32; i++) assign prio[i] = pr[3*i +: 3];
  logic [4:0] tree, chain;
  soc_plic_arb #(.NSRC(32)) dut (.pend, .en, .prio, .thr, .best(tree));
  always_comb begin
    automatic logic [2:0] bp = '0;
    chain = '0;
    for (int i = 1; i < 32; i++)
      if (pend[i] && en[i] && prio[i] > thr && prio[i] > bp) begin bp = prio[i]; chain = 5'(i); end
  end
  assign ok = tree == chain;
endmodule
