// axi_bram.sv : on-chip memory as the SoC's DRAM for FPGA builds (Volume 6). AXI4 slave: INCR bursts, IDs echoed
// (one read and one write burst at a time, so responses are in order), 32-bit data, byte strobes.
// Written so FPGA tools infer block RAM: one synchronous read port and one synchronous write port, no reset.
module axi_bram #(parameter int BYTES = 256 * 1024, parameter int IDW = 4) (
  input  logic           clk, rst_n,
  input  logic           aw_valid, w_valid, b_ready, ar_valid, r_ready,
  output logic           aw_ready, w_ready, b_valid, ar_ready, r_valid,
  input  logic [IDW-1:0] aw_id, ar_id,
  output logic [IDW-1:0] b_id, r_id,
  input  logic [31:0]    aw_addr, ar_addr, w_data,
  input  logic [7:0]     aw_len, ar_len,
  input  logic [3:0]     w_strb,
  input  logic           w_last,
  output logic [1:0]     b_resp, r_resp,
  output logic [31:0]    r_data,
  output logic           r_last
);
  localparam int WORDS = BYTES / 4, AW = $clog2(WORDS);
  (* ram_style = "block" *) logic [31:0] mem [WORDS];
  // ---- write: AW, then W beats, then B ----
  logic          w_on; logic [AW-1:0] wa;
  assign aw_ready = !w_on && !b_valid;
  assign w_ready  = w_on;
  assign b_resp   = 2'b00;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin w_on <= 1'b0; b_valid <= 1'b0; b_id <= '0; wa <= '0; end
    else begin
      if (aw_valid && aw_ready) begin w_on <= 1'b1; wa <= aw_addr[AW+1:2]; b_id <= aw_id; end
      if (w_valid && w_ready) begin wa <= wa + 1'b1; if (w_last) begin w_on <= 1'b0; b_valid <= 1'b1; end end
      if (b_valid && b_ready) b_valid <= 1'b0;
    end
  always_ff @(posedge clk)
    if (w_valid && w_ready) for (int b = 0; b < 4; b++) if (w_strb[b]) mem[wa][8*b +: 8] <= w_data[8*b +: 8];
  // ---- read: AR, then one beat per clock from a registered read port ----
  logic          r_on, r_fetch; logic [AW-1:0] ra; logic [7:0] r_left;
  assign ar_ready = !r_on;
  assign r_resp   = 2'b00;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin r_on <= 1'b0; r_valid <= 1'b0; r_fetch <= 1'b0; r_id <= '0; ra <= '0; r_left <= '0; r_last <= 1'b0; end
    else begin
      if (ar_valid && ar_ready) begin r_on <= 1'b1; ra <= ar_addr[AW+1:2]; r_left <= ar_len; r_id <= ar_id; r_fetch <= 1'b1; end
      else if (r_fetch) begin r_fetch <= 1'b0; r_valid <= 1'b1; r_last <= r_left == 0; end   // data of ra is in r_data
      else if (r_valid && r_ready) begin
        r_valid <= 1'b0;
        if (r_last) r_on <= 1'b0;
        else begin ra <= ra + 1'b1; r_left <= r_left - 1'b1; r_fetch <= 1'b1; end
      end
    end
  always_ff @(posedge clk) r_data <= mem[ra];
endmodule
