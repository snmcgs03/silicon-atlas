// tb_top.sv : simulation harness. One memory shared by both ports, a console,
// an exit register and a CLINT-style timer.
//   +hex=<file>   memory image, one 32-bit word per line ($readmemh)
//   +max=<n>      give up after n cycles
//   +tohost=<hex> extra exit address used by the official riscv-tests (value 1 = pass)
// Compile with -DPIPE to test the pipelined core instead of the single-cycle one.
//   0x1000_0000  write: print the low byte as a character
//   0x1000_0004  write: stop the simulation; value 1 = pass
//   0x0200_4000  mtimecmp (low 32 bits)      0x0200_BFF8  mtime (low 32 bits)
`timescale 1ns/1ps
module tb_top;
  parameter logic [31:0] BASE = 32'h8000_0000;
  parameter int          WORDS = 1 << 16;            // 256 KiB

  logic clk = 0, rst_n = 0;
  always #5 clk = ~clk;

  logic [31:0] iaddr, idata, daddr, dwdata, drdata;
  logic [3:0]  dwstrb;
  logic        dread;

  logic [31:0] mem [0:WORDS-1];
  logic [31:0] mtime, mtimecmp;
  wire         irq_timer = (mtime >= mtimecmp);

`ifdef PIPE
  rv_core_pipe   #(.RESET_PC(BASE)) dut (.*);
`else
  rv_core_single #(.RESET_PC(BASE)) dut (.*, .irq_soft(1'b0), .irq_ext(1'b0));
`endif

  wire [31:0] iidx = (iaddr - BASE) >> 2;
  wire [31:0] didx = (daddr - BASE) >> 2;
  wire        dram = (daddr >= BASE) && (didx < WORDS);
  assign idata  = (iidx < WORDS) ? mem[iidx] : 32'h0;
  assign drdata = dram                    ? mem[didx] :
                  (daddr == 32'h0200_BFF8) ? mtime    :
                  (daddr == 32'h0200_4000) ? mtimecmp : 32'h0;

  int stalls = 0, flushes = 0;       // pipeline statistics (PIPE build only)
  string hexfile;
  int    max_cycles, cycles;
  logic [31:0] tohost;
  initial begin
    if (!$value$plusargs("hex=%s", hexfile)) begin $display("need +hex=<file>"); $finish; end
    if (!$value$plusargs("max=%d", max_cycles)) max_cycles = 2_000_000;
    if (!$value$plusargs("tohost=%h", tohost)) tohost = 32'h1000_0004;
    for (int i = 0; i < WORDS; i++) mem[i] = 32'h0;
    $readmemh(hexfile, mem);
    repeat (3) @(posedge clk);
    rst_n = 1;
  end

  always @(posedge clk) begin
    if (!rst_n) begin
      mtime <= 32'd0; mtimecmp <= 32'hFFFF_FFFF; cycles <= 0;
    end else begin
`ifdef PIPE
      if (dut.stall) stalls  <= stalls + 1;
      if (dut.flush) flushes <= flushes + 1;
`endif
      mtime  <= mtime + 32'd1;
      cycles <= cycles + 1;
      if (|dwstrb) begin
        if (daddr == 32'h1000_0004 || daddr == tohost) begin
`ifdef PIPE
          $display("pipeline: %0d load-use stalls, %0d taken branches/jumps (2 flushed slots each)", stalls, flushes);
`endif
          if (dwdata == 32'd1) $display("PASS (%0d cycles)", cycles);
          else                 $display("FAIL code=%0d (%0d cycles)", dwdata, cycles);
          $finish;
        end else if (dram) begin
          for (int b = 0; b < 4; b++)
            if (dwstrb[b]) mem[didx][8*b +: 8] <= dwdata[8*b +: 8];
        end else if (daddr == 32'h1000_0000) $write("%c", dwdata[7:0]);
        else if (daddr == 32'h0200_4000) mtimecmp <= dwdata;
      end
      if (cycles > max_cycles) begin $display("TIMEOUT"); $finish; end
    end
  end
endmodule
