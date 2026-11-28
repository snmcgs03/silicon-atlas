// soc_plic.sv : part of the Volume 6 SoC (split from soc_periph.sv; one module per file).
// ---------------------------------------------------------------- PLIC (SiFive / QEMU virt layout)
//   0x000000 + 4*id        priority of source id (1..NSRC-1), 3 bits
//   0x001000               pending bits
//   0x002000 + 0x80*c      enable bits of context c
//   0x200000 + 0x1000*c    threshold of context c        0x200004 + 0x1000*c   claim (read) / complete (write)
// Context 2h = hart h machine mode (MEIP), 2h+1 = hart h supervisor mode (SEIP), as on QEMU virt.
// Level-triggered gateways: a source that is high becomes pending unless it is already claimed; a claim
// returns the highest-priority enabled pending source above the threshold (lowest id on a tie) and clears
// its pending bit; it can become pending again only after its completion.
module soc_plic #(parameter int N = 2, parameter int NSRC = 32) (
  input  logic clk, rst_n, psel, penable, pwrite, input logic [31:0] paddr, pwdata,
  output logic [31:0] prdata, input logic [NSRC-1:0] src, output logic [N-1:0] meip, seip);
  localparam int NC = 2 * N;
  logic [2:0]      prio [NSRC];
  logic [NSRC-1:0] pend, busy;
  logic [NSRC-1:0] en [NC];
  logic [2:0]      thr [NC];
  wire [25:0] off = paddr[25:0];
  wire wr = psel && penable && pwrite, rd = psel && penable && !pwrite;

  // best candidate per context
  logic [4:0] best [NC];
  logic [NC-1:0] eip;
  for (genvar c = 0; c < NC; c++) begin : g_arb
    soc_plic_arb #(.NSRC(NSRC)) arb (.pend, .en(en[c]), .prio, .thr(thr[c]), .best(best[c]));
    assign eip[c] = best[c] != 0;
  end
  always_comb for (int h = 0; h < N; h++) begin meip[h] = eip[2*h]; seip[h] = eip[2*h+1]; end

  always_comb begin
    prdata = '0;
    if (off < 26'h1000 && off[11:2] < NSRC) prdata = {29'b0, prio[off[11:2]]};
    else if (off == 26'h1000) prdata = 32'(pend);
    for (int c = 0; c < NC; c++) begin
      if (off == 26'(26'h2000 + 26'h80 * c)) prdata = 32'(en[c]);
      if (off == 26'(26'h20_0000 + 26'h1000 * c)) prdata = {29'b0, thr[c]};
      if (off == 26'(26'h20_0004 + 26'h1000 * c)) prdata = {27'b0, best[c]};
    end
  end

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      pend <= '0; busy <= '0;
      for (int i = 0; i < NSRC; i++) prio[i] <= '0;
      for (int c = 0; c < NC; c++) begin en[c] <= '0; thr[c] <= '0; end
    end else begin
      automatic logic [NSRC-1:0] p = pend | (src & ~busy);
      automatic logic [NSRC-1:0] b = busy;
      p[0] = 1'b0;
      for (int c = 0; c < NC; c++) begin
        if (rd && off == 26'(26'h20_0004 + 26'h1000 * c) && best[c] != 0) begin p[best[c]] = 1'b0; b[best[c]] = 1'b1; end
        if (wr && off == 26'(26'h20_0004 + 26'h1000 * c) && pwdata < NSRC) b[pwdata[4:0]] = 1'b0;
        if (wr && off == 26'(26'h2000 + 26'h80 * c)) en[c] <= pwdata[NSRC-1:0];
        if (wr && off == 26'(26'h20_0000 + 26'h1000 * c)) thr[c] <= pwdata[2:0];
      end
      if (wr && off < 26'h1000 && off[11:2] < NSRC) prio[off[11:2]] <= pwdata[2:0];
      pend <= p; busy <= b;
    end
endmodule

