// tb_power.v : activity for the power estimate of ps_timer (tools/power/power.py), gate level or RTL.
// Phase ACTIVE: timer counting with reload, 4 PWM channels running. Phase IDLE: everything disabled.
`timescale 1ns/1ps
module tb_power;
  reg clk = 0, rst_n = 0, psel = 0, penable = 0, pwrite = 0; reg [7:0] paddr = 0; reg [31:0] pwdata = 0; reg [3:0] pstrb = 4'hF;
  wire [31:0] prdata; wire pready, pslverr, irq; wire [3:0] pwm;
  always #5 clk = ~clk;                                       // 100 MHz
  DUT dut (.clk(clk), .rst_n(rst_n), .psel(psel), .penable(penable), .pwrite(pwrite), .paddr(paddr), .pwdata(pwdata), .pstrb(pstrb),
           .prdata(prdata), .pready(pready), .pslverr(pslverr), .irq(irq), .pwm(pwm));
  task wr(input [7:0] a, input [31:0] d); begin
    @(negedge clk) psel = 1; penable = 0; pwrite = 1; paddr = a; pwdata = d;
    @(negedge clk) penable = 1; @(negedge clk) psel = 0; penable = 0; end endtask
  integer pw;
  initial begin
    $dumpfile(`VCD); $dumpvars(0, dut);
    #33 rst_n = 1;
    wr(8'h04, 0); wr(8'h08, 999); wr(8'h20, 255);
    wr(8'h24, 64); wr(8'h28, 128); wr(8'h2C, 192); wr(8'h30, 32); wr(8'h34, 32'h0F); wr(8'h00, 32'h1);
    #1000; $display("ACTIVE %0t", $time); #40000; $display("ACTIVE_END %0t", $time);
    wr(8'h00, 0); wr(8'h34, 0);
    #1000; $display("IDLE %0t", $time); #40000; $display("IDLE_END %0t", $time);
    $finish;
  end
endmodule
