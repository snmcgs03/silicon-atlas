// soc_coh_mux.sv : shares the L2's coherent agent port between the DMA engine (0) and the Debug Module's
// system bus access (1) (Volume 6). Each requester holds req (and its command) until ack; the mux locks onto
// one requester from its first request to its ack, round robin when both wait.
module soc_coh_mux (
  input  logic        clk, rst_n,
  input  logic [1:0]  req, we,
  input  logic [31:0] addr [2], wdata [2],
  input  logic [3:0]  wstrb [2],
  output logic [1:0]  ack,
  output logic        err,
  output logic [31:0] rdata,
  // to the L2 (soc_l2 d_* port)
  output logic        d_req, d_we,
  output logic [31:0] d_addr, d_wdata,
  output logic [3:0]  d_wstrb,
  input  logic        d_ack, d_err,
  input  logic [31:0] d_rdata
);
  logic busy, own, last;
  wire  pick = (req[0] && req[1]) ? !last : req[1];
  wire  sel  = busy ? own : pick;
  assign d_req = busy ? req[own] : |req;
  assign d_we = we[sel]; assign d_addr = addr[sel]; assign d_wdata = wdata[sel]; assign d_wstrb = wstrb[sel];
  assign ack = d_ack ? (sel ? 2'b10 : 2'b01) : 2'b00;
  assign err = d_err; assign rdata = d_rdata;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin busy <= 1'b0; own <= 1'b0; last <= 1'b1; end
    else if (d_ack) begin busy <= 1'b0; last <= sel; end
    else if (!busy && |req) begin busy <= 1'b1; own <= pick; end
endmodule
