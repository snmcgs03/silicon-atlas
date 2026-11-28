// soc_l2.sv : shared L2 cache and coherence home node of the SoC (Volume 6), non-blocking.
//
// Behind the L1 interface of Volume 5 (rtl/mp/mp_bus.sv):
//   * a shared, inclusive L2 (direct-mapped, 16-byte lines, write-back) between the harts and DRAM;
//   * a directory: one presence bit per hart per line; probes go only to the caches it names. A cache that
//     silently drops a clean line leaves its bit set: the directory is a superset (a wasted probe, never a
//     missed one);
//   * inclusion: evicting an L2 line first invalidates it in the L1s the directory names ("back-invalidation");
//   * DRAM behind an AXI4 master: 4-beat INCR bursts; reads carry ARID = the requester, so several refills are
//     in flight at once and DRAM may answer them in any order, even interleaving their beats;
//   * a write-back buffer (WBB entries): a dirty victim leaves the L2 at once and is written to DRAM in the
//     background, in order, with one AXI write ID; a refill of a line still in the buffer takes it from there;
//   * devices behind an AXI4-Lite master (uncached loads and stores, one at a time, alongside DRAM traffic);
//   * a coherent agent port (DMA engine and debugger): reads see the newest data, writes invalidate every copy.
//
// Non-blocking home. Each requester (the N harts and the agent port) has one request at a time (its L1 is
// blocking), so the home keeps one miss-status register (MSHR) per requester: M = N + 1 transactions in
// flight. A transaction:
//     LOOKUP (one per clock) -> hit: LAT (the array latency) -> READY -> GRANT
//                            -> miss: [BINV: back-invalidate the victim, dirty data into the WBB] -> AR -> R
//                                     -> install -> READY -> GRANT
// Per-line ordering comes from per-set ownership: a transaction owns its L2 set from lookup to grant, and a
// lookup to an owned set waits. So two transactions never touch the same line (or the same set of this
// direct-mapped L2) at once, a hit to another set is served while misses wait for DRAM ("hit under miss"),
// and misses to different sets overlap ("miss under miss").
// Coherence stays atomic: every probe happens in one clock on one shared probe/grant port (BINV or GRANT of
// one transaction per clock), so the L1 protocol is still the four-state MESI of Volume 5; the transient
// states live here, in the MSHRs, not in the L1s.
//
// LR/SC forward progress: a hart READ whose L2 victim is a line some hart has reserved is served without
// allocating (noalloc to the L1, nothing installed): an L2 conflict miss of its own between LR and SC would
// otherwise remove the reserved line from its L1 every time (found by v-rv32ua-lrsc, 4 harts, 16-set L2).
//
// While any L1 asserts b_lock (an AMO between its read and its write) the home sends no probe and no grant;
// lookups, DRAM traffic and installs continue.
module soc_l2 #(parameter int N = 2, parameter int SETS = 256, parameter int LAT = 3, parameter int WBB = 4,
                parameter int IDW = 4,
                parameter logic [31:0] RAM_BASE = 32'h8000_0000, parameter logic [31:0] RAM_SIZE = 32'h0010_0000) (
  input  logic               clk, rst_n,
  // L1 masters (same interface as mp_bus)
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
  output logic               noalloc,     // with m_gnt: deliver the word, install nothing (LR/SC pin)
  // LR/SC reservations of the harts
  input  logic [N-1:0]       resv_valid,
  input  logic [31:0]        resv_addr [N],
  // probes (directed: s_valid only for caches the directory names)
  output logic [N-1:0]       s_valid,
  output logic [1:0]         s_cmd,
  output logic [31:0]        s_addr,
  input  logic [N-1:0]       s_hit, s_dirty,
  input  logic [127:0]       s_data    [N],
  // coherent agent port (DMA engine / debugger, one word per request)
  input  logic               d_req, d_we,
  input  logic [31:0]        d_addr, d_wdata,
  input  logic [3:0]         d_wstrb,
  output logic               d_ack, d_err,
  output logic [31:0]        d_rdata,
  // AXI4 master to DRAM
  output logic               aw_valid, w_valid, b_ready, ar_valid, r_ready,
  input  logic               aw_ready, w_ready, b_valid, ar_ready, r_valid,
  output logic [IDW-1:0]     aw_id, ar_id,
  input  logic [IDW-1:0]     b_id, r_id,
  output logic [31:0]        aw_addr, ar_addr, w_data,
  output logic [7:0]         aw_len, ar_len,
  output logic [2:0]         aw_size, ar_size,
  output logic [1:0]         aw_burst, ar_burst,
  output logic [3:0]         w_strb,
  output logic               w_last,
  input  logic [1:0]         b_resp, r_resp,
  input  logic [31:0]        r_data,
  input  logic               r_last,
  // AXI4-Lite master to the device fabric
  output logic               io_aw_valid, io_w_valid, io_b_ready, io_ar_valid, io_r_ready,
  input  logic               io_aw_ready, io_w_ready, io_b_valid, io_ar_ready, io_r_valid,
  output logic [31:0]        io_aw_addr, io_ar_addr, io_w_data,
  output logic [3:0]         io_w_strb,
  input  logic [1:0]         io_b_resp, io_r_resp,
  input  logic [31:0]        io_r_data,
  // verification view and events
  output logic               d_l2_valid [SETS],
  output logic               d_l2_dirty [SETS],
  output logic [27:0]        d_l2_line  [SETS],
  output logic [127:0]       d_l2_data  [SETS],
  output logic [N-1:0]       d_l2_dir   [SETS],
  output logic               ev_hit, ev_miss, ev_wb, ev_backinv, ev_probe, ev_dma,
  output logic               ev_buserr,    // DRAM answered SLVERR/DECERR (a fill error also faults the requester)
  output logic [3:0]         ev_inflight,  // refills in flight (AR sent, data not complete)
  output logic               ev_wbb_fwd    // a refill was served from the write-back buffer
);
  localparam int IB = $clog2(SETS), TB = 28 - IB;
  localparam logic [1:0] RD = 2'd0, RDX = 2'd1, UPGR = 2'd2, IO = 2'd3;
  localparam int M  = N + 1;                         // requesters: the N harts and the agent port (index N)
  localparam int KW = $clog2(M + 1);
  localparam int WW = (WBB > 1) ? $clog2(WBB) : 1;
  localparam int HW = (N > 1) ? $clog2(N) : 1;      // hart index width
  localparam logic [IDW-1:0] WID = '0;               // every write-back uses one AXI ID: DRAM keeps them in order

  // ---------------- arrays ----------------
  logic [127:0]  data  [SETS];
  logic [TB-1:0] tag   [SETS];
  logic [SETS-1:0]         valid, dirty;
  logic [SETS-1:0][N-1:0]  dir;

  // ---------------- per-requester transaction state (the MSHRs) ----------------
  typedef enum logic [2:0] {R_IDLE, R_LAT, R_BINV, R_AR, R_R, R_READY, R_IO, R_DONE} rs_t;
  // packed arrays throughout: they synthesise as plain registers (Yosys cannot read unpacked arrays in processes)
  rs_t           [M-1:0]        rs;
  logic          [M-1:0][31:0]  rline;    // line address of the transaction
  logic          [M-1:0][IB-1:0] rset;
  logic          [M-1:0][3:0]   rcnt;
  logic          [M-1:0][127:0] rbuf;     // refill data
  logic          [M-1:0][1:0]   rbeat;
  logic [M-1:0]  rna, rferr, rerr;    // no-allocate read; DRAM error in the refill; IO/address error

  // the current request of requester k (requests stay stable while they wait; checked again at grant)
  logic [M-1:0]       ql;
  logic [M-1:0][1:0]  qc;
  logic [M-1:0][31:0] qa;
  for (genvar h = 0; h < N; h++) begin : g_q
    assign ql[h] = m_req[h]; assign qc[h] = m_cmd[h]; assign qa[h] = m_addr[h];
  end
  assign ql[N] = d_req; assign qc[N] = d_we ? RDX : RD; assign qa[N] = d_addr;
  function automatic logic          q_live(input int k); return ql[k]; endfunction
  function automatic logic [1:0]    q_cmd (input int k); return qc[k]; endfunction
  function automatic logic [31:0]   q_addr(input int k); return qa[k]; endfunction
  function automatic logic          in_ram(input logic [31:0] a); return a >= RAM_BASE && (a - RAM_BASE) < RAM_SIZE; endfunction

  wire locked = |m_lock;

  // a memory transaction owns its set from lookup to grant
  function automatic logic set_busy(input logic [IB-1:0] s);
    for (int j = 0; j < M; j++)
      if ((rs[j] == R_LAT || rs[j] == R_BINV || rs[j] == R_AR || rs[j] == R_R || rs[j] == R_READY) && rset[j] == s) return 1'b1;
    return 1'b0;
  endfunction

  // ---------------- lookup: one new transaction per clock, round robin ----------------
  logic          io_busy;              // the device path is in use
  logic [KW-1:0] lk_last, lk;
  logic          lk_any;
  always_comb begin
    lk = '0; lk_any = 1'b0;
    for (int i = 1; i <= M; i++) begin
      automatic int k = (int'(lk_last) + i) % M;
      automatic logic [31:0] a = q_addr(k);
      automatic logic isio = k != N && q_cmd(k) == IO;
      if (!lk_any && rs[k] == R_IDLE && q_live(k) &&
          (isio ? !io_busy : (!in_ram(a) || !set_busy(a[IB+3:4])))) begin lk_any = 1'b1; lk = KW'(k); end
    end
  end
  wire [31:0]   lk_addr = q_addr(int'(lk));
  wire [1:0]    lk_cmd  = q_cmd(int'(lk));
  wire [IB-1:0] lk_set  = lk_addr[IB+3:4];
  wire          lk_hit  = valid[lk_set] && lk_tag == lk_addr[31:IB+4];
  logic         lk_vres;                // the victim of this lookup is a line some hart has reserved
  wire [TB-1:0] lk_tag = tag[lk_set];
  logic [N-1:0][27:0] resv_line;
  for (genvar h = 0; h < N; h++) begin : g_resv
    assign resv_line[h] = resv_addr[h][31:4];
  end
  always_comb begin
    lk_vres = 1'b0;
    for (int h = 0; h < N; h++)
      if (resv_valid[h] && dir[lk_set][h] && resv_line[h] == {lk_tag, lk_set}) lk_vres = 1'b1;
  end

  // ---------------- write-back buffer ----------------
  logic [WBB-1:0][31:0]  wb_addr;
  logic [WBB-1:0][127:0] wb_data;
  logic [WW-1:0] wb_head, wb_tail;
  logic [WW:0]   wb_n;
  logic          wb_aw_done, wb_w_done;
  logic [1:0]    wb_beat;
  wire           wb_full = wb_n == (WW+1)'(WBB);
  // youngest buffered copy of a line (a line can be evicted twice before the first copy reaches DRAM)
  function automatic logic wbb_find(input logic [31:0] a, output logic [127:0] d);
    logic f; f = 1'b0; d = '0;
    for (int i = 0; i < WBB; i++) begin
      automatic logic [WW-1:0] e = wb_head + WW'(i);
      if (i < int'(wb_n) && wb_addr[e][31:4] == a[31:4]) begin f = 1'b1; d = wb_data[e]; end
    end
    return f;
  endfunction

  // ---------------- probe / grant port: one action per clock, round robin ----------------
  // candidates: back-invalidation (needs the WBB to have room), grant, completion of an IO access or error
  logic [KW-1:0] pt_last, pt;
  logic          pt_any;
  always_comb begin
    pt = '0; pt_any = 1'b0;
    for (int i = 1; i <= M; i++) begin
      automatic int k = (int'(pt_last) + i) % M;
      if (!pt_any && ((rs[k] == R_BINV && !locked && !wb_full) || (rs[k] == R_READY && !locked) || rs[k] == R_DONE))
        begin pt_any = 1'b1; pt = KW'(k); end
    end
  end
  wire [IB-1:0] p_set  = rset[pt];
  wire [HW-1:0] ph     = HW'(pt);               // the hart, when pt is not the agent port
  wire          p_dma  = int'(pt) == N;
  wire [31:0]   p_addr = q_addr(int'(pt));
  wire          p_live = q_live(int'(pt)) && p_addr[31:4] == rline[pt][31:4];
  wire [1:0]    p_cmd  = q_cmd(int'(pt));
  wire do_backinv = pt_any && rs[pt] == R_BINV;
  wire do_grant   = pt_any && rs[pt] == R_READY && p_live;
  wire do_drop    = pt_any && rs[pt] == R_READY && !p_live;     // the request went away
  wire do_done    = pt_any && rs[pt] == R_DONE;
  always_comb begin
    s_valid = '0; s_cmd = RD; s_addr = rline[pt];
    if (do_backinv) begin
      s_cmd = RDX; s_addr = {tag[p_set], p_set, 4'b0}; s_valid = dir[p_set];
    end else if (do_grant) begin
      s_cmd = (p_cmd == UPGR) ? UPGR : p_cmd;
      for (int h = 0; h < N; h++) s_valid[h] = !rna[pt] && dir[p_set][h] && (p_dma || h != int'(pt));
    end
  end
  logic          owner;
  logic [127:0]  owner_data;
  always_comb begin
    owner = 1'b0; owner_data = '0; shared = 1'b0;
    for (int h = 0; h < N; h++) if (s_valid[h]) begin
      if (s_hit[h]) shared = 1'b1;
      if (s_dirty[h]) begin owner = 1'b1; owner_data = s_data[h]; end
    end
  end
  wire [127:0] cur_line = owner ? owner_data : data[p_set];     // the line after this clock's probes

  // grant outputs
  always_comb begin
    m_gnt = '0; fill = rna[pt] ? rbuf[pt] : cur_line; err = 1'b0; noalloc = do_grant && rna[pt];
    io_rdata = io_q; d_ack = 1'b0; d_err = 1'b0;
    d_rdata = cur_line[32*d_addr[3:2] +: 32];
    if (do_done) begin
      if (p_dma) begin d_ack = 1'b1; d_err = 1'b1; end
      else begin m_gnt[ph] = q_live(int'(pt)); err = rerr[pt]; end
    end else if (do_grant) begin
      if (p_dma) begin d_ack = 1'b1; d_err = rferr[pt]; end else begin m_gnt[ph] = 1'b1; err = rferr[pt]; end
    end
  end
  logic [127:0] dma_line;               // an agent write: the word merged into the line
  always_comb begin
    dma_line = cur_line;
    for (int b = 0; b < 4; b++) if (d_wstrb[b]) dma_line[32*d_addr[3:2] + 8*b +: 8] = d_wdata[8*b +: 8];
  end

  // ---------------- AXI4 reads: one AR at a time, round robin over transactions in R_AR ----------------
  logic [KW-1:0] ar_last, ar_k;
  logic          ar_any;
  logic [M-1:0]  fwd_hit;               // R_AR transactions whose line is in the write-back buffer
  logic [M-1:0][127:0] fwd_data;
  always_comb for (int k = 0; k < M; k++) begin
    automatic logic [127:0] d;
    fwd_hit[k] = rs[k] == R_AR && wbb_find(rline[k], d);
    fwd_data[k] = d;
  end
  always_comb begin
    ar_k = '0; ar_any = 1'b0;
    for (int i = 1; i <= M; i++) begin
      automatic int k = (int'(ar_last) + i) % M;
      if (!ar_any && rs[k] == R_AR && !fwd_hit[k]) begin ar_any = 1'b1; ar_k = KW'(k); end
    end
  end
  assign ar_valid = ar_any;
  assign ar_id    = IDW'(ar_k);
  assign ar_addr  = {rline[ar_k][31:4], 4'b0};
  assign ar_len = 8'd3; assign ar_size = 3'd2; assign ar_burst = 2'b01;
  assign r_ready  = 1'b1;               // every RID belongs to a transaction waiting in R_R
  // ---------------- AXI4 writes: the write-back buffer drains in order ----------------
  assign aw_valid = wb_n != 0 && !wb_aw_done;
  assign aw_id    = WID;
  assign aw_addr  = {wb_addr[wb_head][31:4], 4'b0};
  assign aw_len = 8'd3; assign aw_size = 3'd2; assign aw_burst = 2'b01;
  assign w_valid  = wb_n != 0 && !wb_w_done;
  assign w_data   = wb_data[wb_head][32*wb_beat +: 32];
  assign w_strb   = 4'hF;
  assign w_last   = wb_beat == 2'd3;
  assign b_ready  = wb_n != 0 && wb_aw_done && wb_w_done;

  // ---------------- AXI4-Lite to devices (one access at a time) ----------------
  logic [KW-1:0] io_k;
  logic          io_aw_done, io_w_done;
  logic [31:0]   io_q;
  wire [HW-1:0] ih = HW'(io_k);
  wire io_wr = |m_io_wstrb[ih];
  wire io_on = io_busy && rs[io_k] == R_IO;
  assign io_aw_valid = io_on && io_wr && !io_aw_done;
  assign io_w_valid  = io_on && io_wr && !io_w_done;
  assign io_aw_addr  = rline[io_k]; assign io_w_data = m_io_wdata[ih]; assign io_w_strb = m_io_wstrb[ih];
  assign io_b_ready  = io_on && io_wr && io_aw_done && io_w_done;
  assign io_ar_valid = io_on && !io_wr && !io_aw_done;          // io_aw_done doubles as "AR sent"
  assign io_ar_addr  = rline[io_k];
  assign io_r_ready  = io_on && !io_wr && io_aw_done;

  // ---------------- state ----------------
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      valid <= '0; dirty <= '0; dir <= '0;
      lk_last <= KW'(M - 1); pt_last <= KW'(M - 1); ar_last <= KW'(M - 1);
      rna <= '0; rferr <= '0; rerr <= '0;
      for (int k = 0; k < M; k++) begin rs[k] <= R_IDLE; rcnt[k] <= '0; rbeat[k] <= '0; rset[k] <= '0; rline[k] <= '0; end
      wb_head <= '0; wb_tail <= '0; wb_n <= '0; wb_aw_done <= 1'b0; wb_w_done <= 1'b0; wb_beat <= '0;
      io_busy <= 1'b0; io_k <= '0; io_aw_done <= 1'b0; io_w_done <= 1'b0; io_q <= '0;
    end else begin
      automatic logic wb_push = 1'b0, wb_pop = 1'b0;
      // ---- lookup ----
      if (lk_any) begin
        automatic int k = int'(lk);
        lk_last <= lk; rline[k] <= lk_addr; rset[k] <= lk_set; rcnt[k] <= LAT[3:0];
        rna[k] <= 1'b0; rferr[k] <= 1'b0; rerr[k] <= 1'b0;
        if (k != N && lk_cmd == IO) begin
          rs[k] <= R_IO; io_busy <= 1'b1; io_k <= lk; io_aw_done <= 1'b0; io_w_done <= 1'b0;
        end
        else if (!in_ram(lk_addr)) begin rerr[k] <= 1'b1; rs[k] <= R_DONE; end
        else if (lk_hit) rs[k] <= R_LAT;
        else if (valid[lk_set] && lk_vres && k != N && lk_cmd == RD) begin rna[k] <= 1'b1; rs[k] <= R_AR; end
        else if (valid[lk_set]) rs[k] <= R_BINV;
        else rs[k] <= R_AR;
      end
      // ---- hit latency ----
      for (int k = 0; k < M; k++) if (rs[k] == R_LAT) begin
        if (rcnt[k] <= 4'd1) rs[k] <= R_READY; else rcnt[k] <= rcnt[k] - 4'd1;
      end
      // ---- refills served from the write-back buffer ----
      for (int k = 0; k < M; k++) if (fwd_hit[k]) begin
        rbuf[k] <= fwd_data[k];
        if (!rna[k]) begin
          data[rset[k]] <= fwd_data[k]; tag[rset[k]] <= rline[k][31:IB+4];
          valid[rset[k]] <= 1'b1; dirty[rset[k]] <= 1'b0; dir[rset[k]] <= '0;
        end
        rs[k] <= R_READY;
      end
      // ---- AR ----
      if (ar_valid && ar_ready) begin rs[ar_k] <= R_R; rbeat[ar_k] <= '0; ar_last <= ar_k; end
      // ---- R: beats routed by RID ----
      if (r_valid && r_ready) begin
        automatic int k = int'(r_id);
        rbuf[k][32*rbeat[k] +: 32] <= r_data; rbeat[k] <= rbeat[k] + 2'd1;
        if (r_resp != 2'b00) rferr[k] <= 1'b1;
        if (r_last) begin
          if (!rna[k] && !rferr[k] && r_resp == 2'b00) begin
            data[rset[k]] <= {r_data, rbuf[k][95:0]}; tag[rset[k]] <= rline[k][31:IB+4];
            valid[rset[k]] <= 1'b1; dirty[rset[k]] <= 1'b0; dir[rset[k]] <= '0;
          end
          rs[k] <= R_READY;
        end
      end
      // ---- probe / grant port ----
      if (pt_any) pt_last <= pt;
      // an L1 victim write-back travels with that L1's request: written into the L2 (inclusion) at its grant
      if (do_grant && !p_dma && m_wb[ph]) begin : victim
        automatic logic [IB-1:0] vs = m_wb_addr[ph][IB+3:4];
        data[vs] <= m_wb_data[ph]; dirty[vs] <= 1'b1; dir[vs][ph] <= 1'b0;
      end
      if (do_backinv) begin
        automatic int k = int'(pt);
        if (dirty[p_set] || owner) begin
          wb_addr[wb_tail] <= {tag[p_set], p_set, 4'b0}; wb_data[wb_tail] <= owner ? owner_data : data[p_set];
          wb_push = 1'b1;
        end
        dir[p_set] <= '0; valid[p_set] <= 1'b0; dirty[p_set] <= 1'b0;
        rs[k] <= R_AR;
      end
      if (do_drop) rs[pt] <= R_IDLE;
      if (do_done) begin rs[pt] <= R_IDLE; rerr[pt] <= 1'b0; end
      if (do_grant) begin
        automatic int k = int'(pt);
        rs[k] <= R_IDLE;
        if (!rna[k] && !rferr[k]) begin
          if (p_dma) begin
            data[p_set] <= d_we ? dma_line : cur_line;
            if (d_we || owner) dirty[p_set] <= 1'b1;
            if (d_we) dir[p_set] <= '0;
          end else begin
            if (owner) begin data[p_set] <= owner_data; dirty[p_set] <= 1'b1; end
            if (p_cmd == RD) dir[p_set][ph] <= 1'b1;
            else begin dir[p_set] <= '0; dir[p_set][ph] <= 1'b1; end
          end
        end
      end
      // ---- write-back buffer drain (AW + 4 W beats, then B; one at a time, one ID) ----
      if (aw_valid && aw_ready) wb_aw_done <= 1'b1;
      if (w_valid && w_ready) begin wb_beat <= wb_beat + 2'd1; if (w_last) wb_w_done <= 1'b1; end
      if (b_valid && b_ready) begin wb_pop = 1'b1; wb_aw_done <= 1'b0; wb_w_done <= 1'b0; wb_beat <= '0; end
      if (wb_push) wb_tail <= wb_tail + 1'b1;
      if (wb_pop)  wb_head <= wb_head + 1'b1;
      wb_n <= wb_n + (wb_push ? 1 : 0) - (wb_pop ? 1 : 0);
      // ---- device access ----
      if (io_on) begin
        if (io_wr) begin
          if (io_aw_valid && io_aw_ready) io_aw_done <= 1'b1;
          if (io_w_valid && io_w_ready) io_w_done <= 1'b1;
          if (io_b_valid && io_b_ready) begin rerr[io_k] <= io_b_resp != 2'b00; rs[io_k] <= R_DONE; io_busy <= 1'b0; end
        end else begin
          if (io_ar_valid && io_ar_ready) io_aw_done <= 1'b1;
          if (io_r_valid && io_r_ready) begin io_q <= io_r_data; rerr[io_k] <= io_r_resp != 2'b00; rs[io_k] <= R_DONE; io_busy <= 1'b0; end
        end
      end
    end

  // ---------------- verification view and events ----------------
  always_comb for (int s = 0; s < SETS; s++) begin
    d_l2_valid[s] = valid[s]; d_l2_dirty[s] = dirty[s]; d_l2_line[s] = {tag[s], IB'(s)};
    d_l2_data[s] = data[s]; d_l2_dir[s] = dir[s];
  end
  assign ev_buserr  = (b_valid && b_ready && b_resp != 2'b00) || (r_valid && r_ready && r_resp != 2'b00);
  assign ev_hit     = lk_any && int'(lk) != N && lk_cmd != IO && in_ram(lk_addr) && lk_hit;
  assign ev_miss    = lk_any && int'(lk) != N && lk_cmd != IO && in_ram(lk_addr) && !lk_hit;
  assign ev_wb      = b_valid && b_ready;
  assign ev_backinv = do_backinv && |s_valid;
  assign ev_probe   = do_grant && |s_valid;
  assign ev_dma     = d_ack;
  always_comb begin
    ev_inflight = '0;
    for (int k = 0; k < M; k++) if (rs[k] == R_R || (rs[k] == R_AR && !fwd_hit[k])) ev_inflight = ev_inflight + 4'd1;
  end
  assign ev_wbb_fwd = |fwd_hit;
endmodule
