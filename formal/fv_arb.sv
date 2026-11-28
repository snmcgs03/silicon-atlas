// fv_arb.sv : formal properties of v0_rr_arb (Volume 0), 4 requesters.
module fv_arb (input wire clk, rst_n, input wire [3:0] req);
  wire [3:0] gnt;
  v0_rr_arb #(.N(4)) dut (.clk, .rst_n, .req, .gnt);
  reg past_valid = 0; reg [2:0] w [4];
  always @(*) if (!past_valid) assume (!rst_n);
  integer i;
  always @(posedge clk) begin
    past_valid <= 1;
    for (i = 0; i < 4; i = i + 1)                                      // cycles a requester has waited
      w[i] <= (!rst_n || !req[i] || gnt[i]) ? 3'd0 : w[i] + 3'd1;
  end
  always @(posedge clk) if (past_valid && rst_n) begin
    assert ((gnt & (gnt - 4'd1)) == 0);                                // at most one grant
    assert ((gnt & ~req) == 0);                                        // only to a requester
    assert ((req == 0) || (gnt != 0));                                 // work-conserving
    for (i = 0; i < 4; i = i + 1) assert (w[i] < 4);                   // round robin: wait < 4 cycles
  end
endmodule
