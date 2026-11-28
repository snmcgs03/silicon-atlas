// mp_l1.sv : private L1 cache of one hart in the multi-core cluster (Volume 5).
//
// Unified (instructions and data share it, as they share the core's one memory port), direct-mapped,
// lines of 16 bytes, write-back and write-allocate, kept coherent with the other harts' caches by the
// MESI protocol on a snooping bus (mp_bus.sv).
//
// The bus is atomic: a granted transaction is completed in the clock it is granted, and every other
// cache snoops it in that same clock. So the protocol has the four stable states only, no transient
// states. (A split-transaction bus or a directory needs transient states; Volume 5 explains them.)
//
//   state  meaning                         can read   can write
//   I      invalid                         no         no
//   S      shared, clean, others may have  yes        after BusUpgr (others invalidate)
//   E      exclusive, clean                yes        yes, silently becomes M
//   M      modified, the only valid copy   yes        yes
//
//   own request           bus command   result
//   read miss             BusRd         E if no other cache has the line, S otherwise
//   write / AMO miss      BusRdX        M (others invalidate; a dirty owner supplies the data)
//   write / AMO hit in S  BusUpgr       M (others invalidate; no data moves)
//   miss on a dirty line  (same transaction) the victim is written back first
//   The access itself completes in its bus transaction (read data or store merged in that clock).
//
//   snooped command       M            E    S    I
//   BusRd                 supply, ->S  ->S  S    I
//   BusRdX, BusUpgr       supply, ->I  ->I  ->I  I
//
// Atomics. An AMO (read, then write) asks for the line in E or M and, while the core holds mem_lock,
// asserts b_lock: the arbiter grants nobody else, so no one can take the line between the read and the
// write. LR/SC: the reservation is lost when another hart's BusRdX/BusUpgr hits the reserved line, or
// when this cache evicts it; an SC whose reservation is gone does not write (the core sees mem_wstrb = 0).
//
// Forward progress of LR/SC. The ISA guarantees that a constrained LR/SC loop eventually succeeds.
// In a small direct-mapped cache the loop's own instruction fetches (or page-table reads) can map to the
// reserved line's set and evict it every iteration: SC would fail for ever (a livelock, found by the
// riscv-tests 'lrsc' test with 4 harts and 4-set caches). So while a reservation is held, a READ that
// would evict the reserved line is served without allocating: a BusRd delivers the word straight to the
// core and the reserved line stays. (A write to that set still evicts it and loses the reservation.)
//
// Addresses below 0x8000_0000 are devices: never cached, passed to the bus as single IO accesses.
module mp_l1 #(parameter int SETS = 64) (
  input  logic         clk, rst_n,
  // core side (mc_core memory port)
  input  logic [31:0]  c_addr, c_wdata,
  input  logic         c_read,
  input  logic [3:0]   c_wstrb,
  input  logic         c_lock,
  input  logic [1:0]   c_boff,            // byte offset of the access: kept for device (IO) accesses
  input  logic         c_resv_valid,
  input  logic [31:0]  c_resv_addr,
  output logic [31:0]  c_rdata,
  output logic         c_ready, c_err,
  output logic         resv_kill,
  // bus master side
  output logic         b_req, b_lock,
  output logic [1:0]   b_cmd,             // 0 BusRd, 1 BusRdX, 2 BusUpgr, 3 IO
  output logic [31:0]  b_addr,            // line address (coherent) or word address (IO)
  output logic         b_wb,              // a dirty victim goes back to memory in this transaction
  output logic [31:0]  b_wb_addr,
  output logic [127:0] b_wb_data,
  output logic [31:0]  b_io_wdata,
  output logic [3:0]   b_io_wstrb,
  input  logic         b_gnt,             // the transaction happens this clock
  input  logic         b_noalloc,         // with b_gnt: deliver the word, do not install the line (SoC L2 pin)
  input  logic [127:0] b_fill,            // line data (from memory or from a dirty owner)
  input  logic         b_shared,          // another cache keeps a copy (BusRd only)
  input  logic [31:0]  b_io_rdata,
  input  logic         b_err,             // nothing at this address
  // snoop side: another master's coherent transaction this clock
  input  logic         s_valid,
  input  logic [1:0]   s_cmd,
  input  logic [31:0]  s_addr,
  output logic         s_hit,             // this cache holds the line (any valid state)
  output logic         s_dirty,           // ... in M: s_data is the only up-to-date copy
  output logic [127:0] s_data,
  // events for statistics
  output logic         ev_hit, ev_miss, ev_upgr, ev_wb, ev_inval, ev_supply,
  // verification view of the arrays (the testbench's coherence checker reads them)
  output logic [1:0]   d_st   [SETS],
  output logic [27:0]  d_line [SETS],            // line address held in each set
  output logic [127:0] d_data [SETS]
);
  localparam int IB = $clog2(SETS);
  localparam int TB = 28 - IB;                       // tag bits
  localparam logic [1:0] I = 2'd0, S = 2'd1, E = 2'd2, M = 2'd3;
  localparam logic [1:0] RD = 2'd0, RDX = 2'd1, UPGR = 2'd2, IO = 2'd3;

  logic [127:0]  data [SETS];
  logic [TB-1:0] tag  [SETS];
  logic [1:0]    st   [SETS];

  // ---------------- the core's request ----------------
  wire [IB-1:0] idx  = c_addr[IB+3:4];
  wire [TB-1:0] ctag = c_addr[31:IB+4];
  wire [1:0]    w    = c_addr[3:2];
  wire          req  = c_read || |c_wstrb;
  wire          wr   = |c_wstrb;
  wire          cacheable = c_addr[31];
  wire          hit  = st[idx] != I && tag[idx] == ctag;
  wire          excl = wr || c_lock;                 // needs the line in E or M
  wire          own  = hit && (st[idx] == E || st[idx] == M);
  wire [27:0]   resv_line = c_resv_addr[31:4];
  // read that must not evict the reserved line: served from the bus without allocating
  wire          pin  = c_resv_valid && !excl && !hit && st[idx] != I && {tag[idx], idx} == resv_line;

  // ---------------- snooping ----------------
  wire [IB-1:0] s_idx = s_addr[IB+3:4];
  wire          s_match = s_valid && st[s_idx] != I && tag[s_idx] == s_addr[31:IB+4];
  assign s_hit   = s_match;
  assign s_dirty = s_match && st[s_idx] == M;
  assign s_data  = data[s_idx];
  // An access may not complete from this cache in a clock in which another master's transaction takes
  // the line: that transaction is ordered first. A write waits for any snoop of its line; a read waits
  // for an invalidating one (BusRdX, BusUpgr). Letting the read complete on its old copy would be
  // sequentially consistent, but an LR doing so would set its reservation on a value that is being
  // overwritten in that very clock, and its SC would then succeed: a lost update (found by sw/mp/sync.c).
  wire          s_conflict = s_match && s_idx == idx && (wr || s_cmd != RD);

  // ---------------- what happens this clock ----------------
  wire [31:0] word = data[idx][32*w +: 32];
  logic hit_done;                                    // completes from the cache this clock
  always_comb begin
    b_req = 1'b0; b_cmd = RD; b_addr = {c_addr[31:4], 4'b0}; b_wb = 1'b0;
    b_wb_addr = {tag[idx], idx, 4'b0}; b_wb_data = data[idx];
    b_io_wdata = c_wdata; b_io_wstrb = c_wstrb;
    c_rdata = word; c_ready = 1'b0; c_err = 1'b0; hit_done = 1'b0;
    if (req) begin
      if (!cacheable) begin
        b_req = 1'b1; b_cmd = IO; b_addr = {c_addr[31:2], c_boff};
        c_ready = b_gnt; c_rdata = b_io_rdata; c_err = b_gnt && b_err;
      end else if (hit && (!excl || own)) begin
        hit_done = !s_conflict;
        c_ready  = hit_done;
      end else begin
        b_req = 1'b1;
        b_cmd = (hit && st[idx] == S) ? UPGR : excl ? RDX : RD;
        b_wb  = !hit && st[idx] == M && !pin;
        // The access completes in the transaction that brings the permission: if it waited for the
        // next clock, another hart's transaction could take the line first, every time (a livelock).
        if (b_gnt && b_err) begin c_ready = 1'b1; c_err = 1'b1; end   // no memory there: access fault
        else if (b_gnt) begin
          c_ready = 1'b1;
          c_rdata = (b_cmd == UPGR) ? word : b_fill[32*w +: 32];
        end
      end
    end
  end
  // While an AMO holds the line, nobody else may use the bus (no one can snoop the line away).
  assign b_lock = c_lock && cacheable && own;

  // LR/SC reservation: lost when another hart takes the line or when this cache evicts it.
  // (a no-allocate grant leaves the victim in place unless it was written back with the request)
  wire        evict = !pin && b_gnt && !b_err && (!b_noalloc || b_wb) && cacheable && b_cmd != UPGR && b_cmd != IO && st[idx] != I &&
                      {tag[idx], idx} == resv_line && c_addr[31:4] != resv_line;
  assign resv_kill = c_resv_valid &&
                     ((s_valid && s_cmd != RD && s_addr[31:4] == resv_line) || evict);

  // line written into the cache by this cache's own transaction: the fill (or, for BusUpgr, the line
  // already here) with the store bytes of the access merged in
  logic [127:0] merged;
  always_comb begin
    merged = (b_cmd == UPGR) ? data[idx] : b_fill;
    for (int b = 0; b < 4; b++) if (c_wstrb[b]) merged[32*w + 8*b +: 8] = c_wdata[8*b +: 8];
  end

  // ---------------- state update ----------------
  integer k;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      for (k = 0; k < SETS; k++) st[k] <= I;
    end else begin
      // 1. another master's transaction (never the same clock as this cache's own grant)
      if (s_match) st[s_idx] <= (s_cmd == RD) ? S : I;
      // 2. this cache's own bus transaction
      if (b_gnt && b_cmd != IO && !b_err && !pin && !b_noalloc) begin
        // the new line, with this access's store bytes already in it (BusRdX / BusUpgr)
        data[idx] <= merged;
        tag[idx]  <= ctag;
        st[idx]   <= (b_cmd == RD) ? (b_shared ? S : E) : M;
      end else if (b_gnt && (b_err || b_noalloc) && b_wb) st[idx] <= I;   // victim written back, nothing installed
      // 3. a write that hits (E or M)
      if (hit_done && wr) begin
        for (int b = 0; b < 4; b++) if (c_wstrb[b]) data[idx][32*w + 8*b +: 8] <= c_wdata[8*b +: 8];
        st[idx] <= M;
      end
    end

  // ---------------- events ----------------
  assign ev_hit    = req && cacheable && hit_done;
  assign ev_miss   = b_gnt && cacheable && !hit && b_cmd != IO;
  assign ev_upgr   = b_gnt && b_cmd == UPGR;
  assign ev_wb     = b_gnt && b_wb;
  assign ev_inval  = s_match && s_cmd != RD;
  assign ev_supply = s_dirty;

  always_comb for (int k = 0; k < SETS; k++) begin
    d_st[k] = st[k]; d_line[k] = {tag[k], IB'(k)}; d_data[k] = data[k];
  end
endmodule
