// tb_mp.sv : harness for the multi-core cluster (rtl/mp, Volume 5).
//   +hex=<file>      memory image (32-bit words) at 0x8000_0000     +max=<n>  cycle limit
//   +tohost=<hex>    riscv-tests exit address (a write of 1 = pass)  +trace    print retired instructions
//   +stats           print cache and bus statistics at the end
//   +lat=<n>         clocks per bus transaction (memory or cache-to-cache), default 0
// Compile options: -DNHARTS=<n> (default 2), -DL1_SETS=<n> (default 64 sets of 16 bytes = 1 KiB per hart).
//
// Memory map (QEMU 'virt' compatible, so the same programs run on qemu-system-riscv32 -M virt -smp N):
//   0x0200_0000 + 4h   msip of hart h           0x0200_4000 + 8h  mtimecmp of hart h (lo, hi)
//   0x0200_BFF8        mtime (lo, hi)            0x1000_0000       UART THR (write a byte)
//   0x1000_0004        exit (word write, 1 = pass) and 16550 LSR at 0x1000_0005 (reads 0x60)
//   0x0010_0000        QEMU 'virt' test device: 0x5555 = pass, (code << 16) | 0x3333 = fail
//   0x8000_0000        RAM, 1 MiB, cached and coherent
//
// Checkers, every clock (any violation stops the simulation with "CHECK FAILED"):
//   1. golden memory: a scoreboard keeps the value of every RAM byte in the order in which the harts'
//      accesses complete; every value a hart reads must equal it (coherence and sequential consistency);
//   2. no two harts complete accesses to the same line in the same clock if one of them writes;
//   3. single writer, multiple readers: a line valid in two caches is S in both;
//   4. data value: a line in S or E holds the same data as memory;
//   5. atomicity: no other hart writes the line between an LR and its successful SC, or between the read
//      and the write of an AMO.
`timescale 1ns/1ps
module tb_mp;
`ifndef NHARTS
  `define NHARTS 2
`endif
`ifndef L1_SETS
  `define L1_SETS 64
