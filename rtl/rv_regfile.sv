// rv_regfile.sv : 32 x 32-bit register file, two read ports, one write port.
// x0 reads as zero and ignores writes.
// BYPASS = 1 makes a read see a value being written in the same cycle
// (needed by the pipeline, where WB and ID overlap in time).
module rv_regfile #(parameter bit BYPASS = 1'b0) (
  input  logic        clk,
  input  logic        we,
  input  logic [4:0]  waddr,
  input  logic [31:0] wdata,
  input  logic [4:0]  raddr1, raddr2,
  output logic [31:0] rdata1, rdata2
);
  logic [31:0] x [1:31];

  always_ff @(posedge clk)
    if (we && waddr != 5'd0) x[waddr] <= wdata;

  always_comb begin
    rdata1 = (raddr1 == 5'd0) ? 32'b0 : x[raddr1];
    rdata2 = (raddr2 == 5'd0) ? 32'b0 : x[raddr2];
    if (BYPASS && we && waddr != 5'd0) begin
      if (waddr == raddr1) rdata1 = wdata;
      if (waddr == raddr2) rdata2 = wdata;
    end
  end
endmodule
