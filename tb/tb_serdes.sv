// tb_serdes.sv : 8b/10b encoder and decoder, exhaustive and random; PRBS31 loopback with error injection.
`timescale 1ns/1ps
module tb_serdes;
  logic clk = 0, rst_n = 0; always #5 clk = ~clk;
  logic ev, ek, erd; logic [7:0] ed; logic [9:0] code;
  pcs_enc8b10b enc (.clk, .rst_n, .valid(ev), .k(ek), .d(ed), .code, .rd(erd));
  logic dv; logic [9:0] dcode; logic [7:0] dd; logic dk, cerr, derr;
  pcs_dec8b10b dec (.clk, .rst_n, .valid(dv), .code(dcode), .d(dd), .k(dk), .code_err(cerr), .disp_err(derr));
  logic pen, ptx, prx; logic [31:0] perr;
  pcs_prbs prbs (.clk, .rst_n, .en(pen), .tx(ptx), .rx(prx), .errors(perr));
  int fails = 0, checks = 0;
  task automatic chk(bit cond, string msg); checks++; if (!cond) begin fails++; if (fails < 10) $display("FAIL %s", msg); end endtask
  // the twelve valid K codes
  int kl [12] = '{8'h1C, 8'h3C, 8'h5C, 8'h7C, 8'h9C, 8'hBC, 8'hDC, 8'hFC, 8'hF7, 8'hFB, 8'hFD, 8'hFE};
  task automatic send(bit k, logic [7:0] d, output logic [9:0] c);
    @(negedge clk); ev = 1; ek = k; ed = d; dv = 0; @(negedge clk); ev = 0; c = code;
  endtask
  initial begin
    logic [9:0] c; int run, last, sum, maxrun, minsum, maxsum, ndet, ninj; bit rdstart;
    ev = 0; dv = 0; pen = 0; prx = 0;
    repeat (3) @(posedge clk); rst_n = 1;
    // published vectors (RD- start after reset)
    send(0, 8'h00, c); chk(c == 10'b1001110100, "D0.0 RD-");          // -> RD- (balanced)
    send(0, 8'hB5, c); chk(c == 10'b1010101010, "D21.5");
    send(1, 8'hBC, c); chk(c == 10'b0011111010, "K28.5 RD-");          // -> RD+
    send(1, 8'hBC, c); chk(c == 10'b1100000101, "K28.5 RD+");
    send(0, 8'h4A, c); chk(c == 10'b0101010101 || c == 10'b0101010101, "D10.2");
    // exhaustive: every data byte and K code, from both disparities; decode must return it with no error
    for (int start = 0; start < 2; start++)
      for (int i = 0; i < 256 + 12; i++) begin
        bit kk; logic [7:0] x; logic rd0;
        kk = i >= 256; x = kk ? 8'(kl[i - 256]) : 8'(i);
        // force the encoder's running disparity to 'start' by sending K28.5 until it matches
        while (int'(erd) != start) send(1, 8'hBC, c);
        rd0 = erd;
        send(kk, x, c);
        chk($countones(c) == 5 || $countones(c) == (rd0 ? 4 : 6), $sformatf("disparity of %s%0h from RD%s", kk ? "K" : "D", x, rd0 ? "+" : "-"));
        @(negedge clk); dv = 1; dcode = c; force dec.rd = rd0; @(negedge clk); dv = 0; release dec.rd;
        chk(dd == x && dk == kk && !cerr && !derr, $sformatf("roundtrip %s%0h RD%0d", kk ? "K" : "D", x, rd0));
      end
    // random stream: run length <= 5, running digital sum bounded, comma only inside K28.1/.5/.7
    run = 0; last = -1; sum = 0; maxrun = 0; minsum = 0; maxsum = 0;
    for (int n = 0; n < 50000; n++) begin
      bit kk; logic [7:0] x;
      kk = ($urandom % 20) == 0; x = kk ? 8'(kl[$urandom % 12]) : 8'($urandom);
      send(kk, x, c);
      for (int b = 9; b >= 0; b--) begin
        if (int'(c[b]) == last) run++; else run = 1;
        last = c[b]; if (run > maxrun) maxrun = run;
        sum += c[b] ? 1 : -1; if (sum < minsum) minsum = sum; if (sum > maxsum) maxsum = sum;
      end
    end
    chk(maxrun <= 5, $sformatf("max run %0d", maxrun)); chk(maxsum - minsum <= 6, $sformatf("digital sum span %0d", maxsum - minsum));
    // error detection: single-bit errors in random codes
    ndet = 0; ninj = 0;
    for (int n = 0; n < 5000; n++) begin
      logic rd0; logic [9:0] bad;
      rd0 = erd; send(0, 8'($urandom), c);
      bad = c ^ (10'd1 << ($urandom % 10)); ninj++;
      @(negedge clk); dv = 1; dcode = bad; force dec.rd = rd0; @(negedge clk); dv = 0; release dec.rd;
      if (cerr || derr) ndet++;
    end
    // PRBS31 loopback: 100,000 bits, 17 injected errors; each error is seen 3 times (it enters the checker's
    // predictor at two taps), so the checker counts 51
    pen = 1;
    for (int n = 0; n < 100000; n++) begin @(negedge clk); prx = ptx ^ (n % 5000 == 2500 && n < 85000); end
    @(negedge clk); pen = 0;
    chk(perr == 51, $sformatf("PRBS31 errors counted %0d, expected 51", perr));
    $display("SERDES %s: %0d checks, %0d failures; max run %0d, digital sum span %0d; single-bit errors detected %0d of %0d (%0d%%); PRBS31 errors %0d",
             fails == 0 ? "PASS" : "FAIL", checks, fails, maxrun, maxsum - minsum, ndet, ninj, ndet * 100 / ninj, perr);
    $finish;
  end
endmodule
