// tb_mc.sv : harness for the multi-cycle core (one shared memory port).
//   +hex=<file>   memory image, 32-bit words, loaded at 0x8000_0000
//   +max=<n>      give up after n cycles        +tohost=<hex>  riscv-tests exit address
//   +sig_begin=<hex> +sig_end=<hex> +sig_file=<f>   architectural-test signature: at the end, write the
//                 words in [begin, end) to f, one 8-digit hex word per line (as Sail and Spike do)
//   +trace        print every retired instruction (pc, instruction, privilege)
//   +lat=<n>      memory latency in clocks for every RAM access (default 0)
// Compile options: -DTLB=<n> gives the core an n-entry TLB; -DCACHE_SETS=<n> [-DCACHE_WAYS=2]
// puts mc_cache between the core and the memory.
// Memory map (CLINT-compatible addresses, as on QEMU 'virt' and most SoCs):
//   0x0200_0000 msip   0x0200_4000 mtimecmp (lo, hi)   0x0200_BFF8 mtime (lo, hi)
//   0x1000_0000 console (16550 THR: write a byte)      0x1000_0005 16550 LSR (reads 0x60: ready)
//   0x1000_0004 exit, word writes only (1 = pass)      0x0010_0000 exit, QEMU 'virt' style:
//                                                        0x5555 = pass, (code << 16) | 0x3333 = fail
//   0x8000_0000 RAM (1 MiB; 4 MiB with -DBIGMEM)                            anything else: access fault
`timescale 1ns/1ps
module tb_mc;
  localparam logic [31:0] BASE = 32'h8000_0000;
`ifdef BIGMEM
  localparam int          AW = 20;                      // 4 MiB: the largest riscv-vector-tests binaries
`else
  localparam int          AW = 18;                      // 1 MiB
`endif
  localparam int          WORDS = 1 << AW;

  logic clk = 0, rst_n = 0;
  always #5 clk = ~clk;

  logic [31:0] mem_addr, mem_wdata, mem_rdata;
  logic [3:0]  mem_wstrb;
  logic        mem_read, mem_err, mem_ready;
  // core-side signals (to the cache, or straight to memory)
  logic [31:0] c_addr, c_wdata, c_rdata;
  logic [3:0]  c_wstrb;
  logic        c_read, c_err, c_ready, ev_fill;
  logic [63:0] mtime, mtimecmp;
  logic        msip_r;
  // Simple interrupt generator (as in the Sail model and riscv-arch-test): a write to 0x0C00_0004 with
  // bit 31 set raises, with bit 31 clear lowers, the mip bits selected by bits 11 (MEIP), 9 (SEIP), 1 (SSIP).
  logic        sig_meip, sig_seip, sig_ssip_set, sig_ssip_clr;
  logic        retire;
  logic [31:0] retire_pc, retire_insn;

`ifndef TLB
  `define TLB 0
`endif
  mc_core #(.RESET_PC(BASE), .TLB_N(`TLB)) dut (
    .clk, .rst_n, .mem_addr(c_addr), .mem_wdata(c_wdata), .mem_wstrb(c_wstrb), .mem_read(c_read),
    .mem_rdata(c_rdata), .mem_err(c_err), .mem_ready(c_ready),
    .mem_lock(), .mem_atomic(), .mem_boff(), .resv_valid_o(), .resv_addr_o(), .resv_kill(1'b0), .mem_fence(), .fence_ready(1'b1),
    .mtip(mtime >= mtimecmp), .msip(msip_r), .meip(sig_meip), .seip(sig_seip), .ssip_set(sig_ssip_set), .ssip_clr(sig_ssip_clr), .mtime,
    .debug_req(1'b0), .debug_mode(), .insn(),
    .retire, .retire_pc, .retire_insn);

`ifdef CACHE_SETS
`ifndef CACHE_WAYS
  `define CACHE_WAYS 1
`endif
  mc_cache #(.SETS(`CACHE_SETS), .WAYS(`CACHE_WAYS)) u_cache (
    .clk, .rst_n, .c_addr, .c_wdata, .c_read, .c_wstrb, .c_rdata, .c_ready, .c_err,
    .m_addr(mem_addr), .m_wdata(mem_wdata), .m_read(mem_read), .m_wstrb(mem_wstrb),
    .m_rdata(mem_rdata), .m_ready(mem_ready), .m_err(mem_err), .ev_fill);
