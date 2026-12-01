// Silicon Atlas, Volume 17: the same FIFO testbench in UVM 1.2.
// Not executed by this repository's open flow (it needs a UVM-capable simulator: Xcelium, VCS, Questa,
// Riviera-PRO, or Verilator 5.028+ with the Accellera UVM library). Compare it with dv_tb_fifo.sv,
// which has the same structure in plain SystemVerilog and runs here.
`include "uvm_macros.svh"
import uvm_pkg::*;

interface fifo_if (input logic clk);
  logic rst, wr, rd, full, empty; logic [7:0] wdata, rdata; logic [2:0] count;
  clocking drv_cb @(posedge clk); output wr, rd, wdata; endclocking
  clocking mon_cb @(posedge clk); input rst, wr, rd, wdata, rdata, full, empty, count; endclocking
endinterface

// ---------------------------------------------------------------- transaction
class fifo_item extends uvm_sequence_item;
  rand bit wr, rd; rand bit [7:0] data;
  bit full, empty; bit [7:0] rdata; bit [2:0] count;          // observed by the monitor
  `uvm_object_utils_begin(fifo_item)
    `uvm_field_int(wr, UVM_ALL_ON) `uvm_field_int(rd, UVM_ALL_ON) `uvm_field_int(data, UVM_ALL_ON)
  `uvm_object_utils_end
  function new(string name = "fifo_item"); super.new(name); endfunction
endclass

// ---------------------------------------------------------------- sequences
class fifo_rand_seq extends uvm_sequence #(fifo_item);
  `uvm_object_utils(fifo_rand_seq)
  int n = 100; int wr_pct = 50, rd_pct = 50;
  function new(string name = "fifo_rand_seq"); super.new(name); endfunction
  task body();
    repeat (n) begin
      fifo_item it = fifo_item::type_id::create("it");
      start_item(it);
      if (!it.randomize() with { wr dist {1 := wr_pct, 0 := 100 - wr_pct}; rd dist {1 := rd_pct, 0 := 100 - rd_pct}; })
        `uvm_error("SEQ", "randomize failed")
      finish_item(it);
    end
  endtask
endclass

