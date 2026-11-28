// soc_apb.sv : device fabric of the SoC (Volume 6). M AXI4-Lite slave ports (0: the harts' uncached
// accesses, from the L2 home; 1: the DMA engine's device accesses; 2: the Debug Module's system bus
// access) are arbitrated round robin, one transaction at a time, and bridged to an APB bus with one
// PSEL per device.
//
//   region                        device                 slot
//   0x0000_0000 - 0x0000_0FFF     Debug Module            10  (halt loop 0x800, exception 0x808, PULP riscv-dbg)
//   0x0000_1000 - 0x0000_1FFF     boot ROM (4 KiB)        0
//   0x0010_0000 - 0x0010_0FFF     test device (exit)      1
//   0x0200_0000 - 0x0200_FFFF     CLINT                   2
//   0x0C00_0000 - 0x0FFF_FFFF     PLIC                    3
//   0x1000_0000 - 0x1000_0FFF     UART (16550)            4
//   0x1006_0000 - 0x1006_0FFF     GPIO                    5
//   0x1008_0000 - 0x1008_0FFF     DMA engine registers    6
//   0x2000_0000 - 0x2FFF_FFFF     SPI flash XIP window    7   (16 MiB, aliased)
//   0x1004_0000 - 0x1004_0FFF     SPI controller regs     8
//   0x1009_0000 - 0x1009_0FFF     watchdog                9
//   anything else                 decode error: SLVERR, no APB access
//
// APB: SETUP (PSEL=1, PENABLE=0) one clock, then ACCESS (PENABLE=1) until PREADY; PSLVERR becomes the
// AXI response SLVERR (2'b10).
// GEN = 1 (generated SoCs, tools/socgen): slot k decodes (a & ~SMASK[k]) == SBASE[k] when SEN[k]; regions are
// powers of two, aligned to their size (the generator checks), so the decode is one comparison per slot.
module soc_apb #(parameter int NS = 11, parameter int M = 3,
                 parameter bit GEN = 1'b0, parameter logic [NS-1:0] SEN = '0,
                 parameter logic [NS*32-1:0] SBASE = '0, parameter logic [NS*32-1:0] SMASK = '0) (
  input  logic          clk, rst_n,
  // M AXI4-Lite slave ports: index 0 = harts (via L2), 1 = DMA, 2 = debug system bus access
  input  logic [M-1:0]  aw_valid, w_valid, b_ready, ar_valid, r_ready,
  output logic [M-1:0]  aw_ready, w_ready, b_valid, ar_ready, r_valid,
  input  logic [31:0]   aw_addr [M], w_data [M], ar_addr [M],
  input  logic [3:0]    w_strb [M],
  output logic [1:0]    b_resp [M], r_resp [M],
  output logic [31:0]   r_data [M],
  // APB master
  output logic [NS-1:0] psel,
  output logic          penable, pwrite,
  output logic [31:0]   paddr, pwdata,
  output logic [3:0]    pstrb,
  input  logic [31:0]   prdata [NS],
  input  logic [NS-1:0] pready, pslverr
);
  typedef enum logic [2:0] {A_IDLE, A_SETUP, A_ACCESS, A_RESP} astate_t;
  astate_t st;
  localparam int PW = (M > 1) ? $clog2(M) : 1;
  logic [PW-1:0] port, last;
  logic       wr, slverr;
  logic [31:0] addr, wdata, rdata;
  logic [3:0]  strb;
  logic [NS-1:0] sel;


  // a port has a request when it has a read address, or a write address and its data; round robin from last+1
  logic [M-1:0]  has;
  logic [PW-1:0] pick;
  always_comb begin
    for (int k = 0; k < M; k++) has[k] = (aw_valid[k] && w_valid[k]) || ar_valid[k];
    pick = '0;
    for (int k = M; k >= 1; k--) begin
      automatic int c = (int'(last) + k) % M;
      if (has[c]) pick = PW'(c);
    end
  end

  // address decode (module soc_apb_decode below), for the write and the read address of the picked port
  logic [NS-1:0] sel_aw, sel_ar;
  soc_apb_decode #(.NS(NS), .GEN(GEN), .SEN(SEN), .SBASE(SBASE), .SMASK(SMASK)) dec_aw (.a(aw_addr[pick]), .sel(sel_aw));
  soc_apb_decode #(.NS(NS), .GEN(GEN), .SEN(SEN), .SBASE(SBASE), .SMASK(SMASK)) dec_ar (.a(ar_addr[pick]), .sel(sel_ar));

  always_comb begin
    aw_ready = '0; w_ready = '0; ar_ready = '0; b_valid = '0; r_valid = '0;
    for (int k = 0; k < M; k++) begin b_resp[k] = 2'b00; r_resp[k] = 2'b00; r_data[k] = rdata; end
    if (st == A_IDLE && |has) begin
      if (aw_valid[pick] && w_valid[pick]) begin aw_ready[pick] = 1'b1; w_ready[pick] = 1'b1; end
      else ar_ready[pick] = 1'b1;
    end
    if (st == A_RESP) begin
      if (wr) begin b_valid[port] = 1'b1; b_resp[port] = slverr ? 2'b10 : 2'b00; end
      else    begin r_valid[port] = 1'b1; r_resp[port] = slverr ? 2'b10 : 2'b00; end
    end
  end
  assign psel    = (st == A_SETUP || st == A_ACCESS) ? sel : '0;
  assign penable = st == A_ACCESS;
  assign pwrite  = wr; assign paddr = addr; assign pwdata = wdata; assign pstrb = wr ? strb : 4'b0;

  logic [31:0] prd; logic prdy, perr;
  always_comb begin
    prd = '0; prdy = 1'b0; perr = 1'b0;
    for (int k = 0; k < NS; k++) if (sel[k]) begin prd = prdata[k]; prdy = pready[k]; perr = pslverr[k]; end
  end

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin st <= A_IDLE; last <= PW'(M - 1); port <= '0; wr <= 1'b0; slverr <= 1'b0; sel <= '0; end
    else unique case (st)
      A_IDLE: if (|has) begin
        port <= pick; last <= pick;
        if (aw_valid[pick] && w_valid[pick]) begin
          wr <= 1'b1; addr <= aw_addr[pick]; wdata <= w_data[pick]; strb <= w_strb[pick]; sel <= sel_aw;
          if (sel_aw == '0) begin slverr <= 1'b1; st <= A_RESP; end else st <= A_SETUP;
        end else begin
          wr <= 1'b0; addr <= ar_addr[pick]; sel <= sel_ar; rdata <= '0;
          if (sel_ar == '0) begin slverr <= 1'b1; st <= A_RESP; end else st <= A_SETUP;
        end
      end
      A_SETUP: st <= A_ACCESS;
      A_ACCESS: if (prdy) begin rdata <= prd; slverr <= perr; st <= A_RESP; end
      A_RESP: if ((wr && b_ready[port]) || (!wr && r_ready[port])) begin st <= A_IDLE; slverr <= 1'b0; end
      default: st <= A_IDLE;
    endcase
endmodule

