// tb_arty.sv : the Arty A7 board top (rtl/fpga/atlas_arty_top.sv) in simulation: 100 MHz oscillator, reset button,
// the QSPI flash with the bitstream region empty and the boot image at 4 MiB, a 115200-baud terminal on the USB-UART
// (50 MHz / 27 / 16 = 434 clocks per bit at the SoC). Passes when the program's exit reaches the test device.
//   +flash=<hex> the boot image (tools/mkflash.py), placed at flash offset 0x400000     +max=<cycles>
`timescale 1ns/1ps
module tb_arty;
  logic clk100 = 0, ck_rst = 0;
  always #5 clk100 = !clk100;
  logic uart_rxd_out, uart_txd_in, qspi_cs; wire dq0, dq1, dq2, dq3; wire [3:0] qspi_dq = {dq3, dq2, dq1, dq0}; logic [3:0] led, sw = 4'b0000;
  logic jtag_tdo;
  atlas_arty_top dut (.CLK100MHZ(clk100), .ck_rst, .uart_rxd_out, .uart_txd_in, .qspi_cs, .qspi_dq({dq3, dq2, dq1, dq0}), .led, .sw,
                      .jtag_tck(1'b0), .jtag_tms(1'b1), .jtag_tdi(1'b0), .jtag_trst_n(1'b0), .jtag_tdo);
  // QSPI flash: 16 MiB, image at 4 MiB
  logic [3:0] f_dq, f_oe;
  spi_flash_model #(.WORDS(1 << 22)) flash (.clk(dut.clk), .sck(dut.i_startup.USRCCLKO), .cs_n(qspi_cs),
                                            .mosi(qspi_dq[0]), .dq(f_dq), .dq_oe(f_oe));
  pullup(dq0); pullup(dq1); pullup(dq2); pullup(dq3);               // board pull-ups
  assign dq0 = f_oe[0] ? f_dq[0] : 1'bz;
  assign dq1 = f_oe[1] ? f_dq[1] : 1'bz;
  assign dq2 = f_oe[2] ? f_dq[2] : 1'bz;
  assign dq3 = f_oe[3] ? f_dq[3] : 1'bz;
  uart_model #(.BIT(434)) term (.clk(dut.clk), .tx(uart_rxd_out), .rx(uart_txd_in));
  string fl; logic [31:0] img [0:(1 << 18) - 1]; int maxc = 50_000_000; longint cyc = 0;
  initial begin
    for (int i = 0; i < (1 << 22); i++) flash.words[i] = 32'hFFFF_FFFF;
    for (int i = 0; i < (1 << 18); i++) img[i] = 32'hFFFF_FFFF;
    if ($value$plusargs("flash=%s", fl)) $readmemh(fl, img);
    for (int i = 0; i < (1 << 18); i++) flash.words[(32'h40_0000 >> 2) + i] = img[i];
    void'($value$plusargs("max=%d", maxc));
    #200 ck_rst = 1;
  end
  always @(posedge dut.clk) begin
    cyc++;
    if (dut.exit_valid) begin
      repeat (20000) @(posedge dut.clk);                            // let the UART finish
      $display("\n%s (%0d cycles at 50 MHz, LEDs %b)", dut.exit_data[15:0] == 16'h5555 ? "PASS" : "FAIL", cyc, led);
      $finish;
    end
    if (cyc > maxc) begin $display("\nTIMEOUT"); $finish; end
  end
endmodule
