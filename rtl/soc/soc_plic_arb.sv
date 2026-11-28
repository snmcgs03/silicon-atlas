// soc_plic_arb.sv : the PLIC's per-context choice (Volume 6): among sources that are pending, enabled and above
// the threshold, the highest priority; on a tie the lowest source number. A binary tree of compare-select nodes,
// log2(NSRC) levels deep (5 for 32 sources) instead of a chain of NSRC-1. The left (lower-numbered) input wins
// ties at every node, which gives the lowest number overall. formal/fv_plic_arb.sv proves it equal to the chain.
module soc_plic_arb #(parameter int NSRC = 32) (
  input  logic [NSRC-1:0] pend, en,
  input  logic [2:0]      prio [NSRC],
  input  logic [2:0]      thr,
  output logic [4:0]      best);                   // 0 = none
  localparam int W = 1 << $clog2(NSRC);
  logic [2:0] p [W];
  logic [4:0] id [W];
  always_comb begin
    for (int i = 0; i < W; i++) begin             // leaves: priority of an eligible source, else 0 (never wins)
      p[i] = (i > 0 && i < NSRC && pend[i] && en[i] && prio[i] > thr) ? prio[i] : 3'd0;
      id[i] = 5'(i);
    end
    for (int s = 1; s < W; s = 2 * s)              // levels: node k takes k and k+s; the right one only if strictly higher
      for (int k = 0; k < W; k += 2 * s)
        if (p[k + s] > p[k]) begin p[k] = p[k + s]; id[k] = id[k + s]; end
    best = (p[0] != 0) ? id[0] : 5'd0;
  end
endmodule
