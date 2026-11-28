// fv_fifo.sv : formal harness for v0_sync_fifo (Volume 0), DEPTH 4. The properties live in the RTL under
// `ifdef FORMAL; the harness only constrains the start: in reset.
module fv_fifo (input wire clk, rst_n, wr, rd, input wire [7:0] wdata);
  wire full, empty; wire [7:0] rdata;
  v0_sync_fifo #(.W(8), .DEPTH(4)) dut (.clk, .rst_n, .wr, .wdata, .full, .rd, .rdata, .empty);
  reg past_valid = 0; always @(posedge clk) past_valid <= 1;
  always @(*) if (!past_valid) assume (!rst_n);
endmodule
