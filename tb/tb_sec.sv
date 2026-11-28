// tb_sec.sv : Volume 11 checks.
//   1. SHA-256 against hashlib digests (tools/sec/sha_vectors.py): 259 messages, 772 blocks
//   2. power-domain controller against the UPF ordering rules, with a power-switch model of random delay
//   3. lock-step: 2,000 single-bit upsets injected into core B's memory at random times
//   4. SECDED (39,32): every single-bit error corrected, every double-bit error detected
`timescale 1ns/1ps
module tb_sec;
  logic clk = 0, rst_n = 0; always #5 clk = ~clk;
  int fails = 0, checks = 0;
  task automatic chk(bit cond, string msg); checks++; if (!cond) begin fails++; if (fails < 10) $display("FAIL %s", msg); end endtask

  // ---------------- SHA-256
  logic s_start, s_init, s_busy, s_done; logic [511:0] s_block; logic [255:0] s_dig;
  sec_sha256 sha (.clk, .rst_n, .start(s_start), .init(s_init), .block(s_block), .busy(s_busy), .done(s_done), .digest(s_dig));
  logic [511:0] blocks [1024]; logic [15:0] meta [512]; logic [255:0] dig [512];

  // ---------------- power controller
  logic p_sleep, p_wake, p_ack, p_iso, p_save, p_rest, p_en, p_drst, p_asleep;
  sec_pmu pmu (.clk, .rst_n, .sleep_req(p_sleep), .wake_req(p_wake), .pwr_ack(p_ack), .iso_en(p_iso), .save(p_save),
               .restore(p_rest), .pwr_en(p_en), .dom_rst_n(p_drst), .asleep(p_asleep));
  logic supply; int sw_delay, sw_cnt;                // the switch chain: supply follows pwr_en after sw_delay clocks
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin supply <= 1'b1; sw_cnt <= 0; end
    else if (p_en != supply) begin if (sw_cnt >= sw_delay) begin supply <= p_en; sw_cnt <= 0; end else sw_cnt <= sw_cnt + 1; end
    else sw_cnt <= 0;
  assign p_ack = supply;
  int pmu_viol = 0, pmu_cycles = 0; bit pmu_on = 0;
  always @(posedge clk) if (pmu_on) begin
    pmu_cycles++;
    if (!supply && !(p_iso && !p_drst)) pmu_viol++;            // a powered-off domain must be clamped and held in reset
    if (p_save && !(supply && p_iso)) pmu_viol++;              // save needs power and isolation
    if (p_rest && !(supply && p_iso && sw_cnt == 0)) pmu_viol++; // restore only once the supply is back
    if (!p_iso && !(supply && p_en && p_drst)) pmu_viol++;     // outputs are released only from a live domain
  end

  // ---------------- lock-step
  logic l_we, f_we; logic [4:0] l_addr, f_addr; logic [7:0] l_data, f_data, l_out; logic l_ov, l_halt, l_alarm;
  sec_lockstep ls (.clk, .rst_n, .ld_we(l_we), .ld_addr(l_addr), .ld_data(l_data), .fi_we(f_we), .fi_addr(f_addr),
                   .fi_data(f_data), .out(l_out), .out_valid(l_ov), .halted(l_halt), .alarm(l_alarm));
  // countdown: loop: LDA n; OUT; SUB one; STA n; JZ end; JMP loop; end: HLT   (n = 12, one = 1)
  logic [7:0] prog [32];
  initial begin
    foreach (prog[i]) prog[i] = 8'h00;
    prog[0] = 8'h14; prog[1] = 8'hC0; prog[2] = 8'h75; prog[3] = 8'h34; prog[4] = 8'hA6; prog[5] = 8'h80; prog[6] = 8'hE0;
    prog[20] = 8'd12; prog[21] = 8'd1;
  end

  // ---------------- SECDED
  logic [31:0] e_din, e_dout; logic [38:0] e_code, e_rcv; logic e_cor, e_unc;
  sec_secded ecc (.din(e_din), .code(e_code), .rcv(e_rcv), .dout(e_dout), .corrected(e_cor), .uncorrectable(e_unc));

  initial begin
    int nmsg, nblk, bi, cyc, cyc_total, det, masked, lat_sum, t0, inj_t, n1, n2;
    int unsigned seed;
    logic [7:0] orig;
    s_start = 0; s_init = 0; p_sleep = 0; p_wake = 0; sw_delay = 3; l_we = 0; f_we = 0; l_addr = 0; l_data = 0;
    f_addr = 0; f_data = 0; s_block = '0;
    $readmemh("build/sec_vec/blocks.hex", blocks); $readmemh("build/sec_vec/meta.hex", meta); $readmemh("build/sec_vec/digest.hex", dig);
    repeat (3) @(negedge clk); rst_n = 1;

    // 1. SHA-256
    nmsg = 259; bi = 0; cyc_total = 0; nblk = 0;
    for (int m = 0; m < nmsg; m++) begin
      for (int b = 0; b < int'(meta[m]); b++) begin
        @(negedge clk); s_block = blocks[bi]; s_init = (b == 0); s_start = 1; bi++; nblk++;
        @(negedge clk); s_start = 0; s_init = 0; cyc = 1;
        while (!s_done) begin @(negedge clk); cyc++; end
        cyc_total += cyc;
      end
      chk(s_dig == dig[m], $sformatf("sha msg %0d", m));
    end
    $display("SHA blocks %0d cycles/block %0d", nblk, cyc_total / nblk);

    // 2. power controller: 200 sleep/wake rounds with switch delays 0..15
    pmu_on = 1; seed = 7;
    for (int r = 0; r < 200; r++) begin
      sw_delay = $urandom(seed + r) % 16;
      @(negedge clk); p_sleep = 1; @(negedge clk); p_sleep = 0;
      while (!p_asleep) @(negedge clk);
      repeat ($urandom % 8) @(negedge clk);
      p_wake = 1; @(negedge clk); p_wake = 0;
      while (!(p_iso == 0 && p_drst)) @(negedge clk);
    end
    pmu_on = 0;
    chk(pmu_viol == 0, $sformatf("pmu violations %0d", pmu_viol));
    $display("PMU rounds 200 cycles %0d violations %0d", pmu_cycles, pmu_viol);

    // 3. lock-step fault campaign
    det = 0; masked = 0; lat_sum = 0;
    for (int r = 0; r < 2000; r++) begin
      rst_n = 0; @(negedge clk);
      for (int a = 0; a < 32; a++) begin l_we = 1; l_addr = 5'(a); l_data = prog[a]; @(negedge clk); end
      l_we = 0; rst_n = 1; t0 = 0;
      inj_t = 1 + $urandom % 160;
      while (!l_halt && t0 < 400) begin
        if (t0 == inj_t) begin
          f_addr = 5'($urandom % 32);
          orig = ls.core_b.mem[f_addr];
          f_data = orig ^ (8'h1 << ($urandom % 8)); f_we = 1;
        end
        @(negedge clk); f_we = 0; t0++;
        if (l_alarm && inj_t >= 0) begin det++; lat_sum += t0 - inj_t; inj_t = -1000; end
      end
      repeat (4) @(negedge clk);                                 // let core B finish or diverge after A halts
      if (l_alarm && inj_t != -1000) begin det++; lat_sum += t0 - inj_t; end
      else if (!l_alarm) masked++;
    end
    $display("LOCKSTEP injected 2000 detected %0d masked %0d latency %0d", det, masked, lat_sum / (det > 0 ? det : 1));
    chk(det + masked == 2000, "lockstep accounting");

    // 4. SECDED
    n1 = 0; n2 = 0;
    for (int w = 0; w < 200; w++) begin
      e_din = (w < 2) ? (w == 0 ? 32'h0 : 32'hFFFF_FFFF) : $urandom;
      #1;
      e_rcv = e_code; #1; chk(e_dout == e_din && !e_cor && !e_unc, "clean");
      for (int i = 0; i < 39; i++) begin
        e_rcv = e_code ^ (39'h1 << i); #1; n1++;
        chk(e_dout == e_din && e_cor && !e_unc, $sformatf("single %0d", i));
        for (int k = i + 1; k < 39; k++) begin
          e_rcv = e_code ^ (39'h1 << i) ^ (39'h1 << k); #1; n2++;
          chk(e_unc, $sformatf("double %0d %0d", i, k));
        end
      end
    end
    $display("SECDED words 200 single %0d double %0d", n1, n2);

    if (fails == 0) $display("SEC PASS: %0d checks, 0 failures", checks);
    else $display("SEC FAIL: %0d of %0d checks failed", fails, checks);
    $finish;
  end
endmodule
