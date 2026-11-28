// soc_xbar.sv : AXI4 crossbar, NM managers x NS subordinates (Volume 6, chapter "Beyond one bus").
// Use: several L2 slices or DMA engines (managers) to several DRAM channels (subordinates), address-interleaved.
//
//   Decode      subordinate = addr[SEL_LSB +: log2(NS)]   (interleave channels every 2^SEL_LSB bytes)
//   IDs         subordinate side ID = {manager index, manager ID}: responses route back by their top bits
//   Arbitration round robin per subordinate for AW and for AR; per manager for B and R (R locked until RLAST)
//   W routing   AXI4 W has no ID. Each AW grant pushes the manager into the subordinate's W-order FIFO and the
//               subordinate into the manager's W-destination FIFO; a W beat moves when both heads agree.
//               Managers must not send W before its AW (this crossbar's documented restriction).
//   Ordering    AXI4 requires same-ID transactions to complete in order. A response from subordinate 1 could
//               overtake one from subordinate 0, so a manager may have reads (and, separately, writes)
//               outstanding to one subordinate at a time; a request to another waits until they complete.
//               (Production crossbars, e.g. PULP axi_demux, track this per ID; per manager is the simple safe rule.)
module soc_xbar #(
  parameter int NM = 2, NS = 2, IDW = 4, SEL_LSB = 12, FD = 4,        // FD: W-order FIFO depth
  localparam int MB = (NM > 1) ? $clog2(NM) : 1, SB = (NS > 1) ? $clog2(NS) : 1, OIDW = IDW + MB)