`endif
  localparam int N = `NHARTS, SETS = `L1_SETS;
  localparam logic [31:0] BASE = 32'h8000_0000;
  localparam int AW = 18, WORDS = 1 << AW;           // 1 MiB

  logic clk = 0, rst_n = 0;
  always #5 clk = ~clk;

  // ---------------- the cluster ----------------
  logic [31:0]  mem_raddr, mem_waddr0, mem_waddr1, io_addr, io_wdata, io_rd, io_hart;
  logic [127:0] mem_rdata, mem_wdata0, mem_wdata1;
  logic         mem_rerr, mem_we0, mem_we1, io_req, io_err, ev_busy, ev_c2c;
  logic [3:0]   io_wstrb;
  logic [N-1:0] mtip, msip, meip, seip, retire, cm_valid, cm_write, cm_atomic;
  logic [63:0]  mtime;
  logic [7:0]   lat;
  logic [31:0]  retire_pc [N], retire_insn [N], cm_addr [N], cm_wdata [N], cm_rdata [N];
  logic [3:0]   cm_wstrb [N];
  logic [31:0]  cm_insn [N];
  logic [5:0]   ev [N];
  logic [1:0]   d_st [N][SETS];
  logic [27:0]  d_line [N][SETS];
  logic [127:0] d_data [N][SETS];

  mp_cluster #(.N(N), .SETS(SETS), .RESET_PC(BASE)) dut (.*);

  // ---------------- memory ----------------
  logic [31:0] mem    [0:WORDS-1];
  logic [31:0] shadow [0:WORDS-1];                   // the golden memory of checker 1
  function automatic logic in_ram(logic [31:0] a); return a >= BASE && ((a - BASE) >> 2) < WORDS; endfunction
  function automatic int widx(logic [31:0] a); return int'((a - BASE) >> 2); endfunction
  assign mem_rerr  = !in_ram(mem_raddr);
  assign mem_rdata = mem_rerr ? 128'b0 : {mem[widx(mem_raddr) + 3], mem[widx(mem_raddr) + 2],
                                          mem[widx(mem_raddr) + 1], mem[widx(mem_raddr)]};
  always @(posedge clk) begin
    if (mem_we0) for (int k = 0; k < 4; k++) mem[widx(mem_waddr0) + k] <= mem_wdata0[32*k +: 32];
    if (mem_we1) for (int k = 0; k < 4; k++) mem[widx(mem_waddr1) + k] <= mem_wdata1[32*k +: 32];
  end

  // ---------------- devices ----------------
  wire [31:0] io_w = {io_addr[31:2], 2'b00};          // io_addr is a byte address; registers are words
  logic [63:0] mtimecmp [N];
  logic [N-1:0] msip_r, meip_r, seip_r;
  wire io_wr = io_req && |io_wstrb;
  int  io_h;                                          // hart index addressed by a CLINT register
  always_comb begin
    io_err = 1'b0; io_rd = 32'b0; io_h = 0;
    if (io_w >= 32'h0200_0000 && io_w < 32'h0200_0000 + 4 * N) begin
      io_h = int'((io_w - 32'h0200_0000) >> 2); io_rd = {31'b0, msip_r[io_h]};
    end else if (io_w >= 32'h0200_4000 && io_w < 32'h0200_4000 + 8 * N) begin
      io_h = int'((io_w - 32'h0200_4000) >> 3);
      io_rd = io_w[2] ? mtimecmp[io_h][63:32] : mtimecmp[io_h][31:0];
    end else if (io_w == 32'h0200_BFF8) io_rd = mtime[31:0];
    else if (io_w == 32'h0200_BFFC) io_rd = mtime[63:32];
    else if (io_w == 32'h1000_0004) io_rd = 32'h0000_6000;            // LSR: transmitter empty
    else if (io_w == 32'h1000_0000 || io_w == 32'h0010_0000 || io_w == 32'h0C00_0004) io_rd = 32'b0;
    else io_err = 1'b1;
  end
  assign msip = msip_r; assign meip = meip_r; assign seip = seip_r;
  always_comb for (int h = 0; h < N; h++) mtip[h] = mtime >= mtimecmp[h];

  // ---------------- run control ----------------
  string hexfile;
  int max_cycles, cycles;
  int insns [N];
  bit trace, stats;
  logic [31:0] tohost;
  longint n_ev [N][6];
  longint n_busy, n_c2c;
  initial begin
    if (!$value$plusargs("hex=%s", hexfile)) begin $display("need +hex=<file>"); $finish; end
    if (!$value$plusargs("max=%d", max_cycles)) max_cycles = 20_000_000;
    if (!$value$plusargs("tohost=%h", tohost)) tohost = 32'h1000_0004;
    trace = $test$plusargs("trace"); stats = $test$plusargs("stats");
    if (!$value$plusargs("lat=%d", lat)) lat = 8'd0;
    for (int i = 0; i < WORDS; i++) mem[i] = 32'h0;
    $readmemh(hexfile, mem);
    for (int i = 0; i < WORDS; i++) shadow[i] = mem[i];
    repeat (3) @(posedge clk);
    rst_n = 1;
  end

  task automatic finish_run(input bit pass, input int code);
    if (stats) begin
      $display("STATS harts=%0d l1_sets=%0d lat=%0d cycles=%0d transactions=%0d cache_to_cache=%0d", N, SETS, lat, cycles, n_busy, n_c2c);
      for (int h = 0; h < N; h++)
        $display("STATS hart%0d insns=%0d hits=%0d misses=%0d upgrades=%0d writebacks=%0d invalidated=%0d supplied=%0d",
                 h, insns[h], n_ev[h][0], n_ev[h][1], n_ev[h][2], n_ev[h][3], n_ev[h][4], n_ev[h][5]);
    end
    if (pass) $display("PASS (%0d cycles, %0d instructions on hart 0)", cycles, insns[0]);
    else      $display("FAIL code=%0d (%0d cycles)", code, cycles);
    $finish;
  endtask

  always @(posedge clk) begin
    if (!rst_n) begin
      mtime <= 64'd0; cycles <= 0; msip_r <= '0; meip_r <= '0; seip_r <= '0; n_busy <= 0; n_c2c <= 0;
      for (int h = 0; h < N; h++) begin
        mtimecmp[h] <= '1; insns[h] <= 0;
        for (int e = 0; e < 6; e++) n_ev[h][e] <= 0;
      end
    end else begin
      mtime <= mtime + 64'd1; cycles <= cycles + 1;
      if (ev_busy) n_busy <= n_busy + 1;
      if (ev_c2c)  n_c2c  <= n_c2c + 1;
      for (int h = 0; h < N; h++) begin
        for (int e = 0; e < 6; e++) if (ev[h][e]) n_ev[h][e] <= n_ev[h][e] + 1;
        if (retire[h]) begin
          insns[h] <= insns[h] + 1;
          if (trace) $display("h%0d %08x %08x", h, retire_pc[h], retire_insn[h]);
        end
        // riscv-tests: the write to tohost is an ordinary (cached) store. A 0 means "nothing" (as in
        // Spike's HTIF): riscv-tests' coherence_torture on the other harts does no-op AMOs (amoadd 0) on
        // random lines, tohost's included.
        if (cm_valid[h] && cm_write[h] && cm_addr[h] == tohost && cm_wstrb[h] == 4'b1111 && in_ram(tohost) &&
            cm_wdata[h] != 32'd0)
          finish_run(cm_wdata[h] == 32'd1, int'(cm_wdata[h] >> 1));
      end
      if (io_wr) begin
        if (io_w == 32'h0010_0000 && io_wstrb[0])     finish_run(io_wdata[15:0] == 16'h5555, int'(io_wdata[31:16]));
        else if (io_w == 32'h1000_0004 && io_wstrb == 4'b1111) finish_run(io_wdata == 32'd1, int'(io_wdata >> 1));
        else if (io_w == tohost && !in_ram(tohost))   finish_run(io_wdata == 32'd1, int'(io_wdata >> 1));
        else if (io_w == 32'h1000_0000 && io_wstrb[0]) $write("%c", io_wdata[7:0]);
        else if (io_w >= 32'h0200_0000 && io_w < 32'h0200_0000 + 4 * N) msip_r[io_h] <= io_wdata[0];
        else if (io_w >= 32'h0200_4000 && io_w < 32'h0200_4000 + 8 * N) begin
          if (io_w[2]) mtimecmp[io_h][63:32] <= io_wdata; else mtimecmp[io_h][31:0] <= io_wdata;
        end else if (io_w == 32'h0C00_0004) begin                     // simple interrupt generator
          if (io_wdata[11]) meip_r[io_hart] <= io_wdata[31];
          if (io_wdata[9])  seip_r[io_hart] <= io_wdata[31];
        end
      end
      if (cycles > max_cycles) begin $display("TIMEOUT"); $finish; end
    end
  end

  // ---------------- checkers ----------------
  int n_checked_reads = 0, n_atomic = 0;
  bit          watch [N];                            // checker 5: an LR or an AMO read is open
  bit          broken [N];                           // ... and another hart has written its line since
  logic [27:0] watch_line [N];
  function automatic bit is_amo(logic [31:0] i); return i[6:0] == 7'b0101111; endfunction
  function automatic bit is_lr(logic [31:0] i);  return is_amo(i) && i[31:27] == 5'b00010; endfunction
  function automatic bit is_sc(logic [31:0] i);  return is_amo(i) && i[31:27] == 5'b00011; endfunction
  always @(negedge clk) if (rst_n) begin
    // 2. same line, same clock, one writer
    for (int a = 0; a < N; a++) for (int b = a + 1; b < N; b++)
      if (cm_valid[a] && cm_valid[b] && in_ram(cm_addr[a]) && cm_addr[a][31:4] == cm_addr[b][31:4] &&
          (cm_write[a] || cm_write[b])) begin
        $display("CHECK FAILED cycle %0d: harts %0d and %0d access line %08x in the same clock, one writing",
                 cycles, a, b, {cm_addr[a][31:4], 4'b0});
        $finish;
      end
    // 1. golden memory: reads first (they are ordered before this clock's writes), then writes
    for (int h = 0; h < N; h++)
      if (cm_valid[h] && !cm_write[h] && in_ram(cm_addr[h])) begin
        n_checked_reads++;
        if (cm_rdata[h] !== shadow[widx(cm_addr[h])]) begin
          $display("CHECK FAILED cycle %0d: hart %0d read %08x from %08x, the last value written there is %08x",
                   cycles, h, cm_rdata[h], cm_addr[h], shadow[widx(cm_addr[h])]);
          $finish;
        end
      end
    for (int h = 0; h < N; h++)
      if (cm_valid[h] && cm_write[h] && in_ram(cm_addr[h]))
        for (int b = 0; b < 4; b++) if (cm_wstrb[h][b]) shadow[widx(cm_addr[h])][8*b +: 8] = cm_wdata[h][8*b +: 8];
    // 5. atomicity, in the scoreboard's order: this clock's reads (LR, AMO read) open a watch, then each
    //    write closes its own hart's watch (failing if the line was written meanwhile) or breaks others'
    for (int h = 0; h < N; h++)
      if (cm_valid[h] && cm_atomic[h] && !cm_write[h] && in_ram(cm_addr[h]) && !is_sc(cm_insn[h])) begin
        watch[h] = 1; broken[h] = 0; watch_line[h] = cm_addr[h][31:4];
      end
    for (int h = 0; h < N; h++)
      if (cm_valid[h] && cm_write[h] && in_ram(cm_addr[h])) begin
        if (cm_atomic[h]) begin
          if (watch[h] && watch_line[h] == cm_addr[h][31:4] && broken[h]) begin
            $display("CHECK FAILED cycle %0d: hart %0d %s to %08x completed, but another hart wrote the line after its %s",
                     cycles, h, is_sc(cm_insn[h]) ? "SC" : "AMO", cm_addr[h], is_sc(cm_insn[h]) ? "LR" : "read");
            $finish;
          end
          n_atomic++; watch[h] = 0;
        end
        for (int o = 0; o < N; o++) if (o != h && watch[o] && watch_line[o] == cm_addr[h][31:4]) broken[o] = 1;
      end
    // 3. single writer / multiple readers and 4. data value, for every set of every cache
    for (int k = 0; k < SETS; k++)
      for (int a = 0; a < N; a++) if (d_st[a][k] != 2'd0) begin
        if (d_st[a][k] != 2'd3) begin                                   // S or E: clean
          logic [31:0] w0;
          for (int q = 0; q < 4; q++) begin
            w0 = mem[widx({d_line[a][k], 4'b0}) + q];
            if (d_data[a][k][32*q +: 32] !== w0) begin
              $display("CHECK FAILED cycle %0d: hart %0d holds line %08x clean (state %0d) but its word %0d differs from memory",
                       cycles, a, {d_line[a][k], 4'b0}, d_st[a][k], q);
              $finish;
            end
          end
        end
        for (int b = a + 1; b < N; b++)
          if (d_st[b][k] != 2'd0 && d_line[b][k] == d_line[a][k] && (d_st[a][k] != 2'd1 || d_st[b][k] != 2'd1)) begin
            $display("CHECK FAILED cycle %0d: line %08x valid in hart %0d (state %0d) and hart %0d (state %0d)",
                     cycles, {d_line[a][k], 4'b0}, a, d_st[a][k], b, d_st[b][k]);
            $finish;
          end
      end
  end
  final if (stats) $display("STATS reads checked against the golden memory: %0d, atomic operations checked: %0d",
                            n_checked_reads, n_atomic);
endmodule
