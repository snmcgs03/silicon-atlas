// Silicon Atlas, Volume 17: a layered, self-checking testbench without a library.
// transaction -> generator -> driver -> DUT -> monitor -> scoreboard (+ coverage, + assertions)
// The same structure UVM formalises; here every part is plain SystemVerilog that Verilator runs.
interface fifo_if (input logic clk);
  logic rst, wr, rd, full, empty; logic [7:0] wdata, rdata; logic [2:0] count;
endinterface

class fifo_txn;                                    // one cycle of stimulus
  bit wr, rd; bit [7:0] data;
  function void randomize_txn(int wr_pct, int rd_pct);   // a hand-written 'constraint'
    wr = ($urandom_range(99) < wr_pct); rd = ($urandom_range(99) < rd_pct); data = 8'($urandom);
  endfunction
endclass

class driver;                                      // turns transactions into pin wiggles
  virtual fifo_if vif;
  function new(virtual fifo_if v); vif = v; endfunction
  task drive(fifo_txn t);
    vif.wr <= t.wr; vif.rd <= t.rd; vif.wdata <= t.data;
    @(posedge vif.clk);
  endtask
endclass

class scoreboard;                                  // reference model: a queue
  bit [7:0] model[$]; int checked = 0, errors = 0;
  function void step(bit wr, bit rd, bit [7:0] wdata, bit full, bit empty, bit [7:0] rdata, bit [2:0] count);
    bit push = wr && !full, pop = rd && !empty;
    if (count != model.size()) begin errors++; $display("ERROR count %0d, model %0d", count, model.size()); end
    if (!empty && rdata != model[0]) begin errors++; $display("ERROR rdata %h, model %h", rdata, model[0]); end
    checked++;
    if (pop) void'(model.pop_front());
    if (push) model.push_back(wdata);
  endfunction
endclass

class coverage;                                    // functional coverage, by hand: each bin is a counter
  int hits[string];
  function void sample(bit wr, bit rd, bit full, bit empty);
    if (full && wr) hits["write while full"]++;
    if (empty && rd) hits["read while empty"]++;
    if (wr && rd && !full && !empty) hits["push and pop together"]++;
    if (full) hits["full"]++;
    if (empty) hits["empty"]++;
  endfunction
  function int holes(); int h = 0; string k[5] = '{"write while full", "read while empty", "push and pop together", "full", "empty"};
    foreach (k[i]) if (!hits.exists(k[i])) begin h++; $display("coverage hole: %s", k[i]); end
    return h; endfunction
endclass

module dv_tb_fifo;
  logic clk = 0; always #5 clk = ~clk;
  fifo_if vif(clk);
  dv_fifo #(.W(8), .DEPTH(4)) dut(.clk(clk), .rst(vif.rst), .wr(vif.wr), .rd(vif.rd), .wdata(vif.wdata),
                                    .rdata(vif.rdata), .full(vif.full), .empty(vif.empty), .count(vif.count));
  // assertions: protocol and invariants, checked on every clock
  always @(posedge clk) if (!vif.rst) begin
    assert (!(vif.full && vif.empty)) else $error("full and empty together");
    assert (vif.count <= 4) else $error("count out of range");
  end
  scoreboard sb = new(); coverage cov = new();
  // monitor: samples the pins just before each edge and feeds the checkers
  always @(posedge clk) if (!vif.rst) begin
    sb.step(vif.wr, vif.rd, vif.wdata, vif.full, vif.empty, vif.rdata, vif.count);
    cov.sample(vif.wr, vif.rd, vif.full, vif.empty);
  end
  initial begin
    driver drv = new(vif); fifo_txn t = new(); int seed;
    if (!$value$plusargs("seed=%d", seed)) seed = 1;
    void'($urandom(seed));
    vif.rst = 1; vif.wr = 0; vif.rd = 0; vif.wdata = 0; repeat (2) @(posedge clk); vif.rst <= 0;
    // three phases steer the random traffic: fill (mostly writes), drain (mostly reads), mixed
    repeat (40)  begin t.randomize_txn(80, 20); drv.drive(t); end
    repeat (40)  begin t.randomize_txn(20, 80); drv.drive(t); end
    repeat (400) begin t.randomize_txn(50, 50); drv.drive(t); end
    $display("checked %0d cycles, %0d errors, %0d coverage holes", sb.checked, sb.errors, cov.holes());
    if (sb.errors == 0 && cov.holes() == 0) $display("PASS dv_tb_fifo"); else $display("FAIL dv_tb_fifo");
    $finish;
  end
endmodule