`else
  assign mem_addr = c_addr; assign mem_wdata = c_wdata; assign mem_read = c_read; assign mem_wstrb = c_wstrb;
  assign c_rdata = mem_rdata; assign c_ready = mem_ready; assign c_err = mem_err; assign ev_fill = 1'b0;
`endif

  // Memory latency: a RAM access completes after 'lat' extra clocks.
  int lat, wait_cnt;
  wire req = mem_read || |mem_wstrb;
  wire ram_req = req && (mem_addr >= BASE);
  assign mem_ready = !ram_req || (wait_cnt >= lat);
  always @(posedge clk) wait_cnt <= (!rst_n || !ram_req || mem_ready) ? 0 : wait_cnt + 1;

  logic [31:0] mem [0:WORDS-1];
  wire  [31:0] idx = (mem_addr - BASE) >> 2;
  wire         ram = (mem_addr >= BASE) && (idx < WORDS);
  wire [31:0] ram_rdata = mem[idx[AW-1:0]];        // continuous assign: cheap to simulate
  wire mmio = mem_addr == 32'h0200_0000 || mem_addr == 32'h0200_4000 || mem_addr == 32'h0200_4004 ||
              mem_addr == 32'h0200_BFF8 || mem_addr == 32'h0200_BFFC ||
              mem_addr == 32'h1000_0000 || mem_addr == 32'h1000_0004 || mem_addr == 32'h0010_0000 ||
              mem_addr == 32'h0C00_0004;
  assign mem_err   = !ram && !mmio && (mem_read || |mem_wstrb);
  assign mem_rdata = ram                          ? ram_rdata        :
                     mem_addr == 32'h0200_0000    ? {31'b0, msip_r}  :
                     mem_addr == 32'h0200_4000    ? mtimecmp[31:0]   :
                     mem_addr == 32'h0200_4004    ? mtimecmp[63:32]  :
                     mem_addr == 32'h0200_BFF8    ? mtime[31:0]      :
                     mem_addr == 32'h0200_BFFC    ? mtime[63:32]     :
                     mem_addr == 32'h1000_0004    ? 32'h0000_6000    : 32'h0;   // LSR: transmitter empty

  string hexfile;
  int max_cycles, cycles, insns, n_reads = 0, n_fills = 0;
  bit trace;
  logic [31:0] tohost, sig_begin, sig_end;
  string sig_file;
  task automatic dump_signature();
    int fd;
    if (sig_file != "") begin
      fd = $fopen(sig_file, "w");
      for (logic [31:0] a = sig_begin; a < sig_end; a += 4) $fdisplay(fd, "%08x", mem[(a - BASE) >> 2]);
      $fclose(fd);
    end
  endtask
  initial begin
    if (!$value$plusargs("sig_file=%s", sig_file)) sig_file = "";
    if (!$value$plusargs("sig_begin=%h", sig_begin)) sig_begin = 0;
    if (!$value$plusargs("sig_end=%h", sig_end)) sig_end = 0;
    if (!$value$plusargs("hex=%s", hexfile)) begin $display("need +hex=<file>"); $finish; end
    if (!$value$plusargs("max=%d", max_cycles)) max_cycles = 5_000_000;
    if (!$value$plusargs("tohost=%h", tohost)) tohost = 32'h1000_0004;
    trace = $test$plusargs("trace");
    if (!$value$plusargs("lat=%d", lat)) lat = 0;
    for (int i = 0; i < WORDS; i++) mem[i] = 32'h0;
    $readmemh(hexfile, mem);
    repeat (3) @(posedge clk);
    rst_n = 1;
  end

  always @(posedge clk) begin
    if (!rst_n) begin
      mtime <= 64'd0; mtimecmp <= '1; msip_r <= 1'b0; cycles <= 0; insns <= 0;
      sig_meip <= 1'b0; sig_seip <= 1'b0; sig_ssip_set <= 1'b0; sig_ssip_clr <= 1'b0;
    end else begin
      mtime  <= mtime + 64'd1;
      sig_ssip_set <= 1'b0; sig_ssip_clr <= 1'b0;                 // one-clock pulses
      if (c_read && c_ready && c_addr >= BASE) n_reads <= n_reads + 1;
      if (ev_fill) n_fills <= n_fills + 1;
      cycles <= cycles + 1;
      if (retire) begin
        insns <= insns + 1;
        if (trace) begin
          if (dut.rd_we && dut.rd != 5'd0) $display("%08x %08x p%0d x%0d %08x", retire_pc, retire_insn, dut.priv, dut.rd, dut.rd_val);
          else if (dut.f_we)               $display("%08x %08x p%0d f%0d %016x", retire_pc, retire_insn, dut.priv, dut.rd, dut.f_val);
          else                             $display("%08x %08x p%0d", retire_pc, retire_insn, dut.priv);
        end
      end
      if (trace && dut.trap) $display("  trap: pc=%08x cause=%0d%s tval=%08x", retire_pc, dut.trap_code, dut.trap_irq ? " (interrupt)" : "", dut.trap_tval);
      if (|mem_wstrb && mem_ready) begin
        if (mem_addr == 32'h0010_0000 && mem_wstrb[0]) begin
`ifdef CACHE_SETS
          $display("memory reads from RAM: %0d, cache line fills: %0d", n_reads, n_fills);
`endif
          if (mem_wdata[15:0] == 16'h5555) $display("PASS (%0d cycles, %0d instructions)", cycles, insns);
          else                             $display("FAIL code=%0d (%0d cycles)", mem_wdata[31:16], cycles);
          $finish;
        end else if ((mem_addr == 32'h1000_0004 && mem_wstrb == 4'b1111) || mem_addr == tohost) begin
`ifdef CACHE_SETS
          $display("memory reads from RAM: %0d, cache line fills: %0d", n_reads, n_fills);
`endif
          if (mem_wdata == 32'd1) $display("PASS (%0d cycles, %0d instructions)", cycles, insns);
          else                    $display("FAIL code=%0d (%0d cycles)", mem_wdata >> 1, cycles);
          dump_signature();
          $finish;
        end else if (ram) begin
          for (int b = 0; b < 4; b++)
            if (mem_wstrb[b]) mem[idx][8*b +: 8] <= mem_wdata[8*b +: 8];
        end else if (mem_addr == 32'h1000_0000 && mem_wstrb[0]) $write("%c", mem_wdata[7:0]);
        else if (mem_addr == 32'h0200_0000) msip_r <= mem_wdata[0];
        else if (mem_addr == 32'h0C00_0004) begin
          if (mem_wdata[11]) sig_meip <= mem_wdata[31];
          if (mem_wdata[9])  sig_seip <= mem_wdata[31];
          if (mem_wdata[1])  begin sig_ssip_set <= mem_wdata[31]; sig_ssip_clr <= !mem_wdata[31]; end
        end
        else if (mem_addr == 32'h0200_4000) mtimecmp[31:0]  <= mem_wdata;
        else if (mem_addr == 32'h0200_4004) mtimecmp[63:32] <= mem_wdata;
      end
      if (cycles > max_cycles) begin $display("TIMEOUT"); $finish; end
    end
  end
endmodule
