// tb_soc.sv : harness for the Silicon Atlas SoC (rtl/soc, Volume 6).
//   +rom=<hex>     boot ROM image (sw/soc/bootrom.S, built by tests/run_soc.sh)
//   +flash=<hex>   flash image at 0x2000_0000 (tools/mkflash.py: header + program)
//   +dram=<hex>    DRAM image at 0x8000_0000 (direct boot: skip the flash copy)
//   +boot=dram     strap GPIO input 0 high: the boot ROM jumps straight to DRAM (default: boot from flash)
//   +uart_rx=<s>   characters sent to the UART RX pin (8N1, 16 clocks/bit), +rx_gap clocks apart (default 200), from
//                  clock +rx_at (20000), or with +rx_after=<c> only after the SoC has printed the character c
//   +lat=<n>       DRAM latency in clocks (default 20)       +max=<n> cycle limit     +stats   statistics
//   +tohost=<hex>  riscv-tests exit address (a store of a non-zero word ends the run; 1 = pass)
// Compile options: -DNHARTS=<n> (2), -DL1_SETS=<n> (64), -DL2_SETS=<n> (256), -DSB_DEPTH=<n> (4)
//
// Checkers, every clock (a violation stops the run with "CHECK FAILED"):
//   1 golden memory: every read completed by an L1 or by the DMA engine returns the last value written
//     (by an L1 or the DMA engine) in the order those accesses completed
//   2 no two agents complete accesses to one line in the same clock if one of them writes
//   3 single writer / multiple readers among the L1s
//   4 data value: a line clean in an L1 (S or E) equals the L2's copy
//   5 atomicity of LR/SC and AMOs
//   6 inclusion: every line valid in an L1 is valid in the L2
//   7 directory: every L1 holding a line has its presence bit set in the L2 directory
//   8 a clean L2 line equals DRAM
`timescale 1ns/1ps
module tb_soc;
`ifndef NHARTS
  `define NHARTS 2
`endif
`ifndef L1_SETS
  `define L1_SETS 64
`endif
`ifndef L2_SETS
  `define L2_SETS 256
`endif
`ifndef SB_DEPTH
  `define SB_DEPTH 4