class fifo_fill_drain_vseq extends uvm_sequence #(fifo_item);   // fill, drain, then mixed traffic
  `uvm_object_utils(fifo_fill_drain_vseq)
  function new(string name = "fifo_fill_drain_vseq"); super.new(name); endfunction
  task body();
    fifo_rand_seq s = fifo_rand_seq::type_id::create("s");
    s.n = 40;  s.wr_pct = 80; s.rd_pct = 20; s.start(m_sequencer);
    s.n = 40;  s.wr_pct = 20; s.rd_pct = 80; s.start(m_sequencer);
    s.n = 400; s.wr_pct = 50; s.rd_pct = 50; s.start(m_sequencer);
  endtask
endclass

// ---------------------------------------------------------------- agent
class fifo_driver extends uvm_driver #(fifo_item);
  `uvm_component_utils(fifo_driver)
  virtual fifo_if vif;
  function new(string name, uvm_component parent); super.new(name, parent); endfunction
  function void build_phase(uvm_phase phase);
    if (!uvm_config_db#(virtual fifo_if)::get(this, "", "vif", vif)) `uvm_fatal("DRV", "no vif")
  endfunction
  task run_phase(uvm_phase phase);
    vif.drv_cb.wr <= 0; vif.drv_cb.rd <= 0;
    @(negedge vif.rst);
    forever begin
      seq_item_port.get_next_item(req);
      vif.drv_cb.wr <= req.wr; vif.drv_cb.rd <= req.rd; vif.drv_cb.wdata <= req.data;
      @(vif.drv_cb);
      seq_item_port.item_done();
    end
  endtask
endclass

class fifo_monitor extends uvm_monitor;
  `uvm_component_utils(fifo_monitor)
  virtual fifo_if vif;
  uvm_analysis_port #(fifo_item) ap;
  function new(string name, uvm_component parent); super.new(name, parent); ap = new("ap", this); endfunction
  function void build_phase(uvm_phase phase);
    if (!uvm_config_db#(virtual fifo_if)::get(this, "", "vif", vif)) `uvm_fatal("MON", "no vif")
  endfunction
  task run_phase(uvm_phase phase);
    forever begin
      @(vif.mon_cb);
      if (!vif.mon_cb.rst) begin
        fifo_item it = fifo_item::type_id::create("it");
        it.wr = vif.mon_cb.wr; it.rd = vif.mon_cb.rd; it.data = vif.mon_cb.wdata;
        it.full = vif.mon_cb.full; it.empty = vif.mon_cb.empty; it.rdata = vif.mon_cb.rdata; it.count = vif.mon_cb.count;
        ap.write(it);
      end
    end
  endtask
endclass

class fifo_agent extends uvm_agent;
  `uvm_component_utils(fifo_agent)
  fifo_driver drv; fifo_monitor mon; uvm_sequencer #(fifo_item) sqr;
  function new(string name, uvm_component parent); super.new(name, parent); endfunction
  function void build_phase(uvm_phase phase);
    mon = fifo_monitor::type_id::create("mon", this);
    if (get_is_active() == UVM_ACTIVE) begin
      drv = fifo_driver::type_id::create("drv", this);
      sqr = uvm_sequencer#(fifo_item)::type_id::create("sqr", this);
    end
  endfunction
  function void connect_phase(uvm_phase phase);
    if (get_is_active() == UVM_ACTIVE) drv.seq_item_port.connect(sqr.seq_item_export);
  endfunction
endclass

// ---------------------------------------------------------------- scoreboard and coverage
class fifo_scoreboard extends uvm_scoreboard;
  `uvm_component_utils(fifo_scoreboard)
  uvm_analysis_imp #(fifo_item, fifo_scoreboard) imp;
  bit [7:0] model[$]; int checked;
  function new(string name, uvm_component parent); super.new(name, parent); imp = new("imp", this); endfunction
  function void write(fifo_item t);
    bit push = t.wr && !t.full, pop = t.rd && !t.empty;
    if (t.count != model.size()) `uvm_error("SB", $sformatf("count %0d, model %0d", t.count, model.size()))
    if (!t.empty && t.rdata != model[0]) `uvm_error("SB", $sformatf("rdata %h, model %h", t.rdata, model[0]))
    checked++;
    if (pop) void'(model.pop_front());
    if (push) model.push_back(t.data);
  endfunction
  function void report_phase(uvm_phase phase);
    `uvm_info("SB", $sformatf("checked %0d cycles", checked), UVM_LOW)
  endfunction
endclass

class fifo_coverage extends uvm_subscriber #(fifo_item);
  `uvm_component_utils(fifo_coverage)
  fifo_item t;
  covergroup cg;
    cp_wr: coverpoint t.wr; cp_rd: coverpoint t.rd;
    cp_lvl: coverpoint t.count { bins empty = {0}; bins mid = {[1:3]}; bins full = {4}; }
    x_ops: cross cp_wr, cp_rd, cp_lvl;          // write while full, read while empty, both at once...
  endgroup
  function new(string name, uvm_component parent); super.new(name, parent); cg = new(); endfunction
  function void write(fifo_item x); t = x; cg.sample(); endfunction
endclass

// ---------------------------------------------------------------- environment and test
class fifo_env extends uvm_env;
  `uvm_component_utils(fifo_env)
  fifo_agent agt; fifo_scoreboard sb; fifo_coverage cov;
  function new(string name, uvm_component parent); super.new(name, parent); endfunction
  function void build_phase(uvm_phase phase);
    agt = fifo_agent::type_id::create("agt", this);
    sb  = fifo_scoreboard::type_id::create("sb", this);
    cov = fifo_coverage::type_id::create("cov", this);
  endfunction
  function void connect_phase(uvm_phase phase);
    agt.mon.ap.connect(sb.imp);
    agt.mon.ap.connect(cov.analysis_export);
  endfunction
endclass

class fifo_test extends uvm_test;
  `uvm_component_utils(fifo_test)
  fifo_env env;
  function new(string name, uvm_component parent); super.new(name, parent); endfunction
  function void build_phase(uvm_phase phase); env = fifo_env::type_id::create("env", this); endfunction
  task run_phase(uvm_phase phase);
    fifo_fill_drain_vseq v = fifo_fill_drain_vseq::type_id::create("v");
    phase.raise_objection(this);
    v.start(env.agt.sqr);
    phase.drop_objection(this);
  endtask
endclass

module uvm_tb_top;
  logic clk = 0; always #5 clk = ~clk;
  fifo_if vif(clk);
  dv_fifo #(.W(8), .DEPTH(4)) dut(.clk(clk), .rst(vif.rst), .wr(vif.wr), .rd(vif.rd), .wdata(vif.wdata),
                                    .rdata(vif.rdata), .full(vif.full), .empty(vif.empty), .count(vif.count));
  initial begin vif.rst = 1; repeat (2) @(posedge clk); vif.rst = 0; end
  initial begin
    uvm_config_db#(virtual fifo_if)::set(null, "*", "vif", vif);
    run_test("fifo_test");
  end
endmodule
