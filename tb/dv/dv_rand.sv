// Silicon Atlas, Volume 17: constrained randomisation and covergroups, the standard way.
// Lint-checked with Verilator 5.020, which parses but does not solve constraints or collect covergroups;
// run it on any commercial simulator (or Verilator 5.028+, which solves constraints with an SMT solver).
class bus_txn;
  typedef enum {READ, WRITE, IDLE} kind_e;
  rand kind_e        kind;
  rand bit [31:0]    addr;
  rand bit [3:0]     len;           // beats - 1
  rand bit [31:0]    data[];
  constraint c_kind  { kind dist { READ := 45, WRITE := 45, IDLE := 10 }; }
  constraint c_align { addr[1:0] == 2'b00; }
  constraint c_4k    { (addr & 32'hFFF) + (len + 1) * 4 <= 4096; }      // AXI: never cross 4 KB
  constraint c_size  { data.size() == len + 1; }
  constraint c_mix   { kind == IDLE -> len == 0; solve kind before len; }
  function void post_randomize(); if (kind == IDLE) addr = 0; endfunction
endclass

class bus_cov;
  bus_txn t;
  covergroup cg;
    cp_kind : coverpoint t.kind;
    cp_len  : coverpoint t.len { bins single = {0}; bins short_b = {[1:3]}; bins long_b = {[4:15]}; }
    cp_off  : coverpoint t.addr[11:0] { bins page_end = {[12'hFC0:12'hFFC]}; bins other = default; }
    x_kl    : cross cp_kind, cp_len { ignore_bins idle_long = binsof(cp_kind) intersect {bus_txn::IDLE} && binsof(cp_len.long_b); }
  endgroup
  function new(); cg = new(); endfunction
  function void sample(bus_txn x); t = x; cg.sample(); endfunction
endclass

module dv_rand;
  initial begin
    bus_txn t = new(); bus_cov c = new();
    repeat (100) begin
      if (!t.randomize()) $error("randomize failed");
      c.sample(t);
    end
    if (!t.randomize() with { kind == WRITE; len == 15; }) $error("inline constraint failed");
    $display("coverage %0.1f %%", c.cg.get_coverage());
    $finish;
  end
endmodule