(
  input  logic clk, rst_n,
  // ---------------- manager ports (slave side of the crossbar), packed per port
  input  logic [NM-1:0]          m_aw_valid, output logic [NM-1:0] m_aw_ready,
  input  logic [NM-1:0][IDW-1:0] m_aw_id,    input  logic [NM-1:0][31:0] m_aw_addr, input logic [NM-1:0][7:0] m_aw_len,
  input  logic [NM-1:0]          m_w_valid,  output logic [NM-1:0] m_w_ready,
  input  logic [NM-1:0][31:0]    m_w_data,   input  logic [NM-1:0][3:0] m_w_strb, input logic [NM-1:0] m_w_last,
  output logic [NM-1:0]          m_b_valid,  input  logic [NM-1:0] m_b_ready,
  output logic [NM-1:0][IDW-1:0] m_b_id,     output logic [NM-1:0][1:0] m_b_resp,
  input  logic [NM-1:0]          m_ar_valid, output logic [NM-1:0] m_ar_ready,
  input  logic [NM-1:0][IDW-1:0] m_ar_id,    input  logic [NM-1:0][31:0] m_ar_addr, input logic [NM-1:0][7:0] m_ar_len,
  output logic [NM-1:0]          m_r_valid,  input  logic [NM-1:0] m_r_ready,
  output logic [NM-1:0][IDW-1:0] m_r_id,     output logic [NM-1:0][31:0] m_r_data, output logic [NM-1:0][1:0] m_r_resp,
  output logic [NM-1:0]          m_r_last,
  // ---------------- subordinate ports (master side of the crossbar)
  output logic [NS-1:0]           s_aw_valid, input  logic [NS-1:0] s_aw_ready,
  output logic [NS-1:0][OIDW-1:0] s_aw_id,    output logic [NS-1:0][31:0] s_aw_addr, output logic [NS-1:0][7:0] s_aw_len,
  output logic [NS-1:0]           s_w_valid,  input  logic [NS-1:0] s_w_ready,
  output logic [NS-1:0][31:0]     s_w_data,   output logic [NS-1:0][3:0] s_w_strb, output logic [NS-1:0] s_w_last,
  input  logic [NS-1:0]           s_b_valid,  output logic [NS-1:0] s_b_ready,
  input  logic [NS-1:0][OIDW-1:0] s_b_id,     input  logic [NS-1:0][1:0] s_b_resp,
  output logic [NS-1:0]           s_ar_valid, input  logic [NS-1:0] s_ar_ready,
  output logic [NS-1:0][OIDW-1:0] s_ar_id,    output logic [NS-1:0][31:0] s_ar_addr, output logic [NS-1:0][7:0] s_ar_len,
  input  logic [NS-1:0]           s_r_valid,  output logic [NS-1:0] s_r_ready,
  input  logic [NS-1:0][OIDW-1:0] s_r_id,     input  logic [NS-1:0][31:0] s_r_data, input logic [NS-1:0][1:0] s_r_resp,
  input  logic [NS-1:0]           s_r_last);

  function automatic logic [SB-1:0] dec(input logic [31:0] a); return SB'(a[SEL_LSB +: SB]); endfunction
  localparam int FB = $clog2(FD);

  // ---------------- per-manager ordering state
  logic [NM-1:0][SB-1:0] rd_dst, wr_dst;           // the subordinate a manager's outstanding reads/writes go to
  logic [NM-1:0][7:0]    rd_cnt, wr_cnt;           // outstanding reads (until RLAST) and writes (until B)
  logic [NM-1:0] ar_ok, aw_ok;
  always_comb for (int m = 0; m < NM; m++) begin
    ar_ok[m] = rd_cnt[m] == 0 || rd_dst[m] == dec(m_ar_addr[m]);
    aw_ok[m] = wr_cnt[m] == 0 || wr_dst[m] == dec(m_aw_addr[m]);
  end

  // ---------------- W bookkeeping: per subordinate, the order of managers; per manager, the order of subordinates
  logic [NS-1:0][FD-1:0][MB-1:0] wo_q;  logic [NS-1:0][FB:0] wo_n;   // subordinate s: which manager's W next
  logic [NM-1:0][FD-1:0][SB-1:0] wd_q;  logic [NM-1:0][FB:0] wd_n;   // manager m: which subordinate its W goes to

  // ---------------- AW / AR arbitration (round robin per subordinate)
  logic [NS-1:0][MB-1:0] aw_last, ar_last;
  logic [NS-1:0] aw_any, ar_any;
  logic [NS-1:0][MB-1:0] aw_sel, ar_sel;
  logic [NS-1:0] aw_hold, ar_hold;                 // a request was offered and not accepted: keep offering it
  logic [NS-1:0][MB-1:0] aw_hsel, ar_hsel;         // (AXI: valid and payload must stay stable until ready)
  always_comb begin
    for (int s = 0; s < NS; s++) begin
      aw_any[s] = 1'b0; ar_any[s] = 1'b0; aw_sel[s] = '0; ar_sel[s] = '0;
      if (aw_hold[s]) begin aw_any[s] = 1'b1; aw_sel[s] = aw_hsel[s]; end
      if (ar_hold[s]) begin ar_any[s] = 1'b1; ar_sel[s] = ar_hsel[s]; end
      for (int k = 1; k <= NM; k++) begin
        int m;
        m = (int'(aw_last[s]) + k) % NM;
        if (!aw_any[s] && m_aw_valid[m] && aw_ok[m] && dec(m_aw_addr[m]) == SB'(s)
            && wo_n[s] != (FB+1)'(FD) && wd_n[m] != (FB+1)'(FD)) begin aw_any[s] = 1'b1; aw_sel[s] = MB'(m); end
        m = (int'(ar_last[s]) + k) % NM;
        if (!ar_any[s] && m_ar_valid[m] && ar_ok[m] && dec(m_ar_addr[m]) == SB'(s)) begin ar_any[s] = 1'b1; ar_sel[s] = MB'(m); end
      end
      s_aw_valid[s] = aw_any[s];
      s_aw_id[s]    = {aw_sel[s], m_aw_id[aw_sel[s]]};
      s_aw_addr[s]  = m_aw_addr[aw_sel[s]];
      s_aw_len[s]   = m_aw_len[aw_sel[s]];
      s_ar_valid[s] = ar_any[s];
      s_ar_id[s]    = {ar_sel[s], m_ar_id[ar_sel[s]]};
      s_ar_addr[s]  = m_ar_addr[ar_sel[s]];
      s_ar_len[s]   = m_ar_len[ar_sel[s]];
    end
    for (int m = 0; m < NM; m++) begin
      m_aw_ready[m] = 1'b0; m_ar_ready[m] = 1'b0;
      for (int s = 0; s < NS; s++) begin
        if (aw_any[s] && aw_sel[s] == MB'(m) && s_aw_ready[s]) m_aw_ready[m] = 1'b1;
        if (ar_any[s] && ar_sel[s] == MB'(m) && s_ar_ready[s]) m_ar_ready[m] = 1'b1;
      end
    end
  end

  // ---------------- W routing: a beat moves when the manager's head says s and subordinate s's head says m
  always_comb begin
    int wm, ws;
    for (int s = 0; s < NS; s++) begin
      wm = int'(wo_q[s][0]);
      s_w_valid[s] = 1'b0; s_w_data[s] = '0; s_w_strb[s] = '0; s_w_last[s] = 1'b0;
      if (wo_n[s] != 0 && wd_n[wm] != 0 && wd_q[wm][0] == SB'(s)) begin
        s_w_valid[s] = m_w_valid[wm]; s_w_data[s] = m_w_data[wm]; s_w_strb[s] = m_w_strb[wm]; s_w_last[s] = m_w_last[wm];
      end
    end
    for (int m = 0; m < NM; m++) begin
      ws = int'(wd_q[m][0]);
      m_w_ready[m] = 1'b0;
      if (wd_n[m] != 0 && wo_n[ws] != 0 && wo_q[ws][0] == MB'(m)) m_w_ready[m] = s_w_ready[ws];
    end
  end

  // ---------------- B and R return paths (round robin per manager; R held until RLAST)
  logic [NM-1:0][SB-1:0] b_last, r_last_s, r_cur;
  logic [NM-1:0] b_any, r_any, r_lock, b_hold, r_hold;
  logic [NM-1:0][SB-1:0] b_hsel, r_hsel;
  logic [NM-1:0][SB-1:0] b_sel, r_sel;
  always_comb begin
    for (int m = 0; m < NM; m++) begin
      b_any[m] = 1'b0; r_any[m] = 1'b0; b_sel[m] = '0; r_sel[m] = '0;
      for (int k = 1; k <= NS; k++) begin
        int s;
        s = (int'(b_last[m]) + k) % NS;
        if (!b_any[m] && s_b_valid[s] && s_b_id[s][OIDW-1 -: MB] == MB'(m)) begin b_any[m] = 1'b1; b_sel[m] = SB'(s); end
        s = (int'(r_last_s[m]) + k) % NS;
        if (!r_any[m] && s_r_valid[s] && s_r_id[s][OIDW-1 -: MB] == MB'(m)) begin r_any[m] = 1'b1; r_sel[m] = SB'(s); end
      end
      if (b_hold[m]) begin b_any[m] = 1'b1; b_sel[m] = b_hsel[m]; end
      if (r_hold[m]) begin r_any[m] = 1'b1; r_sel[m] = r_hsel[m]; end
      else if (r_lock[m]) begin                              // finish the burst in progress first
        r_sel[m] = r_cur[m];
        r_any[m] = s_r_valid[r_cur[m]] && s_r_id[r_cur[m]][OIDW-1 -: MB] == MB'(m);
      end
      m_b_valid[m] = b_any[m]; m_b_id[m] = s_b_id[b_sel[m]][IDW-1:0]; m_b_resp[m] = s_b_resp[b_sel[m]];
      m_r_valid[m] = r_any[m]; m_r_id[m] = s_r_id[r_sel[m]][IDW-1:0]; m_r_data[m] = s_r_data[r_sel[m]];
      m_r_resp[m] = s_r_resp[r_sel[m]]; m_r_last[m] = s_r_last[r_sel[m]];
    end
    for (int s = 0; s < NS; s++) begin
      s_b_ready[s] = 1'b0; s_r_ready[s] = 1'b0;
      for (int m = 0; m < NM; m++) begin
        if (b_any[m] && b_sel[m] == SB'(s)) s_b_ready[s] = m_b_ready[m];
        if (r_any[m] && r_sel[m] == SB'(s)) s_r_ready[s] = m_r_ready[m];
      end
    end
  end

  // ---------------- state
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      rd_dst <= '0; wr_dst <= '0; rd_cnt <= '0; wr_cnt <= '0; wo_q <= '0; wo_n <= '0; wd_q <= '0; wd_n <= '0;
      aw_last <= '0; ar_last <= '0; b_last <= '0; r_last_s <= '0; r_cur <= '0; r_lock <= '0;
      aw_hold <= '0; ar_hold <= '0; aw_hsel <= '0; ar_hsel <= '0; b_hold <= '0; r_hold <= '0; b_hsel <= '0; r_hsel <= '0;
    end else begin
      logic [NM-1:0] w_pop_m;
      logic [NS-1:0] w_pop_s;
      w_pop_m = '0; w_pop_s = '0;
      for (int s = 0; s < NS; s++)
        if (s_w_valid[s] && s_w_ready[s] && s_w_last[s]) begin w_pop_s[s] = 1'b1; w_pop_m[wo_q[s][0]] = 1'b1; end
      // pops first (shift the FIFOs), then pushes at the new tail
      for (int s = 0; s < NS; s++) if (w_pop_s[s]) begin
        for (int i = 0; i < FD - 1; i++) wo_q[s][i] <= wo_q[s][i+1];
      end
      for (int m = 0; m < NM; m++) if (w_pop_m[m]) begin
        for (int i = 0; i < FD - 1; i++) wd_q[m][i] <= wd_q[m][i+1];
      end
      for (int s = 0; s < NS; s++) begin
        logic push;
        push = aw_any[s] && s_aw_ready[s];
        if (push) begin
          wo_q[s][int'(wo_n[s]) - (w_pop_s[s] ? 1 : 0)] <= aw_sel[s];
          aw_last[s] <= aw_sel[s];
        end
        wo_n[s] <= wo_n[s] + (FB+1)'(push) - (FB+1)'(w_pop_s[s]);
        if (ar_any[s] && s_ar_ready[s]) ar_last[s] <= ar_sel[s];
        aw_hold[s] <= aw_any[s] && !s_aw_ready[s]; aw_hsel[s] <= aw_sel[s];
        ar_hold[s] <= ar_any[s] && !s_ar_ready[s]; ar_hsel[s] <= ar_sel[s];
      end
      for (int m = 0; m < NM; m++) begin
        logic awp, arp, bp, rp;
        int dst;
        awp = m_aw_valid[m] && m_aw_ready[m]; arp = m_ar_valid[m] && m_ar_ready[m];
        bp  = m_b_valid[m] && m_b_ready[m];   rp  = m_r_valid[m] && m_r_ready[m] && m_r_last[m];
        dst = int'(dec(m_aw_addr[m]));
        if (awp) begin wd_q[m][int'(wd_n[m]) - (w_pop_m[m] ? 1 : 0)] <= SB'(dst); wr_dst[m] <= SB'(dst); end
        wd_n[m] <= wd_n[m] + (FB+1)'(awp) - (FB+1)'(w_pop_m[m]);
        if (arp) rd_dst[m] <= dec(m_ar_addr[m]);
        wr_cnt[m] <= wr_cnt[m] + 8'(awp) - 8'(bp);
        rd_cnt[m] <= rd_cnt[m] + 8'(arp) - 8'(rp);
        if (bp) b_last[m] <= b_sel[m];
        b_hold[m] <= b_any[m] && !m_b_ready[m]; b_hsel[m] <= b_sel[m];
        r_hold[m] <= r_any[m] && !m_r_ready[m]; r_hsel[m] <= r_sel[m];
        if (m_r_valid[m] && m_r_ready[m]) begin
          r_last_s[m] <= r_sel[m];
          r_cur[m] <= r_sel[m];
          r_lock[m] <= !m_r_last[m];
        end
      end
    end
endmodule
