// tb_tt.v : Tiny Tapeout testbench for tt_um_silicon_atlas8. Plain Verilog, runs on the RTL or on the
// SKY130 gate-level netlist (tools/pd/asic.py). Loads two programs through the pins and checks every OUT.
`timescale 1ns/1ps
module tb_tt;
  reg clk = 0, rst_n = 0, ena = 1; reg [7:0] ui_in = 0, uio_in = 0;
  wire [7:0] uo_out, uio_out, uio_oe;
`ifdef SCAN
  reg scan_en = 0, scan_in = 0; wire scan_out;
  tt_um_silicon_atlas8 dut (.ui_in(ui_in), .uo_out(uo_out), .uio_in(uio_in), .uio_out(uio_out), .uio_oe(uio_oe),
                            .ena(ena), .clk(clk), .rst_n(rst_n), .scan_en(scan_en), .scan_in(scan_in), .scan_out(scan_out));
`else
  tt_um_silicon_atlas8 dut (.ui_in(ui_in), .uo_out(uo_out), .uio_in(uio_in), .uio_out(uio_out), .uio_oe(uio_oe),
                            .ena(ena), .clk(clk), .rst_n(rst_n));
`endif
  always #20 clk = ~clk;                              // 25 MHz
  reg [7:0] prog [0:31]; reg [7:0] exp_out [0:15]; integer nexp, got, fails, checks, i, t;
  task run; begin
    rst_n = 0; @(negedge clk); @(negedge clk);
    for (i = 0; i < 32; i = i + 1) begin ui_in = prog[i]; uio_in = 8'h20 | i; @(negedge clk); end
    uio_in = 0; rst_n = 1; got = 0; t = 0;
    while (!uio_out[7] && t < 2000) begin
      @(posedge clk); #1;
      if (uio_out[6]) begin
        checks = checks + 1;
        if (got >= nexp || uo_out !== exp_out[got]) begin fails = fails + 1; $display("FAIL out %0d = %0d", got, uo_out); end
        got = got + 1;
      end
      t = t + 1;
    end
    checks = checks + 1; if (got != nexp || !uio_out[7]) begin fails = fails + 1; $display("FAIL count %0d halted %b", got, uio_out[7]); end
  end endtask
`ifdef SCAN
  // scan test: shift a pattern through the whole chain and see it come out NFF clocks later
  reg [255:0] pat; integer nff;
  task scantest; begin
    nff = `NFF; pat = {8{32'hC0DE_5A3C}};
    rst_n = 1; scan_en = 1;
    for (i = 0; i < nff; i = i + 1) begin scan_in = pat[i % 256]; @(negedge clk); end
    for (i = 0; i < nff; i = i + 1) begin
      checks = checks + 1; if (scan_out !== pat[i % 256]) fails = fails + 1;
      scan_in = 0; @(negedge clk);
    end
    scan_en = 0;
  end endtask
`endif
  initial begin
    fails = 0; checks = 0;
    for (i = 0; i < 32; i = i + 1) prog[i] = 0;
    // countdown: LDA n; OUT; SUB one; STA n; JZ end; JMP 0; HLT
    prog[0] = 8'h14; prog[1] = 8'hC0; prog[2] = 8'h75; prog[3] = 8'h34; prog[4] = 8'hA6; prog[5] = 8'h80; prog[6] = 8'hE0;
    prog[20] = 12; prog[21] = 1;
    nexp = 12; for (i = 0; i < 12; i = i + 1) exp_out[i] = 12 - i;
    run;
    // Fibonacci: OUT b; t = a + b; a = b; b = t; count down 12
    for (i = 0; i < 32; i = i + 1) prog[i] = 0;
    prog[0] = 8'h1F; prog[1] = 8'hC0; prog[2] = 8'h5E; prog[3] = 8'h3D; prog[4] = 8'h1F; prog[5] = 8'h3E; prog[6] = 8'h1D;
    prog[7] = 8'h3F; prog[8] = 8'h1C; prog[9] = 8'h7B; prog[10] = 8'h3C; prog[11] = 8'hAD; prog[12] = 8'h80; prog[13] = 8'hE0;
    prog[27] = 1; prog[28] = 12; prog[30] = 0; prog[31] = 1;
    nexp = 12; exp_out[0] = 1; exp_out[1] = 1; exp_out[2] = 2; exp_out[3] = 3; exp_out[4] = 5; exp_out[5] = 8;
    exp_out[6] = 13; exp_out[7] = 21; exp_out[8] = 34; exp_out[9] = 55; exp_out[10] = 89; exp_out[11] = 144;
    run;
`ifdef SCAN
    scantest;
`endif
    if (fails == 0) $display("TT PASS: %0d checks", checks); else $display("TT FAIL: %0d of %0d", fails, checks);
    $finish;
  end
endmodule
