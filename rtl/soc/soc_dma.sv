// soc_dma.sv : a one-channel memory-to-memory DMA engine (Volume 6).
//
// Registers (APB, base 0x1008_0000):
//   0x00 SRC    source byte address (word aligned)
//   0x04 DST    destination byte address (word aligned)
//   0x08 LEN    bytes to copy (multiple of 4)
//   0x0C CTRL   write: bit 0 START, bit 1 IRQ_EN (read back: IRQ_EN)
//   0x10 STATUS bit 0 BUSY, bit 1 DONE, bit 2 ERROR; write 1 to bit 1 or 2 to clear it
// The interrupt (to the PLIC) is DONE && IRQ_EN, or ERROR && IRQ_EN.
//
// Each word is read, then written. An address in RAM goes through the L2 home's coherent DMA port: a read
// returns the newest copy even if a hart holds it dirty in its L1, a write invalidates every L1 copy (I/O
// coherence). Any other address (flash, devices) goes through the device fabric as an AXI4-Lite access.
module soc_dma #(parameter logic [31:0] RAM_BASE = 32'h8000_0000, parameter logic [31:0] RAM_SIZE = 32'h0010_0000) (
  input  logic        clk, rst_n,
  // APB slave
  input  logic        psel, penable, pwrite, input logic [31:0] paddr, pwdata,
  output logic [31:0] prdata,
  output logic        irq,
  // coherent port to the L2 home
  output logic        d_req, d_we, output logic [31:0] d_addr, d_wdata, output logic [3:0] d_wstrb,
  input  logic        d_ack, d_err, input logic [31:0] d_rdata,
  // AXI4-Lite master to the device fabric
  output logic        aw_valid, w_valid, b_ready, ar_valid, r_ready,
  input  logic        aw_ready, w_ready, b_valid, ar_ready, r_valid,
  output logic [31:0] aw_addr, ar_addr, w_data, output logic [3:0] w_strb,
  input  logic [1:0]  b_resp, r_resp, input logic [31:0] r_data
);
  logic [31:0] src, dst, len, buffer;
  logic        irq_en, busy, done, error;
  typedef enum logic [1:0] {D_IDLE, D_READ, D_WRITE} dstate_t;
  dstate_t st;
  logic sent, wsent;                     // AXI address/data already accepted
  wire wr = psel && penable && pwrite;
  function automatic logic ram(input logic [31:0] a); return a >= RAM_BASE && (a - RAM_BASE) < RAM_SIZE; endfunction

  always_comb case (paddr[4:2])
    3'd0: prdata = src; 3'd1: prdata = dst; 3'd2: prdata = len; 3'd3: prdata = {30'b0, irq_en, 1'b0};
    3'd4: prdata = {29'b0, error, done, busy}; default: prdata = '0;
  endcase
  assign irq = irq_en && (done || error);

  wire rd_ram = ram(src), wr_ram = ram(dst);
  assign d_req   = (st == D_READ && rd_ram) || (st == D_WRITE && wr_ram);
  assign d_we    = st == D_WRITE;
  assign d_addr  = st == D_WRITE ? dst : src;
  assign d_wdata = buffer; assign d_wstrb = 4'hF;
  assign ar_valid = st == D_READ && !rd_ram && !sent;  assign ar_addr = src;
  assign r_ready  = st == D_READ && !rd_ram && sent;
  assign aw_valid = st == D_WRITE && !wr_ram && !sent; assign aw_addr = dst;
  assign w_valid  = st == D_WRITE && !wr_ram && !wsent; assign w_data = buffer; assign w_strb = 4'hF;
  assign b_ready  = st == D_WRITE && !wr_ram && sent && wsent;

  task automatic step_done(input logic e);
    if (e) begin error <= 1'b1; busy <= 1'b0; st <= D_IDLE; end
  endtask

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin st <= D_IDLE; busy <= 0; done <= 0; error <= 0; irq_en <= 0; sent <= 0; wsent <= 0; src <= 0; dst <= 0; len <= 0; end
    else begin
      if (wr && !busy) case (paddr[4:2])
        3'd0: src <= pwdata; 3'd1: dst <= pwdata; 3'd2: len <= pwdata;
        3'd3: begin irq_en <= pwdata[1]; if (pwdata[0]) begin busy <= len != 0; done <= len == 0; st <= len != 0 ? D_READ : D_IDLE; sent <= 0; wsent <= 0; end end
        default: ;
      endcase
      if (wr && paddr[4:2] == 3'd4) begin if (pwdata[1]) done <= 1'b0; if (pwdata[2]) error <= 1'b0; end
      unique case (st)
        D_IDLE: ;
        D_READ: if (rd_ram) begin
                  if (d_ack) begin if (d_err) step_done(1'b1); else begin buffer <= d_rdata; st <= D_WRITE; end end
                end else begin
                  if (ar_valid && ar_ready) sent <= 1'b1;
                  if (r_valid && r_ready) begin
                    sent <= 1'b0;
                    if (r_resp != 2'b00) step_done(1'b1); else begin buffer <= r_data; st <= D_WRITE; end
                  end
                end
        D_WRITE: begin
                  automatic logic fin = 1'b0, bad = 1'b0;
                  if (wr_ram) begin if (d_ack) begin fin = 1'b1; bad = d_err; end end
                  else begin
                    if (aw_valid && aw_ready) sent <= 1'b1;
                    if (w_valid && w_ready) wsent <= 1'b1;
                    if (b_valid && b_ready) begin fin = 1'b1; bad = b_resp != 2'b00; sent <= 1'b0; wsent <= 1'b0; end
                  end
                  if (fin) begin
                    if (bad) step_done(1'b1);
                    else begin
                      src <= src + 32'd4; dst <= dst + 32'd4; len <= len - 32'd4;
                      if (len <= 32'd4) begin busy <= 1'b0; done <= 1'b1; st <= D_IDLE; end else st <= D_READ;
                    end
                  end
                end
        default: st <= D_IDLE;
      endcase
    end
endmodule
