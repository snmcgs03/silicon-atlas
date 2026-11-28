// atlas_arty_top.sv : the SoC on a Digilent Arty A7-100T (Volume 6). Board resources and how they are used:
//   CLK100MHZ (E3)          -> MMCME2_BASE -> 50 MHz system clock (the SoC's timebase: 50 MHz)
//   ck_rst (C2, active low) -> reset, released synchronously once the MMCM is locked
//   USB-UART (D10 out, A9)  -> soc_uart; 115200 baud = DLL 27 at 50 MHz (software sets it; reset DLL = 1 = 3.125 Mbaud)
//   QSPI flash              -> soc_spi; SCK through STARTUPE2 (the configuration clock pin), CS#/DQ0-3 on L13/K17/K18/L14/M14;
//                              the boot image lives at flash offset 4 MiB (XIP_OFFSET), above the bitstream
//   LEDs LD4-LD7            -> GPIO OUT[3:0]; switches SW0-SW3 -> GPIO IN[3:0] (SW0 = boot strap: 1 = jump to RAM)
//   Pmod JA                 -> JTAG for OpenOCD (JA1 TCK, JA2 TMS, JA3 TDI, JA4 TDO, JA7 TRST#), e.g. an FT2232H probe
//   main memory             -> axi_bram, 256 KiB of block RAM at 0x8000_0000 (DDR3 needs Xilinx MIG: see the book)
// One hart: the 2-hart SoC with its double-precision FPUs and vector units does not fit an XC7A100T.
module atlas_arty_top #(parameter int RAM_BYTES = 256 * 1024) (
  input  logic       CLK100MHZ, ck_rst,
  output logic       uart_rxd_out,
  input  logic       uart_txd_in,
  output logic       qspi_cs,
  inout  wire  [3:0] qspi_dq,
  output logic [3:0] led,
  input  logic [3:0] sw,
  input  logic       jtag_tck, jtag_tms, jtag_tdi, jtag_trst_n,
  output logic       jtag_tdo
);
  // ---------------- clock and reset ----------------
  logic clk, clk_fb, locked;
  MMCME2_BASE #(.CLKIN1_PERIOD(10.0), .CLKFBOUT_MULT_F(10.0), .CLKOUT0_DIVIDE_F(20.0)) i_mmcm (   // 1000 MHz VCO / 20
    .CLKIN1(CLK100MHZ), .CLKFBIN(clk_fb), .CLKFBOUT(clk_fb), .CLKOUT0(clk), .LOCKED(locked),
    .RST(1'b0), .PWRDWN(1'b0),
    .CLKFBOUTB(), .CLKOUT0B(), .CLKOUT1(), .CLKOUT1B(), .CLKOUT2(), .CLKOUT2B(), .CLKOUT3(), .CLKOUT3B(),
    .CLKOUT4(), .CLKOUT5(), .CLKOUT6());
  logic [3:0] rst_sync;
  always_ff @(posedge clk or negedge ck_rst)
    if (!ck_rst) rst_sync <= '0; else rst_sync <= {rst_sync[2:0], locked};
  wire rst_n = rst_sync[3];

  // ---------------- the SoC ----------------
  logic aw_valid, w_valid, b_ready, ar_valid, r_ready, aw_ready, w_ready, b_valid, ar_ready, r_valid, w_last, r_last;
  logic [31:0] aw_addr, ar_addr, w_data, r_data, gpio_out, gpio_oe, exit_data;
  logic [7:0]  aw_len, ar_len;
  logic [3:0]  aw_id, ar_id, b_id, r_id, w_strb;
  logic [2:0]  aw_size, ar_size;
  logic [1:0]  aw_burst, ar_burst, b_resp, r_resp;
  logic        spi_sck, spi_cs_n, spi_mosi, spi_mosi_oe, wdt_reset, ndmreset, exit_valid;
  logic [3:0]  spi_dq;
  // the watchdog's reset request resets the SoC (held for 16 clocks)
  logic [4:0] wdt_hold;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) wdt_hold <= '0; else if (wdt_reset) wdt_hold <= 5'd16; else if (wdt_hold != 0) wdt_hold <= wdt_hold - 1'b1;
  wire soc_rst_n = rst_n && wdt_hold == 0;

  soc_top #(.N(1), .L1_SETS(64), .L2_SETS(256), .RAM_SIZE(RAM_BYTES), .XIP_OFFSET(24'h40_0000),
            .ROM_INIT("bootrom.hex")) soc (
    .clk, .rst_n(soc_rst_n),
    .aw_valid, .w_valid, .b_ready, .ar_valid, .r_ready, .aw_ready, .w_ready, .b_valid, .ar_ready, .r_valid,
    .aw_addr, .ar_addr, .w_data, .aw_len, .ar_len, .aw_id, .ar_id, .b_id, .r_id, .aw_size, .ar_size,
    .aw_burst, .ar_burst, .w_strb, .w_last, .b_resp, .r_resp, .r_data, .r_last,
    .spi_sck, .spi_cs_n, .spi_mosi, .spi_mosi_oe, .spi_dq, .uart_tx(uart_rxd_out), .uart_rx(uart_txd_in), .wdt_reset,
    .jtag_tck, .jtag_tms, .jtag_tdi, .jtag_trst_n, .jtag_tdo, .ndmreset, .debug_mode(),
    .gpio_in({28'b0, sw}), .gpio_out, .gpio_oe, .exit_valid, .exit_data,
    .pad_i(8'hFF), .pad_o(), .pad_oe(), .pad_pu(), .clk_rtc(clk), .rtc_pwr_on(1'b1), .rtc_iso(1'b0),   // pads not on the Arty pin-out yet
    // verification outputs: unused on the board
    .retire(), .retire_pc(), .retire_insn(), .cm_valid(), .cm_write(), .cm_atomic(), .cm_addr(), .cm_wdata(),
    .cm_rdata(), .cm_insn(), .cm_wstrb(), .d_st(), .d_line(), .d_data(), .d_l2_valid(), .d_l2_dirty(), .d_l2_line(),
    .d_l2_data(), .d_l2_dir(), .dma_ack(), .dma_we(), .dma_addr(), .dma_wdata(), .dma_rdata(), .ev_l1(), .ev_sb(), .ev_l2());
  assign led = gpio_out[3:0];

  axi_bram #(.BYTES(RAM_BYTES)) ram (.clk, .rst_n,
    .aw_valid, .w_valid, .b_ready, .ar_valid, .r_ready, .aw_ready, .w_ready, .b_valid, .ar_ready, .r_valid,
    .aw_id, .ar_id, .b_id, .r_id, .aw_addr, .ar_addr, .w_data, .aw_len, .ar_len, .w_strb, .w_last,
    .b_resp, .r_resp, .r_data, .r_last);

  // ---------------- QSPI flash ----------------
  // IO0 is driven by the SoC except in quad data phases; IO1-3 are inputs (pulled up in the XDC; IO2 = WP#,
  // IO3 = HOLD# must stay high in single-line mode)
  assign qspi_cs    = spi_cs_n;
  assign qspi_dq[0] = spi_mosi_oe ? spi_mosi : 1'bz;
  assign qspi_dq[3:1] = 3'bzzz;
  assign spi_dq     = qspi_dq;
  // the flash clock pin is the FPGA's configuration clock (CCLK): reachable only through STARTUPE2
  STARTUPE2 #(.PROG_USR("FALSE")) i_startup (
    .USRCCLKO(spi_sck), .USRCCLKTS(1'b0), .USRDONEO(1'b1), .USRDONETS(1'b1),
    .CLK(1'b0), .GSR(1'b0), .GTS(1'b0), .KEYCLEARB(1'b1), .PACK(1'b0),
    .CFGCLK(), .CFGMCLK(), .EOS(), .PREQ());
endmodule
