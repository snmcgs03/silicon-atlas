// Silicon Atlas, Volume 17: the FIFO's properties, proved for every input sequence by Yosys (SAT).
// Immediate assertions with $past, the subset open-source formal reads; the SVA form is in the chapter.
module dv_fifo_props (
  input logic clk, rst, wr, rd, full, empty,
  input logic [2:0] count
);
  logic past_ok = 1'b0;
  always @(posedge clk) past_ok <= !rst;
  always @(posedge clk) if (!rst) begin
    assert (count <= 3'd4);                                   // never overflows
    assert (full == (count == 3'd4) && empty == (count == 3'd0));
    if (past_ok) begin
      assert (count == $past(count) + ($past(wr) && !$past(full)) - ($past(rd) && !$past(empty)));
      if ($past(full) && $past(wr) && !$past(rd)) assert (full);   // a push into a full FIFO is dropped
    end
  end
endmodule

module dv_fifo_formal (input logic clk, rst, wr, rd, input logic [7:0] wdata);
  logic [7:0] rdata; logic full, empty; logic [2:0] count;
  dv_fifo #(.W(8), .DEPTH(4)) dut(.*);
  dv_fifo_props props(.*);
endmodule
