// mp_bus.sv : the snooping bus of the multi-core cluster (Volume 5).
//
// N masters (the harts' L1 caches). Each clock the round-robin arbiter grants at most one request,
// and the granted transaction completes in that clock (an atomic bus):
//   * every other cache snoops it (s_valid) and answers whether it holds the line (shared) and
//     whether it holds it dirty; a dirty owner supplies the line (cache-to-cache transfer) and the
//     same data is written to memory, so memory is up to date again;
//   * a dirty victim of the requester is written to memory in the same transaction;
//   * IO transactions go to the device port, uncached, one word.
// While any cache asserts b_lock (an AMO between its read and its write) nobody is granted.
//
// Latency: with lat > 0 a chosen transaction holds the bus for lat clocks and takes effect (snoops, data,
// memory) in its last clock, so a miss costs lat clocks as it would with real memory. While an AMO holds
// b_lock, a pending transaction does not complete (it would take the line between the AMO's read and
// write). Memory side: one line read port and two line write ports (victim, owner flush), combinational.
// A split-transaction bus or a NoC (Volume 5) overlaps such latencies; this bus does not.
module mp_bus #(parameter int N = 2) (
  input  logic               clk, rst_n,
  input  logic [7:0]         lat,                // clocks per bus transaction (0: completes when chosen)
  // masters
  input  logic [N-1:0]       m_req, m_lock,
  input  logic [1:0]         m_cmd     [N],
  input  logic [31:0]        m_addr    [N],
  input  logic [N-1:0]       m_wb,
  input  logic [31:0]        m_wb_addr [N],
  input  logic [127:0]       m_wb_data [N],
  input  logic [31:0]        m_io_wdata[N],
  input  logic [3:0]         m_io_wstrb[N],
  output logic [N-1:0]       m_gnt,
  output logic [127:0]       fill,
  output logic               shared,
  output logic [31:0]        io_rdata,
  output logic               err,
  // snoop broadcast
  output logic [N-1:0]       s_valid,
  output logic [1:0]         s_cmd,
  output logic [31:0]        s_addr,
  input  logic [N-1:0]       s_hit, s_dirty,
  input  logic [127:0]       s_data    [N],
  // memory (cacheable space)
  output logic [31:0]        mem_raddr,
  input  logic [127:0]       mem_rdata,
  input  logic               mem_rerr,           // no memory at this line
  output logic               mem_we0, mem_we1,
  output logic [31:0]        mem_waddr0, mem_waddr1,
  output logic [127:0]       mem_wdata0, mem_wdata1,
  // devices (uncached)
  output logic               io_req,
  output logic [31:0]        io_addr, io_wdata,
  output logic [3:0]         io_wstrb,
  input  logic [31:0]        io_rd,
  input  logic               io_err,
  // statistics
  output logic               ev_busy,            // a transaction this clock
  output logic               ev_c2c              // ... whose data came from another cache
);
  localparam logic [1:0] RD = 2'd0, RDX = 2'd1, UPGR = 2'd2, IO = 2'd3;
  localparam int IW = (N > 1) ? $clog2(N) : 1;

  // ---------------- round-robin arbiter, with latency ----------------
  logic [IW-1:0] last;                 // the master chosen last; the search starts after it
  logic [IW-1:0] w;                    // the master the arbiter would choose now
  logic          want;
  logic          pend;                 // a chosen transaction is waiting out its latency
  logic [IW-1:0] pm;                   // ... for this master
  logic [7:0]    cnt;
  wire           locked = |m_lock;
  always_comb begin
    want = 1'b0; w = '0;
    for (int k = 1; k <= N; k++) begin
      automatic int c = (int'(last) + k) % N;
      if (!want && m_req[c]) begin want = 1'b1; w = IW'(c); end
    end
  end
  // the transaction that takes effect this clock
  logic          any;
  logic [IW-1:0] g;
  always_comb begin
    any = 1'b0; g = w;
    if (pend) begin g = pm; any = !locked && cnt == 0 && m_req[pm]; end
    else if (lat == 8'd0) any = !locked && want;
  end
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin last <= IW'(N - 1); pend <= 1'b0; pm <= '0; cnt <= '0; end
    else if (pend) begin
      if (any || !m_req[pm]) pend <= 1'b0;             // done (or the request went away)
      else if (!locked && cnt != 0) cnt <= cnt - 8'd1;
    end else if (lat != 8'd0 && want && !locked) begin
      pend <= 1'b1; pm <= w; cnt <= lat - 8'd1; last <= w;
    end else if (any) last <= g;
  always_comb begin m_gnt = '0; if (any) m_gnt[g] = 1'b1; end

  // ---------------- the granted transaction ----------------
  wire [1:0]  cmd  = m_cmd[g];
  wire [31:0] addr = m_addr[g];
  wire        coh  = any && cmd != IO;
  assign s_cmd  = cmd;
  assign s_addr = addr;
  always_comb begin
    s_valid = '0;
    for (int k = 0; k < N; k++) s_valid[k] = coh && k != int'(g);
  end

  logic          owner;                // some other cache holds the line dirty
  logic [127:0]  owner_data;
  always_comb begin
    owner = 1'b0; owner_data = '0; shared = 1'b0;
    for (int k = 0; k < N; k++) if (k != int'(g)) begin
      if (s_hit[k]) shared = 1'b1;
      if (s_dirty[k]) begin owner = 1'b1; owner_data = s_data[k]; end
    end
  end

  assign mem_raddr = {addr[31:4], 4'b0};
  assign fill      = owner ? owner_data : mem_rdata;
  // victim write-back of the requester, and the dirty owner's flush
  assign mem_we0    = coh && m_wb[g];
  assign mem_waddr0 = m_wb_addr[g];
  assign mem_wdata0 = m_wb_data[g];
  assign mem_we1    = coh && owner;
  assign mem_waddr1 = {addr[31:4], 4'b0};
  assign mem_wdata1 = owner_data;

  // devices
  assign io_req   = any && cmd == IO;
  assign io_addr  = addr;
  assign io_wdata = m_io_wdata[g];
  assign io_wstrb = m_io_wstrb[g];
  assign io_rdata = io_rd;
  assign err      = (cmd == IO) ? io_err : (cmd != UPGR && !owner && mem_rerr);

  assign ev_busy = any;
  assign ev_c2c  = coh && owner;
endmodule
