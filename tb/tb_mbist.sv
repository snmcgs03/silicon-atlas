// tb_mbist.sv : fault-injection campaign for the BIST controller. For each fault class, 200 random faults
// (random cells; coupling faults between two different words, aggressor below and above the victim) are
// injected one at a time and both algorithms run from an all-zero memory. A fault-free memory must pass, and the functional port must
// work when BIST is off.
`timescale 1ns/1ps
module tb_mbist;
  localparam int AW = 6, DW = 8;
  logic clk = 0, rst_n = 0; always #5 clk = ~clk;
  logic f_me = 0, f_we = 0; logic [AW-1:0] f_addr = 0; logic [DW-1:0] f_wdata = 0, f_rdata;
  logic bist_en = 0, start = 0, alg = 0, done, fail; logic [AW-1:0] fail_addr; logic [15:0] fcnt;
  logic m_me, m_we; logic [AW-1:0] m_addr; logic [DW-1:0] m_wdata, m_rdata;
  logic [2:0] ft = 0; logic [AW-1:0] fa = 0, fa2 = 0; logic [2:0] fb = 0, fb2 = 0;
  mb_wrap #(.AW(AW), .DW(DW)) wrap (.clk, .rst_n, .f_me, .f_we, .f_addr, .f_wdata, .f_rdata, .bist_en, .bist_start(start), .bist_alg(alg),
    .bist_done(done), .bist_fail(fail), .bist_fail_addr(fail_addr), .bist_fail_count(fcnt), .m_me, .m_we, .m_addr, .m_wdata, .m_rdata);
  mb_sram #(.AW(AW), .DW(DW)) ram (.clk, .me(m_me), .we(m_we), .addr(m_addr), .wdata(m_wdata), .rdata(m_rdata),
    .f_type(ft), .f_addr(fa), .f_addr2(fa2), .f_bit(fb), .f_bit2(fb2));
  int fails = 0, checks = 0;
  task automatic run(input bit a, output bit f, output int cyc);
    bist_en = 1; alg = a; @(negedge clk); start = 1; @(negedge clk); start = 0; cyc = 1;
    while (!done) begin @(negedge clk); cyc++; end
    f = fail; bist_en = 0;
  endtask
  initial begin
    int det [8][2]; int cyc_c, cyc_m, cyc_x; bit f; string nm [8] = '{"none", "SA0", "SA1", "TF up", "TF down", "AF", "CFin", "CFid"};
    foreach (det[i, j]) det[i][j] = 0;
    repeat (3) @(negedge clk); rst_n = 1;
    // functional port with BIST off
    for (int i = 0; i < 64; i++) begin f_me = 1; f_we = 1; f_addr = AW'(i); f_wdata = DW'(i * 7); @(negedge clk); end
    for (int i = 0; i < 64; i++) begin f_we = 0; f_addr = AW'(i); @(negedge clk); checks++; if (f_rdata != DW'(i * 7)) fails++; end
    f_me = 0;
    // fault-free memory passes both algorithms
    ft = 0; run(0, f, cyc_c); checks++; if (f) fails++; run(1, f, cyc_m); checks++; if (f) fails++;
    for (int t = 1; t < 8; t++)
      for (int n = 0; n < 200; n++) begin
        ft = 3'(t); fa = AW'($urandom); fb = 3'($urandom); fb2 = 3'($urandom);
        do fa2 = AW'($urandom); while (fa2 == fa);
        for (int a = 0; a < 2; a++) begin
          foreach (ram.mem[i]) ram.mem[i] = '0;            // all-zero start: the hardest case for transition faults
          run(a[0], f, cyc_x); if (f) det[t][a]++;
        end
      end
    ft = 0;
    $display("MBIST cycles: March C- %0d, MATS+ %0d for %0d words", cyc_c, cyc_m, 1 << AW);
    for (int t = 1; t < 8; t++) $display("MBIST %-8s March C- %3d / 200   MATS+ %3d / 200", nm[t], det[t][0], det[t][1]);
    for (int t = 1; t < 8; t++) begin checks++; if (det[t][0] != 200) fails++; end   // March C- catches all of these
    if (fails == 0) $display("MBIST PASS: %0d checks, 0 failures", checks); else $display("MBIST FAIL: %0d of %0d", fails, checks);
    $finish;
  end
endmodule
