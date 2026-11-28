// tb_v0.sv : self-checking tests for every Volume 0 RTL block.
// Each block is compared with a reference model written in plain SystemVerilog (the "golden model").
// One summary line per block; tests/run_vol0.sh turns them into build/vol0_tests.txt.
`timescale 1ns/1ps
module tb_v0;
  int npass = 0, nfail = 0;
  task automatic report(string name, int errs, longint checks, string what);
    if (errs == 0) begin npass++; $display("PASS %-14s %0d checks  (%s)", name, checks, what); end
    else begin nfail++; $display("FAIL %-14s %0d of %0d checks wrong  (%s)", name, errs, checks, what); end
  endtask

  // ---------------------------------------------------------------- adders: 8-bit exhaustive, 32-bit random
  logic [7:0] a8, b8, s_r8, s_c8, s_k8; logic ci8, co_r8, co_c8, co_k8;
  v0_rca #(8) r8 (.a(a8), .b(b8), .cin(ci8), .s(s_r8), .cout(co_r8));
  v0_cla #(8) c8 (.a(a8), .b(b8), .cin(ci8), .s(s_c8), .cout(co_c8));
  v0_ks  #(8) k8 (.a(a8), .b(b8), .cin(ci8), .s(s_k8), .cout(co_k8));
  logic [31:0] a32, b32, s_r32, s_c32, s_k32; logic ci32, co_r32, co_c32, co_k32;
  v0_rca #(32) r32 (.a(a32), .b(b32), .cin(ci32), .s(s_r32), .cout(co_r32));
  v0_cla #(32) c32 (.a(a32), .b(b32), .cin(ci32), .s(s_c32), .cout(co_c32));
  v0_ks  #(32) k32 (.a(a32), .b(b32), .cin(ci32), .s(s_k32), .cout(co_k32));
  task automatic t_adders();
    int e = 0; longint n = 0;
    for (int x = 0; x < 256; x++) for (int y = 0; y < 256; y++) for (int ci = 0; ci < 2; ci++) begin
      logic [8:0] ref9;
      a8 = 8'(x); b8 = 8'(y); ci8 = 1'(ci); #1;
      ref9 = 9'(x) + 9'(y) + 9'(ci);
      if ({co_r8, s_r8} != ref9 || {co_c8, s_c8} != ref9 || {co_k8, s_k8} != ref9) e++;
      n += 3;
    end
    for (int k = 0; k < 300000; k++) begin
      logic [32:0] ref33;
      a32 = $urandom; b32 = (k % 7 == 0) ? ~a32 : $urandom; ci32 = 1'($urandom); #1;   // ~a: longest carry chain
      ref33 = 33'(a32) + 33'(b32) + 33'(ci32);
      if ({co_r32, s_r32} != ref33 || {co_c32, s_c32} != ref33 || {co_k32, s_k32} != ref33) e++;
      n += 3;
    end
    report("adders", e, n, "ripple, lookahead, Kogge-Stone: 8-bit exhaustive with carry in, 32-bit 300,000 random");
  endtask

  // ---------------------------------------------------------------- Booth multiplier
  logic signed [7:0] ma8, mb8; logic signed [15:0] my8;
  logic signed [15:0] ma16, mb16; logic signed [31:0] my16;
  v0_booth #(8)  bm8  (.a(ma8),  .b(mb8),  .y(my8));
  v0_booth #(16) bm16 (.a(ma16), .b(mb16), .y(my16));
  task automatic t_booth();
    int e = 0; longint n = 0;
    for (int x = -128; x < 128; x++) for (int y = -128; y < 128; y++) begin
      ma8 = 8'(x); mb8 = 8'(y); #1; if (my8 !== 16'(x * y)) e++; n++;
    end
    for (int k = 0; k < 200000; k++) begin
      ma16 = 16'($urandom); mb16 = (k < 4) ? 16'h8000 : 16'($urandom); #1;
      if (my16 !== 32'(int'(ma16) * int'(mb16))) e++; n++;
    end
    report("booth", e, n, "radix-4 Booth: 8x8 signed exhaustive, 16x16 200,000 random incl. -32768");
  endtask

  // ---------------------------------------------------------------- priority encoder, barrel shifter
  logic [7:0] preq; logic [2:0] pidx; logic pval;
  v0_prio #(8) pe (.req(preq), .idx(pidx), .valid(pval));
  logic [31:0] bx, by; logic [4:0] bsh; logic bright, barith;
  v0_barrel #(32) bs (.x(bx), .sh(bsh), .right(bright), .arith(barith), .y(by));
  task automatic t_comb();
    int e = 0; longint n = 0;
    for (int r = 0; r < 256; r++) begin
      int exp_i; exp_i = -1;
      preq = 8'(r); #1;
      for (int i = 7; i >= 0; i--) if (r[i]) exp_i = i;
      if (pval !== (r != 0) || (r != 0 && pidx !== 3'(exp_i))) e++; n++;
    end
    report("prio", e, n, "8-input priority encoder, exhaustive");
    e = 0; n = 0;
    for (int k = 0; k < 100000; k++) begin
      logic [31:0] ref32;
      bx = $urandom; bsh = 5'($urandom); bright = 1'($urandom); barith = 1'($urandom); #1;
      ref32 = !bright ? bx << bsh : barith ? 32'($signed(bx) >>> bsh) : bx >> bsh;
      if (by !== ref32) e++; n++;
    end
    report("barrel", e, n, "32-bit SLL/SRL/SRA, 100,000 random");
  endtask

  // ---------------------------------------------------------------- clocked blocks share one clock
  logic clk = 0, rst_n = 0;
  always #5 clk = ~clk;
  logic len; logic [15:0] lq;
  v0_lfsr lf (.clk, .rst_n, .en(len), .q(lq));
  logic sx, sy;
  v0_seqdet sd (.clk, .rst_n, .x(sx), .y(sy));
  logic [3:0] areq, agnt;
  v0_rr_arb #(4) ar (.clk, .rst_n, .req(areq), .gnt(agnt));
  logic fwr, frd, ffull, fempty; logic [7:0] fwd, frdat;
  v0_sync_fifo #(8, 8) sf (.clk, .rst_n, .wr(fwr), .wdata(fwd), .full(ffull), .rd(frd), .rdata(frdat), .empty(fempty));

  task automatic t_lfsr();
    int e = 0; int period = 0; logic [15:0] first;
    len = 1; @(negedge clk); first = lq;
    do begin @(negedge clk); period++; if (lq == 0) e++; end while (lq != first && period < 70000);
    if (period != 65535) e++;
    len = 0;
    report("lfsr", e, period, $sformatf("16-bit LFSR period %0d = 2^16 - 1, never zero", period));
  endtask

  task automatic t_seqdet();
    int e = 0; logic [3:0] hist = 0; int seen = 0;
    for (int k = 0; k < 20000; k++) begin
      sx = 1'($urandom); @(posedge clk); #1;
      hist = {hist[2:0], sx};
      if (sy !== (hist == 4'b1011)) e++;
      if (sy) seen++;
    end
    report("seqdet", e, 20000, $sformatf("Moore 1011 detector vs a 4-bit history, %0d detections incl. overlaps", seen));
  endtask

  task automatic t_arb();
    int e = 0; int since [4]; longint n = 0;
    for (int i = 0; i < 4; i++) since[i] = 0;
    for (int k = 0; k < 20000; k++) begin
      areq = (k < 1000) ? 4'hF : 4'($urandom);
      #1;
      if ((agnt & ~areq) != 0 || $countones(agnt) > 1 || (areq != 0 && agnt == 0)) e++;
      for (int i = 0; i < 4; i++) begin
        if (areq[i] && !agnt[i]) since[i]++; else since[i] = 0;
        if (since[i] > 3) e++;                    // fairness: wait at most N-1 grants
      end
      @(posedge clk); #1; n++;
    end
    areq = 0;
    report("rr_arb", e, n, "4-way round-robin: one-hot, only to requesters, no requester waits more than 3 grants");
  endtask

  task automatic t_sfifo();
    int e = 0; longint n = 0;
    for (int k = 0; k < 50000; k++) begin
      @(negedge clk);
      fwr = 1'($urandom); frd = 1'($urandom); fwd = 8'($urandom);
      #1;
      if (fempty !== (sfq.size() == 0) || ffull !== (sfq.size() == 8)) e++;
      if (!fempty && frdat !== sfq[0]) e++;
      n++;
    end
    @(negedge clk); fwr = 0; frd = 0;
    report("sync_fifo", e, n, "8-deep FIFO vs a queue model, 50,000 random clocks");
  endtask

  // the queue update must use the flags seen before the edge; done in a separate always for clarity
  byte sfq[$];
  always @(posedge clk) if (rst_n) begin
    automatic bit do_rd = frd && !fempty, do_wr = fwr && !ffull;
    if (do_rd) void'(sfq.pop_front());
    if (do_wr) sfq.push_back(fwd);
  end

  // ---------------------------------------------------------------- SECDED
  logic [7:0] sd_d, sd_q; logic [12:0] sd_c, sd_cx; logic sd_cor, sd_dbl;
  v0_secded_enc se (.d(sd_d), .c(sd_c));
  v0_secded_dec sdd (.c(sd_cx), .d(sd_q), .corrected(sd_cor), .double_err(sd_dbl));
  task automatic t_secded();
    int e = 0; longint n = 0;
    for (int d = 0; d < 256; d++) begin
      sd_d = 8'(d); #1;
      sd_cx = sd_c; #1; if (sd_q !== sd_d || sd_cor || sd_dbl) e++; n++;
      for (int i = 0; i < 13; i++) begin
        sd_cx = sd_c ^ (13'd1 << i); #1; if (sd_q !== sd_d || !sd_cor || sd_dbl) e++; n++;
        for (int j = i + 1; j < 13; j++) begin
          sd_cx = sd_c ^ (13'd1 << i) ^ (13'd1 << j); #1; if (!sd_dbl || sd_cor) e++; n++;
        end
      end
    end
    report("secded", e, n, "Hamming (13,8): every byte with 0, every 1-bit and every 2-bit error");
  endtask

  // ---------------------------------------------------------------- async FIFO: two unrelated clocks
  logic wclk = 0, rclk = 0, awr, ard, afull, aempty; logic [7:0] awd, ard_d;
  real wper = 7.0, rper = 11.3;
  always #(wper / 2) wclk = ~wclk;
  always #(rper / 2) rclk = ~rclk;
  v0_async_fifo #(8, 8) af (.wclk, .wrst_n(rst_n), .wr(awr), .wdata(awd), .full(afull),
                            .rclk, .rrst_n(rst_n), .rd(ard), .rdata(ard_d), .empty(aempty));
  byte aq[$]; int a_err = 0, a_n = 0, a_ovf = 0;
  always @(posedge wclk) if (rst_n && awr && !afull) begin aq.push_back(awd); if (aq.size() > 8) a_ovf++; end
  always @(posedge rclk) if (rst_n && ard && !aempty) begin
    if (aq.size() == 0 || ard_d !== aq[0]) a_err++; else void'(aq.pop_front());
    a_n++;
  end
  always @(negedge wclk) begin awr <= 1'($urandom); awd <= 8'($urandom); end
  always @(negedge rclk) ard <= 1'($urandom);
  task automatic t_afifo();
    int target;
    target = a_n + 20000;
    wait (a_n >= target);
    wper = 13.1; rper = 4.7;                        // now the reader is the fast side
    target = a_n + 20000;
    wait (a_n >= target);
    report("async_fifo", a_err + a_ovf, a_n, "8-deep, Gray pointers, write 7.0 ns / read 11.3 ns then 13.1 / 4.7 ns; order and no overflow");
  endtask

  // ---------------------------------------------------------------- Atlas-8 computer
  logic cpu_rst_n = 0, ld_we = 0, ovalid, halted; logic [4:0] ld_addr; logic [7:0] ld_data, oval;
  v0_atlas8 cpu (.clk, .rst_n(cpu_rst_n), .out(oval), .out_valid(ovalid), .halted,
                 .carry(), .ld_we, .ld_addr, .ld_data);
  function automatic logic [7:0] I(int op, int a); return 8'((op << 5) | a); endfunction
  task automatic run8(input logic [7:0] img [32], input int expect_out, inout int e, output int clocks);
    int got = -1;
    cpu_rst_n = 0;
    for (int i = 0; i < 32; i++) begin @(negedge clk); ld_we = 1; ld_addr = 5'(i); ld_data = img[i]; end
    @(negedge clk); ld_we = 0; cpu_rst_n = 1; clocks = 0;
    while (!halted && clocks < 5000) begin @(posedge clk); #1; clocks++; if (ovalid) got = oval; end
    if (!halted || got != expect_out) e++;
  endtask
  task automatic t_atlas8();
    logic [7:0] img [32]; int e = 0, c1, c2;
    // sum = 10 + 9 + ... + 1
    foreach (img[i]) img[i] = 8'h00;
    img[0] = I(0, 30); img[1] = I(2, 28); img[2] = I(1, 30); img[3] = I(0, 28); img[4] = I(3, 29);
    img[5] = I(1, 28); img[6] = I(5, 8);  img[7] = I(4, 0);  img[8] = I(0, 30); img[9] = I(6, 0); img[10] = I(7, 0);
    img[28] = 8'd10; img[29] = 8'd1; img[30] = 8'd0;
    run8(img, 55, e, c1);
    // product = 7 * 6 by repeated addition
    foreach (img[i]) img[i] = 8'h00;
    img[0] = I(0, 30); img[1] = I(2, 28); img[2] = I(1, 30); img[3] = I(0, 29); img[4] = I(3, 27);
    img[5] = I(1, 29); img[6] = I(5, 8);  img[7] = I(4, 0);  img[8] = I(0, 30); img[9] = I(6, 0); img[10] = I(7, 0);
    img[27] = 8'd1; img[28] = 8'd7; img[29] = 8'd6; img[30] = 8'd0;
    run8(img, 42, e, c2);
    report("atlas8", e, 2, $sformatf("sum 1..10 = 55 in %0d clocks; 7 x 6 = 42 in %0d clocks", c1, c2));
  endtask

  initial begin
    len = 0; sx = 0; areq = 0; fwr = 0; frd = 0; fwd = 0;
    t_adders(); t_booth(); t_comb(); t_secded();
    repeat (3) @(posedge clk); rst_n = 1;
    t_lfsr(); t_seqdet(); t_arb(); t_sfifo(); t_atlas8(); t_afifo();
    $display("VOL0 %0d passed %0d failed", npass, nfail);
    $finish;
  end
endmodule