`endif
  localparam int N = `NHARTS, SETS = `L1_SETS, L2S = `L2_SETS;
  localparam logic [31:0] BASE = 32'h8000_0000, FBASE = 32'h2000_0000;
  localparam int AW = 18, WORDS = 1 << AW, FWORDS = 1 << 18;          // 1 MiB DRAM, 1 MiB flash
  localparam int IB2 = $clog2(L2S);

  logic clk = 0, rst_n = 0;
  always #5 clk = ~clk;

  // ---------------- the SoC ----------------
  logic        aw_valid, w_valid, b_ready, ar_valid, r_ready, aw_ready, w_ready, b_valid, ar_ready, r_valid, w_last, r_last;
  logic [31:0] aw_addr, ar_addr, w_data, r_data, gpio_in, gpio_out, gpio_oe, exit_data;
  logic [7:0]  aw_len, ar_len;
  logic [3:0]  aw_id, ar_id, b_id, r_id;
  logic [2:0]  aw_size, ar_size;
  logic [1:0]  aw_burst, ar_burst, b_resp, r_resp;
  logic [3:0]  w_strb;
  logic        spi_sck, spi_cs_n, spi_mosi, spi_mosi_oe, uart_tx, uart_rx, wdt_reset, exit_valid;
  // peripheral subsystem pads and the RTC clock domain (always on here; power-aware tests are in tb/tb_periph.sv)
  logic [7:0]  pad_i, pad_o, pad_oe, pad_pu;
  logic        clk_rtc = 0, rtc_pwr_on = 1, rtc_iso = 0;
  initial begin #1; forever #18.65 clk_rtc = ~clk_rtc; end            // 37.3 ns: not a multiple of the core clock
  logic [3:0]  spi_dq;
  logic        jtag_tck, jtag_tms, jtag_tdi, jtag_trst_n, jtag_tdo, ndmreset;
  logic [N-1:0] debug_mode;
  logic [N-1:0] retire, cm_valid, cm_write, cm_atomic;
  logic [31:0] retire_pc [N], retire_insn [N], cm_addr [N], cm_wdata [N], cm_rdata [N], cm_insn [N];
  logic [3:0]  cm_wstrb [N];
  logic [1:0]  d_st [N][SETS];
  logic [27:0] d_line [N][SETS];
  logic [127:0] d_data [N][SETS];
  logic        d_l2_valid [L2S], d_l2_dirty [L2S];
  logic [27:0] d_l2_line [L2S];
  logic [127:0] d_l2_data [L2S];
  logic [N-1:0] d_l2_dir [L2S];
  logic        dma_ack, dma_we;
  logic [31:0] dma_addr, dma_wdata, dma_rdata;
  logic [5:0]  ev_l1 [N];
  logic [2:0]  ev_sb [N];
  logic [6:0]  ev_l2;

  soc_top #(.N(N), .L1_SETS(SETS), .L2_SETS(L2S), .SB_DEPTH(`SB_DEPTH)) dut (.*);

  // ---------------- DRAM: AXI4 slave, INCR bursts, fixed latency ----------------
  logic [31:0] mem [0:WORDS-1];
  logic [31:0] shadow [0:WORDS-1];
  function automatic logic in_ram(logic [31:0] a); return a >= BASE && ((a - BASE) >> 2) < WORDS; endfunction
  function automatic int widx(logic [31:0] a); return int'((a - BASE) >> 2); endfunction
  int lat;
  // read channel: up to 8 bursts outstanding, each answered after +lat clocks. With +ooo (default on) DRAM
  // picks, beat by beat, any burst whose latency has elapsed: responses come back out of order and bursts of
  // different IDs interleave, as AXI4 allows; beats of one ID stay in order.
  localparam int RQ = 8;
  logic [3:0]  rq_id [RQ]; logic [31:0] rq_addr [RQ]; logic [7:0] rq_left [RQ]; longint rq_t [RQ]; logic [RQ-1:0] rq_v;
  bit ooo = 1; int sel; longint now_c = 0; int n_ooo = 0, max_rq = 0;
  always_comb begin
    sel = -1;
    for (int e = 0; e < RQ; e++)
      if (rq_v[e] && rq_t[e] <= now_c) begin
        automatic bit older_same = 0;
        for (int o = 0; o < RQ; o++) if (rq_v[o] && rq_id[o] == rq_id[e] && rq_t[o] < rq_t[e]) older_same = 1;
        if (!older_same && (sel < 0 || (!ooo && rq_t[e] < rq_t[sel]))) sel = e;
      end
  end
  int pick_r = -1;                              // the burst chosen this clock (random among the eligible)
  always @(negedge clk) begin
    automatic int c = 0, cand [RQ];
    for (int e = 0; e < RQ; e++)
      if (rq_v[e] && rq_t[e] <= now_c) begin
        automatic bit older_same = 0;
        for (int o = 0; o < RQ; o++) if (rq_v[o] && rq_id[o] == rq_id[e] && rq_t[o] < rq_t[e]) older_same = 1;
        if (!older_same) begin cand[c] = e; c++; end
      end
    pick_r = c == 0 ? -1 : (ooo ? cand[$urandom_range(c - 1)] : sel);
  end
  assign ar_ready = !(&rq_v);
  assign r_valid  = pick_r >= 0;
  assign r_id     = pick_r >= 0 ? rq_id[pick_r] : '0;
  assign r_data   = pick_r >= 0 && in_ram(rq_addr[pick_r]) ? mem[widx(rq_addr[pick_r])] : 32'hDEAD_BEEF;
  assign r_resp   = pick_r >= 0 && !in_ram(rq_addr[pick_r]) ? 2'b11 : 2'b00;
  assign r_last   = pick_r >= 0 && rq_left[pick_r] == 0;
  always @(posedge clk)
    if (!rst_n) begin rq_v <= '0; now_c <= 0; end
    else begin
      automatic int nv = 0;
      now_c <= now_c + 1;
      if (r_valid && r_ready) begin
        if (pick_r != sel) n_ooo++;
        if (rq_left[pick_r] == 0) rq_v[pick_r] <= 1'b0;
        else begin rq_left[pick_r] <= rq_left[pick_r] - 1; rq_addr[pick_r] <= rq_addr[pick_r] + 4; end
      end
      if (ar_valid && ar_ready) begin
        automatic int f = -1;
        for (int e = RQ - 1; e >= 0; e--) if (!rq_v[e]) f = e;
        rq_v[f] <= 1'b1; rq_id[f] <= ar_id; rq_addr[f] <= ar_addr; rq_left[f] <= ar_len; rq_t[f] <= now_c + lat;
      end
      for (int e = 0; e < RQ; e++) nv += rq_v[e];
      if (nv > max_rq) max_rq = nv;
    end
  // write channel
  logic        wr_have; logic [31:0] wr_addr; logic wr_bpend; int wr_wait;
  assign aw_ready = !wr_have && !wr_bpend;
  assign w_ready  = wr_have;
  assign b_valid  = wr_bpend && wr_wait == 0;
  assign b_resp   = 2'b00;
  logic [3:0] wr_id; assign b_id = wr_id;
  always @(posedge clk)
    if (!rst_n) begin wr_have <= 0; wr_bpend <= 0; end
    else begin
      if (aw_valid && aw_ready) begin wr_have <= 1; wr_addr <= aw_addr; wr_id <= aw_id; end
      if (w_valid && w_ready) begin
        if (in_ram(wr_addr)) for (int b = 0; b < 4; b++) if (w_strb[b]) mem[widx(wr_addr)][8*b +: 8] <= w_data[8*b +: 8];
        wr_addr <= wr_addr + 4;
        if (w_last) begin wr_have <= 0; wr_bpend <= 1; wr_wait <= lat; end
      end
      if (wr_bpend) begin if (wr_wait != 0) wr_wait <= wr_wait - 1; else if (b_ready) wr_bpend <= 0; end
    end

  // ---------------- board: SPI NOR flash, UART terminal, GPIO loopback (tb/soc_models.sv) ----------------
  logic [3:0] flash_dq, flash_dq_oe;
  spi_flash_model #(.WORDS(FWORDS)) flash_m (.clk, .sck(spi_sck), .cs_n(spi_cs_n), .mosi(spi_mosi), .dq(flash_dq), .dq_oe(flash_dq_oe));
  // the board: each IO line is driven by whoever enables it, else pulled up; IO0 by the SoC unless released
  for (genvar i = 0; i < 4; i++) begin : g_dq
    assign spi_dq[i] = flash_dq_oe[i] ? flash_dq[i] : (i == 0 && spi_mosi_oe) ? spi_mosi : 1'b1;
  end
  always @(posedge clk) if (rst_n && spi_mosi_oe && flash_dq_oe[0] && !spi_cs_n)
    fail("SPI IO0 driven by both the SoC and the flash (bus contention)");
  uart_model #(.BIT(16)) term (.clk, .tx(uart_tx), .rx(uart_rx));          // DLL = 1 (reset value): 16 clocks per bit
  string rx_str; int rx_at, rx_gap;
  bit boot_dram;
  assign gpio_in = {gpio_out[15:0], 15'b0, boot_dram};                 // loopback: OUT[15:0] -> IN[31:16]
  // pads: 6 = SCL, 7 = SDA, open drain with pull-ups and an I2C EEPROM (address 0x50, clock stretching);
  // pads 0-5 read back what the SoC drives, or their pull-up when released
  logic eep_scl_oe, eep_sda_oe;
  wire  scl = !((pad_oe[6] && !pad_o[6]) || eep_scl_oe), sda = !((pad_oe[7] && !pad_o[7]) || eep_sda_oe);
  i2c_eeprom eeprom (.scl, .sda, .scl_oe(eep_scl_oe), .sda_oe(eep_sda_oe));
  always_comb begin
    for (int k = 0; k < 6; k++) pad_i[k] = pad_oe[k] ? pad_o[k] : pad_pu[k];
    pad_i[6] = scl; pad_i[7] = sda;
  end
  // PWM observation: clocks each pad is driven high (reported with +stats)
  int pad_hi [6], pad_clk = 0;
  always @(posedge clk) if (rst_n) begin pad_clk++; for (int k = 0; k < 6; k++) if (pad_oe[k] && pad_o[k]) pad_hi[k]++; end
  final if (eeprom.writes || eeprom.reads) $display("EEPROM: %0d bytes written, %0d read, %0d clock stretches", eeprom.writes, eeprom.reads, eeprom.stretches);

  // ---------------- JTAG debugger (tb/jtag_bfm.sv), +jtag_test: runs with sw/soc/dbg.c ----------------
`ifndef OPENOCD
  jtag_bfm jtag (.tck(jtag_tck), .tms(jtag_tms), .tdi(jtag_tdi), .trst_n(jtag_trst_n), .tdo(jtag_tdo));
`else
  // OpenOCD drives the pins through the remote_bitbang protocol (ip/pulp/riscv-dbg/tb/remote_bitbang.c),
  // TCP port 9823; the BFM is left unconnected. One remote_bitbang command every 4 clocks.
  logic b_tck, b_tms, b_tdi, b_trst_n;
  jtag_bfm jtag (.tck(b_tck), .tms(b_tms), .tdi(b_tdi), .trst_n(b_trst_n), .tdo(1'b0));
  import "DPI-C" function int jtag_tick(input int port, output bit tck, output bit tms, output bit tdi,
                                        output bit trstn, input bit tdo);
  bit o_tck, o_tms, o_tdi, o_trstn = 1; int tick_div = 0;
  assign jtag_tck = o_tck; assign jtag_tms = o_tms; assign jtag_tdi = o_tdi; assign jtag_trst_n = o_trstn;
  // The connection opens once the program says it runs (GPIO OUT[13], sw/soc/gdb_demo.c): GDB's software
  // breakpoints are writes to DRAM, and written while the boot ROM is still copying the image they would be
  // overwritten (or break the checksum). The core has no hardware triggers (Sdtrig) yet.
  bit ocd_on = 0;
  always @(posedge clk) if (rst_n) begin
    tick_div <= tick_div + 1;
    if (gpio_out[13]) ocd_on <= 1;
    if (ocd_on && tick_div % 4 == 0) begin
      automatic int r = jtag_tick(9823, o_tck, o_tms, o_tdi, o_trstn, jtag_tdo);
      if (r != 0) begin $display("OpenOCD closed the connection"); $finish; end
    end
  end
`endif
  bit jtag_test = 0, jtag_ok = 0; int jtag_fails = 0;
  // a debugger reset loses whatever was dirty in the caches, as on real silicon: the golden memory restarts from DRAM
  always @(posedge ndmreset) for (int i = 0; i < WORDS; i++) shadow[i] = mem[i];
  logic [31:0] mbox;                                                   // debug mailbox (+mbox, set below)
  task automatic jcheck(input bit ok, input string what, input logic [31:0] got);
    if (!ok) begin jtag_fails++; $display("JTAG FAIL: %s (got %08x)", what, got); end
    else $display("JTAG ok:   %s", what);
  endtask
  // DM registers (Debug Spec 0.13)
  localparam logic [6:0] DATA0 = 7'h04, DMCONTROL = 7'h10, DMSTATUS = 7'h11, ABSTRACTCS = 7'h16, COMMAND = 7'h17,
                         SBCS = 7'h38, SBADDRESS0 = 7'h39, SBDATA0 = 7'h3C;
  task automatic wait_status(input int bitn, input string what);
    logic [31:0] v; int n = 0;
    do begin jtag.dmi_read(DMSTATUS, v); n++; end while (!v[bitn] && n < 200);
    jcheck(v[bitn], what, v);
  endtask
  task automatic reg_access(input bit wr, input logic [15:0] regno, inout logic [31:0] val);
    logic [31:0] cs; int n = 0;
    if (wr) jtag.dmi_write(DATA0, val);
    jtag.dmi_write(COMMAND, {8'd0, 1'b0, 3'd2, 1'b0, 1'b0, 1'b1, wr, regno});   // access register, 32 bits, transfer
    do begin jtag.dmi_read(ABSTRACTCS, cs); n++; end while (cs[12] && n < 200);
    if (cs[10:8] != 0) begin jtag_fails++; $display("JTAG FAIL: abstract command on %04x: cmderr %0d", regno, cs[10:8]);
                             jtag.dmi_write(ABSTRACTCS, 32'h700); end
    if (!wr) jtag.dmi_read(DATA0, val);
  endtask
  task automatic sb_read(input logic [31:0] a, output logic [31:0] v);
    jtag.dmi_write(SBCS, (32'd2 << 17) | (32'd1 << 20));     // 32-bit, read on address
    jtag.dmi_write(SBADDRESS0, a); jtag.dmi_read(SBDATA0, v);
  endtask
  task automatic sb_write(input logic [31:0] a, input logic [31:0] v);
    logic [31:0] cs;
    jtag.dmi_write(SBCS, 32'd2 << 17);
    jtag.dmi_write(SBADDRESS0, a); jtag.dmi_write(SBDATA0, v);
    jtag.dmi_read(SBCS, cs); jcheck(cs[14:12] == 0 && !cs[22], "system bus write without error", cs);
  endtask
  initial begin
    logic [31:0] v, dpc0, c1, c2;
    jtag_test = $test$plusargs("jtag_test");
    if (jtag_test) begin
      wait (rst_n); wait (gpio_out[14]);
      jtag.reset();
      jtag.idcode(v);          jcheck(v == 32'h2495_11C3, "IDCODE 0x249511C3", v);
      jtag.dtmcs(v);           jcheck(v[3:0] == 4'd1 && v[9:4] == 6'd7, "DTMCS: debug spec 0.13 DTM, abits 7", v);
      jtag.dmi_write(DMCONTROL, 32'h1);
      jtag.dmi_read(DMSTATUS, v); jcheck(v[3:0] == 4'd2 && v[7], "DMSTATUS: version 0.13, authenticated", v);
      // system reset from the debugger
      jtag.dmi_write(DMCONTROL, 32'h3); repeat (50) @(posedge clk);
      jcheck(!gpio_out[14], "ndmreset resets the harts and the devices (GPIO OUT cleared)", gpio_out);
      jtag.dmi_write(DMCONTROL, 32'h1);
      wait_status(19, "DMSTATUS.allhavereset after ndmreset");
      jtag.dmi_write(DMCONTROL, 32'h1000_0001);                  // ackhavereset
      wait (gpio_out[14]);                                       // booted again from flash
      $display("JTAG: SoC rebooted after ndmreset (cycle %0d)", cycles);
      // halt hart 0
      jtag.dmi_write(DMCONTROL, 32'h8000_0001);
      wait_status(9, "hart 0 halted on haltreq");
      jtag.dmi_write(DMCONTROL, 32'h1);
      reg_access(0, 16'h07B0, v); jcheck(v[8:6] == 3'd3 && v[31:28] == 4'd4, "dcsr: cause haltreq, xdebugver 4", v);
      reg_access(0, 16'h07B1, dpc0); jcheck(dpc0 >= 32'h8000_0000 && dpc0 < 32'h8010_0000, "dpc in the program", dpc0);
      reg_access(0, 16'h100B, v); jcheck(v == 0, "a1 (x11) = 0 in the loop", v);
      reg_access(0, 16'h0F14, v); jcheck(v == 0, "mhartid of the selected hart = 0", v);
      // single step
      reg_access(0, 16'h07B0, v); v[2] = 1'b1; reg_access(1, 16'h07B0, v);
      jtag.dmi_write(DMCONTROL, 32'h4000_0001);                  // resumereq
      wait_status(9, "halted again after one step");
      jtag.dmi_write(DMCONTROL, 32'h1);
      reg_access(0, 16'h07B0, v); jcheck(v[8:6] == 3'd4, "dcsr: cause step", v);
      reg_access(0, 16'h07B1, c1); jcheck(c1 != dpc0 && (c1 - dpc0 < 16 || dpc0 - c1 < 16), "dpc moved by one instruction", c1);
      v[2] = 1'b0; v[15] = 1'b1; reg_access(1, 16'h07B0, v);    // no more stepping; EBREAK in M-mode enters debug mode
      // write a register
      v = 32'h1234_5678; reg_access(1, 16'h100B, v);
      v = 0; reg_access(0, 16'h100B, v); jcheck(v == 32'h1234_5678, "a1 written and read back", v);
      // system bus access: hart 1 keeps counting while hart 0 is halted (coherent reads of a dirty line)
      if (N > 1) begin
        sb_read(mbox + 32'h80, c1); repeat (2000) @(posedge clk); sb_read(mbox + 32'h80, c2);
        jcheck(c2 > c1, "SBA reads hart 1's counter moving while hart 0 is halted", c2);
      end
      sb_read(32'h0000_1000, v); jcheck(v != 0, "SBA reads the boot ROM over the device fabric", v);
      // resume, release the loop, catch the EBREAK
      jtag.dmi_write(DMCONTROL, 32'h4000_0001);
      wait_status(17, "hart 0 resumed (allresumeack)");
      jtag.dmi_write(DMCONTROL, 32'h1);
      sb_write(mbox, 32'h1);
      wait_status(9, "hart 0 halted on EBREAK");
      reg_access(0, 16'h07B0, v); jcheck(v[8:6] == 3'd1, "dcsr: cause ebreak", v);
      reg_access(0, 16'h07B1, v); v = v + 4; reg_access(1, 16'h07B1, v);   // step over the EBREAK
      reg_access(0, 16'h07B0, v); v[15] = 1'b0; reg_access(1, 16'h07B0, v);
      jtag.dmi_write(DMCONTROL, 32'h4000_0001);
      wait_status(17, "hart 0 resumed after the EBREAK");
      jtag.dmi_write(DMCONTROL, 32'h1);
      $display("JTAG: %0d checks failed, %0d scans, %0d busy retries", jtag_fails, jtag.n_scans, jtag.n_busy);
      jtag_ok = jtag_fails == 0;
    end
  end

  // ---------------- run control ----------------
  string romf, flashf, dramf, bootm;
  int max_cycles, cycles;
  int insns [N];
  bit trace, stats;
  logic [31:0] tohost;
  longint n_l1 [N][6], n_sb [N][3], n_l2 [6], n_dma;
  initial begin
    if (!$value$plusargs("max=%d", max_cycles)) max_cycles = 30_000_000;
    if (!$value$plusargs("mbox=%h", mbox)) mbox = 32'h800F_0000;    // sw/soc/dbg.c's mailbox: top of RAM - 64 KiB
    if (!$value$plusargs("lat=%d", lat)) lat = 20;
    if (!$value$plusargs("tohost=%h", tohost)) tohost = 32'h0;
    if (!$value$plusargs("uart_rx=%s", rx_str)) rx_str = "";
    if (!$value$plusargs("rx_at=%d", rx_at)) rx_at = 20000;
    if (!$value$plusargs("rx_gap=%d", rx_gap)) rx_gap = 200;
    if (!$value$plusargs("boot=%s", bootm)) bootm = "flash";
    boot_dram = bootm == "dram";
    trace = $test$plusargs("trace"); stats = $test$plusargs("stats");
    for (int i = 0; i < WORDS; i++) mem[i] = 32'h0;
    for (int i = 0; i < FWORDS; i++) flash_m.words[i] = 32'hFFFF_FFFF;
    if ($value$plusargs("rom=%s", romf)) $readmemh(romf, dut.rom.rom); else begin $display("need +rom=<hex>"); $finish; end
    if ($value$plusargs("flash=%s", flashf)) $readmemh(flashf, flash_m.words);
    if ($value$plusargs("dram=%s", dramf)) $readmemh(dramf, mem);
    if ($value$plusargs("hex=%s", dramf)) begin $readmemh(dramf, mem); boot_dram = 1; end   // tools/cosim.py convention
    for (int i = 0; i < WORDS; i++) shadow[i] = mem[i];
    repeat (3) @(posedge clk);
    rst_n = 1;
  end
  string rx_after;
  initial begin
    #1;
    if (!$value$plusargs("rx_after=%s", rx_after)) rx_after = "";
    if (rx_str.len() != 0) term.send(rx_str, rx_at, rx_gap, rx_after.len() != 0 ? rx_after[0] : 8'd0);
  end

  task automatic finish_run(input bit pass, input int code);
    // let the UART finish sending what the program printed (its TX FIFO and shifter, then the terminal)
    for (int i = 0; i < 200_000 && !(dut.uart.txn == 0 && !dut.uart.tx_busy && term.idle()); i++) @(posedge clk);
    if (stats) begin
      $display("STATS harts=%0d l1_sets=%0d l2_sets=%0d sb=%0d dram_lat=%0d cycles=%0d", N, SETS, L2S, `SB_DEPTH, lat, cycles);
      $display("STATS L2 refills in flight: max %0d, average %0d.%02d while any; DRAM out-of-order beats %0d; refills from the write-back buffer %0d",
               max_inflight, busy_cycles ? int'(sum_inflight / busy_cycles) : 0, busy_cycles ? int'((sum_inflight * 100 / busy_cycles) % 100) : 0, n_ooo, n_fwd);
      $display("STATS l2 hits=%0d misses=%0d dram_writebacks=%0d back_invalidations=%0d directed_probes=%0d dma_words=%0d",
               n_l2[0], n_l2[1], n_l2[2], n_l2[3], n_l2[4], n_l2[5]);
      for (int h = 0; h < N; h++)
        $display("STATS hart%0d insns=%0d l1_hits=%0d l1_misses=%0d upgrades=%0d writebacks=%0d invalidated=%0d supplied=%0d sb_forwarded=%0d sb_full=%0d sb_drained=%0d",
                 h, insns[h], n_l1[h][0], n_l1[h][1], n_l1[h][2], n_l1[h][3], n_l1[h][4], n_l1[h][5], n_sb[h][0], n_sb[h][1], n_sb[h][2]);
    end
    if (jtag_test && !jtag_ok) begin pass = 0; code = 32'hDB6; end
    if (pass) $display("PASS (%0d cycles, %0d instructions on hart 0)", cycles, insns[0]);
    else      $display("FAIL code=%0d (%0d cycles)", code, cycles);
    $finish;
  endtask

  always @(posedge clk) begin
    if (!rst_n) begin
      cycles <= 0;
      for (int h = 0; h < N; h++) begin insns[h] <= 0; for (int e = 0; e < 6; e++) n_l1[h][e] <= 0; for (int e = 0; e < 3; e++) n_sb[h][e] <= 0; end
      for (int e = 0; e < 6; e++) n_l2[e] <= 0;
    end else begin
      cycles <= cycles + 1;
      for (int e = 0; e < 6; e++) if (ev_l2[e]) n_l2[e] <= n_l2[e] + 1;
      for (int h = 0; h < N; h++) begin
        for (int e = 0; e < 6; e++) if (ev_l1[h][e]) n_l1[h][e] <= n_l1[h][e] + 1;
        for (int e = 0; e < 3; e++) if (ev_sb[h][e]) n_sb[h][e] <= n_sb[h][e] + 1;
        if (retire[h]) begin
          insns[h] <= insns[h] + 1;
          if (trace && N > 1) $display("h%0d %08x %08x", h, retire_pc[h], retire_insn[h]);
        end
        if (tohost != 0 && cm_valid[h] && cm_write[h] && cm_addr[h] == tohost && cm_wstrb[h] == 4'b1111 && cm_wdata[h] != 0)
          finish_run(cm_wdata[h] == 32'd1, int'(cm_wdata[h] >> 1));
      end
      if (exit_valid) finish_run(exit_data[15:0] == 16'h5555, int'(exit_data[31:16]));
      if (wdt_reset) begin
        $display("\nWATCHDOG RESET (cycle %0d)", cycles);
        finish_run($test$plusargs("wdt_expect") && gpio_out[15], 32'hD06);   // sw/soc/wdt.c sets OUT[15] when armed
      end
      if (cycles > max_cycles) begin $display("TIMEOUT"); $finish; end
    end
  end

  // ---------------- bus protocol checkers (tb/bus_checkers.sv) ----------------
  chk_axi4 #("DRAM AXI4") c_dram (.clk, .rst_n, .aw_valid, .aw_ready, .aw_id, .aw_addr, .aw_len, .aw_size, .aw_burst,
    .w_valid, .w_ready, .w_data, .w_strb, .w_last, .b_valid, .b_ready, .b_id, .b_resp,
    .ar_valid, .ar_ready, .ar_id, .ar_addr, .ar_len, .ar_size, .ar_burst, .r_valid, .r_ready, .r_id, .r_data, .r_resp, .r_last);
  for (genvar m = 0; m < 3; m++) begin : g_axil
    chk_axil #(m == 0 ? "IO AXI-Lite (L2)" : m == 1 ? "IO AXI-Lite (DMA)" : "IO AXI-Lite (debug SBA)") c_io (.clk, .rst_n,
      .aw_valid(dut.io_awv[m]), .aw_ready(dut.io_awr[m]), .aw_addr(dut.io_awa[m]),
      .w_valid(dut.io_wv[m]), .w_ready(dut.io_wr[m]), .w_data(dut.io_wd[m]), .w_strb(dut.io_ws[m]),
      .b_valid(dut.io_bv[m]), .b_ready(dut.io_br[m]), .b_resp(dut.io_bresp[m]),
      .ar_valid(dut.io_arv[m]), .ar_ready(dut.io_arr[m]), .ar_addr(dut.io_ara[m]),
      .r_valid(dut.io_rv[m]), .r_ready(dut.io_rr[m]), .r_data(dut.io_rd[m]), .r_resp(dut.io_rresp[m]));
  end
  chk_apb #("APB", 12) c_apb (.clk, .rst_n, .psel(dut.psel), .penable(dut.penable), .pwrite(dut.pwrite),
    .paddr(dut.paddr), .pwdata(dut.pwdata), .pstrb(dut.pstrb), .pready(dut.pready));

  // ---------------- co-simulation trace (1 hart): the format tools/cosim.py compares with Spike ----------------
  // pc insn privilege [rd value]; the boot ROM is skipped (Spike runs its own), the trace starts at 0x8000_0000
  bit in_prog = 0;
  if (N == 1) begin : g_cotrace
    always @(posedge clk) if (rst_n && trace && retire[0]) begin
      if (retire_pc[0] == 32'h8000_0000) in_prog = 1;
      if (in_prog) begin
        if (dut.hart[0].core.rd_we && dut.hart[0].core.rd != 5'd0)
          $display("%08x %08x p%0d x%0d %08x", retire_pc[0], retire_insn[0], dut.hart[0].core.priv, dut.hart[0].core.rd, dut.hart[0].core.rd_val);
        else if (dut.hart[0].core.f_we)
          $display("%08x %08x p%0d f%0d %016x", retire_pc[0], retire_insn[0], dut.hart[0].core.priv, dut.hart[0].core.rd, dut.hart[0].core.f_val);
        else $display("%08x %08x p%0d", retire_pc[0], retire_insn[0], dut.hart[0].core.priv);
      end
    end
  end

  function automatic bit wbb_has(input logic [27:0] ln, input logic [127:0] d);
    bit f = 0; logic [127:0] y;
    for (int i = 0; i < dut.l2.WBB; i++) begin
      automatic int e = (int'(dut.l2.wb_head) + i) % dut.l2.WBB;
      if (i < int'(dut.l2.wb_n) && dut.l2.wb_addr[e][31:4] == ln) begin f = 1; y = dut.l2.wb_data[e]; end
    end
    return f && y === d;
  endfunction
  initial begin if ($test$plusargs("in_order")) ooo = 0; end
  int max_inflight = 0, n_fwd = 0; longint sum_inflight = 0, busy_cycles = 0;
  always @(posedge clk) if (rst_n) begin
    if (int'(dut.l2.ev_inflight) > max_inflight) max_inflight = int'(dut.l2.ev_inflight);
    if (dut.l2.ev_inflight != 0) begin sum_inflight += dut.l2.ev_inflight; busy_cycles++; end
    if (dut.l2.ev_wbb_fwd) n_fwd++;
  end
  // ---------------- checkers ----------------
  longint n_reads = 0, n_atomic = 0;
  bit          watch [N], broken [N];
  logic [27:0] watch_line [N];
  function automatic bit is_sc(logic [31:0] i); return i[6:0] == 7'b0101111 && i[31:27] == 5'b00011; endfunction
  task automatic fail(input string m); $display("CHECK FAILED cycle %0d: %s", cycles, m); $finish; endtask
  always @(negedge clk) if (rst_n) begin
    // 2. one writer per line per clock (the L1s and the DMA engine)
    for (int a = 0; a < N; a++) begin
      for (int b = a + 1; b < N; b++)
        if (cm_valid[a] && cm_valid[b] && in_ram(cm_addr[a]) && cm_addr[a][31:4] == cm_addr[b][31:4] && (cm_write[a] || cm_write[b]))
          fail($sformatf("harts %0d and %0d access line %08x in the same clock, one writing", a, b, {cm_addr[a][31:4], 4'b0}));
      if (dma_ack && cm_valid[a] && in_ram(cm_addr[a]) && cm_addr[a][31:4] == dma_addr[31:4] && (cm_write[a] || dma_we))
        fail($sformatf("hart %0d and the DMA engine access line %08x in the same clock, one writing", a, {dma_addr[31:4], 4'b0}));
    end
    // 1. golden memory: reads first, then writes
    for (int h = 0; h < N; h++)
      if (cm_valid[h] && !cm_write[h] && in_ram(cm_addr[h])) begin
        n_reads++;
        if (cm_rdata[h] !== shadow[widx(cm_addr[h])])
          fail($sformatf("hart %0d read %08x from %08x, the last value written there is %08x", h, cm_rdata[h], cm_addr[h], shadow[widx(cm_addr[h])]));
      end
    if (dma_ack && !dma_we && in_ram(dma_addr)) begin
      n_reads++;
      if (dma_rdata !== shadow[widx(dma_addr)])
        fail($sformatf("DMA read %08x from %08x, the last value written there is %08x", dma_rdata, dma_addr, shadow[widx(dma_addr)]));
    end
    // 5. atomicity: open watches for this clock's LRs and AMO reads
    for (int h = 0; h < N; h++)
      if (cm_valid[h] && cm_atomic[h] && !cm_write[h] && in_ram(cm_addr[h]) && !is_sc(cm_insn[h])) begin
        watch[h] = 1; broken[h] = 0; watch_line[h] = cm_addr[h][31:4];
      end
    for (int h = 0; h < N; h++)
      if (cm_valid[h] && cm_write[h] && in_ram(cm_addr[h])) begin
        for (int b = 0; b < 4; b++) if (cm_wstrb[h][b]) shadow[widx(cm_addr[h])][8*b +: 8] = cm_wdata[h][8*b +: 8];
        if (cm_atomic[h]) begin
          if (watch[h] && watch_line[h] == cm_addr[h][31:4] && broken[h])
            fail($sformatf("hart %0d %s to %08x completed after another agent wrote the line", h, is_sc(cm_insn[h]) ? "SC" : "AMO", cm_addr[h]));
          n_atomic++; watch[h] = 0;
        end
        for (int o = 0; o < N; o++) if (o != h && watch[o] && watch_line[o] == cm_addr[h][31:4]) broken[o] = 1;
      end
    if (dma_ack && dma_we && in_ram(dma_addr)) begin
      shadow[widx(dma_addr)] = dma_wdata;
      for (int o = 0; o < N; o++) if (watch[o] && watch_line[o] == dma_addr[31:4]) broken[o] = 1;
    end
    // DRAM error responses never happen in this model: any is a bug in the address path
    if (ev_l2[6]) fail("DRAM answered with an error response");
    // 3, 4, 6, 7: every valid L1 line
    for (int k = 0; k < SETS; k++)
      for (int a = 0; a < N; a++) if (d_st[a][k] != 2'd0) begin
        automatic logic [27:0] ln = d_line[a][k];
        automatic int s2 = int'(ln[IB2-1:0]);
        if (!d_l2_valid[s2] || d_l2_line[s2] != ln)
          fail($sformatf("inclusion: line %08x is in hart %0d's L1 but not in the L2", {ln, 4'b0}, a));
        if (!d_l2_dir[s2][a])
          fail($sformatf("directory: hart %0d holds line %08x but its presence bit is clear", a, {ln, 4'b0}));
        if (d_st[a][k] != 2'd3 && d_data[a][k] !== d_l2_data[s2])
          fail($sformatf("data value: hart %0d holds line %08x clean (state %0d) but it differs from the L2", a, {ln, 4'b0}, d_st[a][k]));
        for (int b = a + 1; b < N; b++)
          if (d_st[b][k] != 2'd0 && d_line[b][k] == ln && (d_st[a][k] != 2'd1 || d_st[b][k] != 2'd1))
            fail($sformatf("line %08x valid in hart %0d (state %0d) and hart %0d (state %0d)", {ln, 4'b0}, a, d_st[a][k], b, d_st[b][k]));
      end
    // 8: clean L2 lines equal DRAM (or the youngest copy still in the L2's write-back buffer: a refill may be
    //    served from there before the write reaches DRAM)
    for (int s = 0; s < L2S; s++)
      if (d_l2_valid[s] && !d_l2_dirty[s] && in_ram({d_l2_line[s], 4'b0}))
        for (int q = 0; q < 4; q++)
          if (d_l2_data[s][32*q +: 32] !== mem[widx({d_l2_line[s], 4'b0}) + q] && !wbb_has(d_l2_line[s], d_l2_data[s]))
            fail($sformatf("L2 line %08x is clean but word %0d differs from DRAM", {d_l2_line[s], 4'b0}, q));
  end
  final if (stats) $display("STATS reads checked against the golden memory: %0d, atomic operations checked: %0d", n_reads, n_atomic);
endmodule
