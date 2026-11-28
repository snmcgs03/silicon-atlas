// tb_clkrst.sv : tests of rtl/soc/soc_clkrst.sv with real time (Verilator --timing).
//   1 reset synchroniser: assertion immediate, release only on a clock edge
//   2 clock gate: enable toggled at random times; every gated pulse is a full clock-high pulse
//   3 divider: periods for every ratio, ratio changes without short pulses
//   4 glitch-free mux: unrelated clocks (10 ns, 7.3 ns), select toggled at random times; no pulse shorter
//     than the shorter half-period of the two clocks
//   5 reset sequencer: release order and gaps; watchdog and software warm resets; cause register
//   6 APB clock-domain crossing: 3 clock ratios x 1,500 random transfers against a model, wait states, errors
`timescale 1ns/1ps
module tb_clkrst;
  int fails = 0, checks = 0;
  task automatic chk(bit c, string m); checks++; if (!c) begin fails++; if (fails < 12) $display("FAIL %s @%0t", m, $time); end endtask

  // ---------------------------------------------------------------- clocks
  logic clk = 0, clk1 = 0; real p1 = 7.3;
  always #5 clk = ~clk;
  initial begin #0.5; forever #(p1 / 2) clk1 = ~clk1; end

  // ---------------------------------------------------------------- 1 reset synchroniser
  logic arst_n = 0, rs_n;
  cr_rst_sync rs (.clk, .arst_n, .rst_n(rs_n));
  realtime t_rel;
  always @(posedge rs_n) begin t_rel = $realtime; chk((int'(t_rel * 1000) % 10000) == 5000, "rst_sync release not on a clock edge"); end

  // ---------------------------------------------------------------- 2 clock gate
  logic g_en = 0, gclk;
  cr_clk_gate cg (.clk, .en(g_en), .test_en(1'b0), .gclk);
  realtime g_rise; int g_pulses = 0, g_bad = 0;
  always @(posedge gclk) g_rise = $realtime;
  always @(negedge gclk) begin g_pulses++; if ($realtime - g_rise < 4.999) g_bad++; end

  // ---------------------------------------------------------------- 3 divider
  logic d_rst_n = 0; logic [3:0] d_half = 1; logic dclk;
  cr_clk_div #(.W(4)) dv (.clk, .rst_n(d_rst_n), .half(d_half), .clk_out(dclk));
  realtime d_last_r = 0, d_last_f = 0, d_min_hi = 1e9, d_min_lo = 1e9; realtime d_per [$];
  always @(posedge dclk) begin if (d_last_f > 0 && $realtime - d_last_f < d_min_lo) d_min_lo = $realtime - d_last_f;
                               if (d_last_r > 0) d_per.push_back($realtime - d_last_r); d_last_r = $realtime; end
  always @(negedge dclk) begin if ($realtime - d_last_r < d_min_hi) d_min_hi = $realtime - d_last_r; d_last_f = $realtime; end

  // ---------------------------------------------------------------- 4 glitch-free mux
  logic m_rst_n = 0, m_sel = 0, mclk;
  cr_clk_mux mx (.clk0(clk), .clk1(clk1), .rst_n(m_rst_n), .sel(m_sel), .clk_out(mclk));
  realtime m_r = 0, m_f = 0, m_min = 1e9, m_ok, m_stress; int m_edges = 0;
  always @(posedge mclk) begin if (m_f > 0 && $realtime - m_f < m_min) m_min = $realtime - m_f; m_r = $realtime; m_edges++; end
  always @(negedge mclk) begin if (m_r > 0 && $realtime - m_r < m_min) m_min = $realtime - m_r; m_f = $realtime; end

  // ---------------------------------------------------------------- 5 reset sequencer
  logic por_n = 0, wdt = 0, swr = 0, aon_n, fab_n, core_n; logic [1:0] cause;
  cr_rst_seq #(.GAP(16)) seq (.clk, .por_n, .wdt_rst(wdt), .sw_rst(swr), .aon_rst_n(aon_n), .fabric_rst_n(fab_n), .core_rst_n(core_n), .cause);
  realtime t_aon, t_fab, t_core; int aon_drops = 0;
  always @(posedge aon_n) t_aon = $realtime;
  always @(posedge fab_n) t_fab = $realtime;
  always @(posedge core_n) t_core = $realtime;
  always @(negedge aon_n) if (por_n) aon_drops++;

  // ---------------------------------------------------------------- 6 APB CDC
  logic ca = 0, cb = 0; real pa = 10, pb = 23;
  initial begin #0.5; forever #(pa / 2) ca = ~ca; end
  initial begin #0.5; forever #(pb / 2) cb = ~cb; end
  logic a_rst_n = 0, b_rst_n = 0;
  logic a_psel = 0, a_pen = 0, a_pw = 0; logic [31:0] a_pa = 0, a_pwd = 0, a_prd; logic [3:0] a_ps = 4'hF; logic a_rdy, a_err;
  logic b_psel, b_pen, b_pw; logic [31:0] b_pa, b_pwd, b_prd; logic [3:0] b_ps; logic b_rdy, b_err;
  cr_apb_cdc br (.a_clk(ca), .a_rst_n, .a_psel, .a_penable(a_pen), .a_pwrite(a_pw), .a_paddr(a_pa), .a_pwdata(a_pwd), .a_pstrb(a_ps),
                 .a_prdata(a_prd), .a_pready(a_rdy), .a_pslverr(a_err),
                 .b_clk(cb), .b_rst_n, .b_psel, .b_penable(b_pen), .b_pwrite(b_pw), .b_paddr(b_pa), .b_pwdata(b_pwd), .b_pstrb(b_ps),
                 .b_prdata(b_prd), .b_pready(b_rdy), .b_pslverr(b_err));
  // completer in domain B: 64-word memory, random wait states, error above word 48
  logic [31:0] mem [64]; int wait_n = 0; int b_unstable = 0; logic [68:0] b_snap;
  always @(posedge cb) begin
    if (b_psel && !b_pen) begin wait_n = $urandom % 4; b_snap = {b_pw, b_ps, b_pa, b_pwd}; end
    if (b_psel && b_pen && b_snap != {b_pw, b_ps, b_pa, b_pwd}) b_unstable++;   // APB: stable through the transfer
    if (b_psel && b_pen && b_rdy && b_pw && b_pa[7:2] < 48)
      for (int k = 0; k < 4; k++) if (b_ps[k]) mem[b_pa[7:2]][8*k +: 8] <= b_pwd[8*k +: 8];
    if (b_psel && b_pen && !b_rdy && wait_n > 0) wait_n--;
  end
  assign b_rdy = b_psel && b_pen && wait_n == 0;
  assign b_err = b_pa[7:2] >= 48;
  assign b_prd = b_err ? 32'hDEAD_BEEF : mem[b_pa[7:2]];
  task automatic apb(input bit wr, input logic [31:0] addr, input logic [31:0] data, input logic [3:0] strb, output logic [31:0] rd, output bit err);
    @(posedge ca); #0.1; a_psel = 1; a_pen = 0; a_pw = wr; a_pa = addr; a_pwd = data; a_ps = strb;
    @(posedge ca); #0.1; a_pen = 1;
    do @(posedge ca); while (!a_rdy);
    rd = a_prd; err = a_err; #0.1; a_psel = 0; a_pen = 0;
  endtask

  initial begin
    realtime t; logic [31:0] model [64]; logic [31:0] rd; bit err; int nerr, nwr, nrd;
    // 1
    #23; arst_n = 1; #100; arst_n = 0; #0.01; chk(rs_n == 0, "rst_sync assert not immediate"); #37.7; arst_n = 1; #100;
    // 2
    repeat (400) begin #($urandom % 17 + 0.37); g_en = $urandom % 2; end
    g_en = 0; #20;
    chk(g_bad == 0, $sformatf("clock gate: %0d short pulses", g_bad));
    // 3
    d_rst_n = 1;
    for (int h = 1; h <= 5; h++) begin
      d_half = 4'(h); #400; d_per.delete(); #(40 * h * 10);
      foreach (d_per[i]) chk(d_per[i] > 20.0 * h - 0.01 && d_per[i] < 20.0 * h + 0.01, $sformatf("div half %0d period %f", h, d_per[i]));
    end
    chk(d_min_hi > 9.99 && d_min_lo > 9.99, "divider short pulse");
    // 4
    m_rst_n = 1; #50;
    repeat (300) begin #($urandom % 97 + 45.71); m_sel = ~m_sel; end      // sel held >= 45 ns (rule)
    #100;
    chk(m_min > 3.649, $sformatf("clock mux: shortest pulse %f ns", m_min));
    m_ok = m_min; m_min = 1e9;
    repeat (300) begin #($urandom % 13 + 0.71); m_sel = ~m_sel; end      // rule broken on purpose
    m_stress = m_min; #200;
    // 5
    #13.3; por_n = 1; #2000;
    chk(t_aon < t_fab && t_fab < t_core, "reset order");
    chk(t_fab - t_aon > 159 && t_core - t_fab > 159, "reset gaps");
    chk(cause == 0, "cause power-on");
    @(posedge clk); #1; wdt = 1; @(posedge clk); #1; wdt = 0; #10;
    chk(!core_n && !fab_n, "warm reset holds fabric and cores"); #1000;
    chk(cause == 1 && core_n && fab_n, "cause watchdog and release"); chk(aon_drops == 0, "always-on domain kept on warm reset");
    @(posedge clk); #1; swr = 1; @(posedge clk); #1; swr = 0; #1000; chk(cause == 2, "cause software");
    // 6
    nerr = 0; nwr = 0; nrd = 0;
    for (int r = 0; r < 3; r++) begin
      pa = r == 0 ? 10 : r == 1 ? 31 : 7; pb = r == 0 ? 23 : r == 1 ? 9.1 : 7.7;
      a_rst_n = 0; b_rst_n = 0; #100; a_rst_n = 1; b_rst_n = 1; #100;
      for (int i = 0; i < 64; i++) begin apb(1, 32'(i * 4), 32'(i * 32'h0101_0101), 4'hF, rd, err); model[i] = i * 32'h0101_0101; end
      for (int n = 0; n < 1500; n++) begin
        int w = $urandom % 56; bit wr = $urandom % 2; logic [31:0] d = $urandom; logic [3:0] s = 4'($urandom % 16);
        apb(wr, 32'(w * 4), d, s, rd, err);
        chk(err == (w >= 48), "pslverr");
        if (wr) begin nwr++; if (w < 48) for (int k = 0; k < 4; k++) if (s[k]) model[w][8*k +: 8] = d[8*k +: 8]; end
        else begin nrd++; if (w < 48) chk(rd == model[w], $sformatf("read w%0d %h != %h", w, rd, model[w])); end
        if (err) nerr++;
      end
    end
    chk(b_unstable == 0, "APB signals changed during a transfer in domain B");
    $display("CLKRST gate pulses %0d; mux edges %0d shortest pulse %.2f ns (sel toggled too fast: %.2f ns); CDC %0d writes %0d reads %0d errors over 3 clock ratios",
             g_pulses, m_edges, m_ok, m_stress, nwr, nrd, nerr);
    if (fails == 0) $display("CLKRST PASS: %0d checks, 0 failures", checks); else $display("CLKRST FAIL: %0d of %0d", fails, checks);
    $finish;
  end
endmodule
