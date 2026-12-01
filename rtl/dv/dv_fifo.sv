// Silicon Atlas, Volume 17: the design under test for the layered testbench.
// A synchronous first-word-fall-through FIFO, DEPTH a power of two.
module dv_fifo #(parameter int W = 8, parameter int DEPTH = 4) (
  input  logic         clk, rst,
  input  logic         wr, rd,
  input  logic [W-1:0] wdata,
  output logic [W-1:0] rdata,
  output logic         full, empty,
  output logic [$clog2(DEPTH):0] count
);
  localparam int AW = $clog2(DEPTH);
  logic [W-1:0] mem [DEPTH];
  logic [AW-1:0] wp, rp;
`ifdef DV_BUG
  wire push = wr, pop = rd && !empty;           // planted bug for the testbench demo: a push into a full FIFO is accepted
`else
  wire push = wr && !full, pop = rd && !empty;
`endif
  assign full = count == DEPTH;
  assign empty = count == 0;
  assign rdata = empty ? '0 : mem[rp];
  always_ff @(posedge clk) begin
    if (push) mem[wp] <= wdata;
    if (rst) begin wp <= '0; rp <= '0; count <= '0; end
    else begin
      if (push) wp <= wp + 1'b1;
      if (pop) rp <= rp + 1'b1;
      count <= count + (AW+1)'(push) - (AW+1)'(pop);
    end
  end
endmodule
