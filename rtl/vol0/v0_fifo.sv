`timescale 1ns/1ps
// v0_fifo.sv : Volume 0, chapter "FIFOs, arbiters and clock-domain crossing".
//   v0_sync2       two-flop synchronizer for one level signal
//   v0_sync_fifo   one clock; DEPTH a power of two; pointers one bit wider than the index
//   v0_async_fifo  write and read in unrelated clocks; Gray-coded pointers cross through v0_sync2
//   v0_rst_sync    asynchronous assert, synchronous de-assert reset

module v0_sync2 #(parameter int W = 1) (input logic clk, rst_n, input logic [W-1:0] d, output logic [W-1:0] q);
  logic [W-1:0] m;                                  // m may go metastable; it has a full clock to settle
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) {q, m} <= '0; else {q, m} <= {m, d};
endmodule

module v0_rst_sync (input logic clk, arst_n, output logic rst_n);
  logic m;
  always_ff @(posedge clk or negedge arst_n)
    if (!arst_n) {rst_n, m} <= 2'b00; else {rst_n, m} <= {m, 1'b1};
endmodule

module v0_sync_fifo #(parameter int W = 8, DEPTH = 8) (
  input  logic clk, rst_n,
  input  logic wr, input logic [W-1:0] wdata, output logic full,
  input  logic rd, output logic [W-1:0] rdata, output logic empty);
  localparam int A = $clog2(DEPTH);
  logic [W-1:0] mem [DEPTH];
  logic [A:0] wp, rp;                               // the extra MSB tells full from empty
  assign empty = (wp == rp);
  assign full  = (wp == {~rp[A], rp[A-1:0]});       // same index, opposite wrap bit
  assign rdata = mem[rp[A-1:0]];                    // first-word fall-through
  always_ff @(posedge clk) if (wr && !full) mem[wp[A-1:0]] <= wdata;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin wp <= '0; rp <= '0; end
    else begin
      if (wr && !full)  wp <= wp + 1'b1;
      if (rd && !empty) rp <= rp + 1'b1;
    end
`ifdef FORMAL
  // Properties (Volume 4, chapter "Formal verification in practice"), checked by tools/formal/formal.py and
  // usable in simulation (verilator -DFORMAL --assert). A shadow queue is the reference model.
  logic [W-1:0] sh [DEPTH]; logic [A:0] cnt; logic past_valid = 1'b0;
  wire push = wr && !full, pop = rd && !empty;
  always @(posedge clk) begin
    past_valid <= 1'b1;
    if (!rst_n) cnt <= '0;
    else begin
      cnt <= cnt + (A+1)'(push) - (A+1)'(pop);
      if (pop) for (int i = 0; i < DEPTH - 1; i++) sh[i] <= sh[i+1];
      if (push) sh[cnt - (A+1)'(pop)] <= wdata;
    end
  end
  always @(posedge clk) if (past_valid && rst_n && $past(rst_n)) begin
    assert (cnt <= (A+1)'(DEPTH));
    assert (empty == (cnt == '0));                    // flags agree with the occupancy
    assert (full  == (cnt == (A+1)'(DEPTH)));
    assert (wp - rp == cnt);                          // pointer invariant
    for (int i = 0; i < DEPTH; i++)                   // every stored word is where the queue says
      if ((A+1)'(i) < cnt) assert (mem[rp[A-1:0] + A'(i)] == sh[i]);
  end
`endif
endmodule

module v0_async_fifo #(parameter int W = 8, DEPTH = 8) (
  input  logic wclk, wrst_n, wr, input logic [W-1:0] wdata, output logic full,
  input  logic rclk, rrst_n, rd, output logic [W-1:0] rdata, output logic empty);
  localparam int A = $clog2(DEPTH);
  logic [W-1:0] mem [DEPTH];
  logic [A:0] wb, rb, wg, rg, wg_r, rg_w;           // binary and Gray pointers; *_r / *_w = synchronized copies
  function automatic logic [A:0] b2g(input logic [A:0] b); return b ^ (b >> 1); endfunction
  // write side
  logic [A:0] wb_n, wg_n;
  assign wb_n = wb + (A+1)'(wr && !full);
  assign wg_n = b2g(wb_n);
  always_ff @(posedge wclk) if (wr && !full) mem[wb[A-1:0]] <= wdata;
  always_ff @(posedge wclk or negedge wrst_n)
    if (!wrst_n) begin wb <= '0; wg <= '0; full <= 1'b0; end
    else begin
      wb <= wb_n; wg <= wg_n;
      // full: Gray write pointer equals the read pointer with its two top bits inverted
      full <= (wg_n == {~rg_w[A:A-1], rg_w[A-2:0]});
    end
  v0_sync2 #(A + 1) i_r2w (.clk(wclk), .rst_n(wrst_n), .d(rg), .q(rg_w));
  // read side
  logic [A:0] rb_n, rg_n;
  assign rb_n = rb + (A+1)'(rd && !empty);
  assign rg_n = b2g(rb_n);
  assign rdata = mem[rb[A-1:0]];
  always_ff @(posedge rclk or negedge rrst_n)
    if (!rrst_n) begin rb <= '0; rg <= '0; empty <= 1'b1; end
    else begin rb <= rb_n; rg <= rg_n; empty <= (rg_n == wg_r); end
  v0_sync2 #(A + 1) i_w2r (.clk(rclk), .rst_n(rrst_n), .d(wg), .q(wg_r));
endmodule
