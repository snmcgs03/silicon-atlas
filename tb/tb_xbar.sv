// tb_xbar.sv : soc_xbar, 2 managers x 2 subordinates, random traffic.
//   Managers: random reads and writes (bursts of 1-4 beats) to random lines; each manager owns the lines with
//   addr[4] == its index, so expected data is known. A line is not reused while a transaction on it is open.
//   Subordinates: memories that return read beats out of order across IDs (interleaved) and delay everything
//   randomly. AXI4 checkers watch all four ports. Prints XBAR ... passed/failed.
`timescale 1ns/1ps
module tb_xbar;
  localparam int NM = 2, NS = 2, IDW = 4, OIDW = 5, NT = 4000;    // NT transactions per manager
  logic clk = 0, rst_n = 0;
  always #5 clk = ~clk;
  logic [NM-1:0] m_aw_valid, m_aw_ready, m_w_valid, m_w_ready, m_w_last, m_b_valid, m_b_ready;
  logic [NM-1:0] m_ar_valid, m_ar_ready, m_r_valid, m_r_ready, m_r_last;
  logic [NM-1:0][IDW-1:0] m_aw_id, m_b_id, m_ar_id, m_r_id;
  logic [NM-1:0][31:0] m_aw_addr, m_ar_addr, m_w_data, m_r_data;
  logic [NM-1:0][7:0] m_aw_len, m_ar_len;
  logic [NM-1:0][3:0] m_w_strb;
  logic [NM-1:0][1:0] m_b_resp, m_r_resp;
  logic [NS-1:0] s_aw_valid, s_aw_ready, s_w_valid, s_w_ready, s_w_last, s_b_valid, s_b_ready;
  logic [NS-1:0] s_ar_valid, s_ar_ready, s_r_valid, s_r_ready, s_r_last;
  logic [NS-1:0][OIDW-1:0] s_aw_id, s_b_id, s_ar_id, s_r_id;
  logic [NS-1:0][31:0] s_aw_addr, s_ar_addr, s_w_data, s_r_data;
  logic [NS-1:0][7:0] s_aw_len, s_ar_len;
  logic [NS-1:0][3:0] s_w_strb;
  logic [NS-1:0][1:0] s_b_resp, s_r_resp;

  soc_xbar #(.NM(NM), .NS(NS), .IDW(IDW), .SEL_LSB(12)) dut (.*);

  for (genvar m = 0; m < NM; m++) begin : g_cm
    chk_axi4 #(.NAME($sformatf("xbar.m%0d", m)), .IDW(IDW)) c (
      .clk, .rst_n, .aw_valid(m_aw_valid[m]), .aw_ready(m_aw_ready[m]), .aw_id(m_aw_id[m]), .aw_addr(m_aw_addr[m]), .aw_len(m_aw_len[m]),
      .aw_size(3'd2), .aw_burst(2'd1), .w_valid(m_w_valid[m]), .w_ready(m_w_ready[m]), .w_data(m_w_data[m]), .w_strb(m_w_strb[m]),
      .w_last(m_w_last[m]), .b_valid(m_b_valid[m]), .b_ready(m_b_ready[m]), .b_id(m_b_id[m]), .b_resp(m_b_resp[m]),
      .ar_valid(m_ar_valid[m]), .ar_ready(m_ar_ready[m]), .ar_id(m_ar_id[m]), .ar_addr(m_ar_addr[m]), .ar_len(m_ar_len[m]),
      .ar_size(3'd2), .ar_burst(2'd1), .r_valid(m_r_valid[m]), .r_ready(m_r_ready[m]), .r_id(m_r_id[m]), .r_data(m_r_data[m]),
      .r_resp(m_r_resp[m]), .r_last(m_r_last[m]));
  end
  for (genvar s = 0; s < NS; s++) begin : g_cs
    chk_axi4 #(.NAME($sformatf("xbar.s%0d", s)), .IDW(OIDW)) c (
      .clk, .rst_n, .aw_valid(s_aw_valid[s]), .aw_ready(s_aw_ready[s]), .aw_id(s_aw_id[s]), .aw_addr(s_aw_addr[s]), .aw_len(s_aw_len[s]),
      .aw_size(3'd2), .aw_burst(2'd1), .w_valid(s_w_valid[s]), .w_ready(s_w_ready[s]), .w_data(s_w_data[s]), .w_strb(s_w_strb[s]),
      .w_last(s_w_last[s]), .b_valid(s_b_valid[s]), .b_ready(s_b_ready[s]), .b_id(s_b_id[s]), .b_resp(s_b_resp[s]),
      .ar_valid(s_ar_valid[s]), .ar_ready(s_ar_ready[s]), .ar_id(s_ar_id[s]), .ar_addr(s_ar_addr[s]), .ar_len(s_ar_len[s]),
      .ar_size(3'd2), .ar_burst(2'd1), .r_valid(s_r_valid[s]), .r_ready(s_r_ready[s]), .r_id(s_r_id[s]), .r_data(s_r_data[s]),
      .r_resp(s_r_resp[s]), .r_last(s_r_last[s]));
  end

  // ---------------------------------------------------------------- subordinate models
  logic [31:0] mem [bit [31:0]];
  int s_beats [NS], s_misroute = 0;
  typedef struct { int id; int addr; int left; int beat; int tag; } rq_t;
  int tagc [NS], ptag [NS];
  rq_t rq [NS][$];
  int awq_addr [NS][$], awq_id [NS][$], awq_len [NS][$], wbeat [NS], bq [NS][$];
  int pick [NS];
  bit r_hold [NS], b_hold [NS];
  for (genvar s = 0; s < NS; s++) begin : g_sub
    logic awr, arr, wr_, rv, rl, bv; logic [OIDW-1:0] rid, bid; logic [31:0] rdat; logic [1:0] rrsp, brsp;
    assign s_aw_ready[s] = awr; assign s_ar_ready[s] = arr; assign s_w_ready[s] = wr_;
    assign s_r_valid[s] = rv; assign s_r_last[s] = rl; assign s_r_id[s] = rid; assign s_r_data[s] = rdat; assign s_r_resp[s] = rrsp;
    assign s_b_valid[s] = bv; assign s_b_id[s] = bid; assign s_b_resp[s] = brsp;
    initial begin rv = 0; bv = 0; awr = 0; arr = 0; wr_ = 0; end
    always @(negedge clk) begin
      awr <= ($urandom % 4) != 0; arr <= ($urandom % 4) != 0; wr_ <= ($urandom % 3) != 0;
      // choose a read beat: among queued bursts, the oldest of each ID is eligible; pick one at random
      if (!r_hold[s]) pick[s] = -1;
      if (!r_hold[s] && rq[s].size() != 0 && ($urandom % 3) != 0) begin
        automatic int el [$];
        automatic bit older;
        el.delete();                                       // (explicit: some simulators keep block locals static)
        for (int i = 0; i < rq[s].size(); i++) begin
          older = 0;
          for (int j = 0; j < i; j++) if (rq[s][j].id == rq[s][i].id) older = 1;
          if (!older) el.push_back(i);
        end
        pick[s] = el[$urandom % el.size()]; ptag[s] = rq[s][pick[s]].tag;
      end
      if (r_hold[s]) ;                                       // keep the beat until it is accepted
      else if (pick[s] >= 0) begin
        automatic rq_t e = rq[s][pick[s]];
        rv <= 1'b1; rid <= OIDW'(e.id); rrsp <= 2'b00; rl <= e.left == 1;
        rdat <= mem.exists(e.addr + 4 * e.beat) ? mem[e.addr + 4 * e.beat] : 32'hDEAD_0000 ^ (e.addr + 4 * e.beat);
      end else rv <= 1'b0;
      if (b_hold[s]) ;
      else if (bq[s].size() != 0 && ($urandom % 2)) begin bv <= 1'b1; bid <= OIDW'(bq[s][0]); brsp <= 2'b00; end
      else bv <= 1'b0;
    end
    always @(posedge clk) if (rst_n) begin
      r_hold[s] = s_r_valid[s] && !s_r_ready[s];
      b_hold[s] = s_b_valid[s] && !s_b_ready[s];
      if (s_ar_valid[s] && s_ar_ready[s]) begin
        automatic rq_t e; e.tag = tagc[s]++; e.id = int'(s_ar_id[s]); e.addr = int'(s_ar_addr[s]); e.left = int'(s_ar_len[s]) + 1; e.beat = 0;
        if (int'(s_ar_addr[s][12]) != s) s_misroute++;
        rq[s].push_back(e);
      end
      if (s_r_valid[s] && s_r_ready[s]) begin
        automatic int k = -1;
        s_beats[s]++;
        for (int i = 0; i < rq[s].size(); i++) if (rq[s][i].tag == ptag[s]) k = i;   // the burst this beat came from
        rq[s][k].left--; rq[s][k].beat++;
        if (rq[s][k].left == 0) rq[s].delete(k);
      end
      if (s_aw_valid[s] && s_aw_ready[s]) begin
        awq_addr[s].push_back(int'(s_aw_addr[s])); awq_id[s].push_back(int'(s_aw_id[s])); awq_len[s].push_back(int'(s_aw_len[s]));
        if (int'(s_aw_addr[s][12]) != s) s_misroute++;
      end
      if (s_w_valid[s] && s_w_ready[s]) begin
        mem[awq_addr[s][0] + 4 * wbeat[s]] = s_w_data[s];
        if (s_w_last[s]) begin
          bq[s].push_back(awq_id[s][0]); void'(awq_addr[s].pop_front()); void'(awq_id[s].pop_front()); void'(awq_len[s].pop_front());
          wbeat[s] = 0;
        end else wbeat[s]++;
      end
      if (s_b_valid[s] && s_b_ready[s]) void'(bq[s].pop_front());
    end
  end

  // ---------------------------------------------------------------- manager models
  logic [31:0] shadow [bit [31:0]];
  int busy [bit [31:0]];                       // lines with an open transaction (per manager address space)
  int m_done_r [NM], m_done_w [NM], m_err [NM], m_issued [NM];
  int r_q_addr [NM][IDW+12][$];                // per manager per ID: expected read bursts (addr, len) in order
  int r_q_len [NM][IDW+12][$], r_beat [NM][16];
  int w_left [NM], w_addr_q [NM][$], w_len_q [NM][$], w_data_beat [NM], w_id_q [NM][16][$];
  for (genvar m = 0; m < NM; m++) begin : g_mgr
    logic [31:0] cur_addr; int cur_len, cur_id; bit cur_rd;
    always @(negedge clk) if (rst_n) begin
      m_b_ready[m] <= ($urandom % 4) != 0; m_r_ready[m] <= ($urandom % 4) != 0;
      // a new request when the port is idle
      if (!m_aw_valid[m] && !m_ar_valid[m] && m_issued[m] < NT && ($urandom % 3) == 0) begin
        automatic logic [31:0] a;
        a = {16'b0, 4'($urandom), 1'($urandom), 6'($urandom), 1'(m), 4'b0};   // bit 12 picks the subordinate
        if (!busy.exists(a)) begin
          cur_len = $urandom % 4; cur_id = $urandom % 4; cur_rd = $urandom % 2;
          busy[a] = 1; m_issued[m]++;
          if (cur_rd) begin m_ar_valid[m] <= 1'b1; m_ar_addr[m] <= a; m_ar_len[m] <= 8'(cur_len); m_ar_id[m] <= IDW'(cur_id); end
          else begin m_aw_valid[m] <= 1'b1; m_aw_addr[m] <= a; m_aw_len[m] <= 8'(cur_len); m_aw_id[m] <= IDW'(cur_id); end
        end
      end
      // W: send data for accepted AWs, in order, with random gaps
      if (m_w_valid[m]) ;                                     // hold until accepted (cleared at the edge)
      else if (w_addr_q[m].size() != 0 && ($urandom % 2)) begin
        automatic int a = w_addr_q[m][0];
        m_w_valid[m] <= 1'b1; m_w_data[m] <= 32'(a) ^ 32'($urandom) ^ (32'(w_data_beat[m]) << 24); m_w_strb[m] <= 4'hF;
        m_w_last[m] <= w_data_beat[m] == w_len_q[m][0];
      end
    end
    always @(posedge clk) if (rst_n) begin
      if (m_ar_valid[m] && m_ar_ready[m]) begin
        r_q_addr[m][m_ar_id[m]].push_back(int'(m_ar_addr[m])); r_q_len[m][m_ar_id[m]].push_back(int'(m_ar_len[m])); m_ar_valid[m] <= 1'b0;
      end
      if (m_aw_valid[m] && m_aw_ready[m]) begin
        w_addr_q[m].push_back(int'(m_aw_addr[m])); w_len_q[m].push_back(int'(m_aw_len[m])); w_id_q[m][m_aw_id[m]].push_back(int'(m_aw_addr[m]));
        m_aw_valid[m] <= 1'b0;
      end
      if (m_w_valid[m] && m_w_ready[m]) begin
        shadow[w_addr_q[m][0] + 4 * w_data_beat[m]] = m_w_data[m];
        if (m_w_last[m]) begin void'(w_addr_q[m].pop_front()); void'(w_len_q[m].pop_front()); w_data_beat[m] = 0; end
        else w_data_beat[m]++;
        m_w_valid[m] <= 1'b0;
      end
      if (m_b_valid[m] && m_b_ready[m]) begin
        if (w_id_q[m][m_b_id[m]].size() == 0) m_err[m]++;
        else begin busy.delete(w_id_q[m][m_b_id[m]][0]); void'(w_id_q[m][m_b_id[m]].pop_front()); m_done_w[m]++; end
      end
      if (m_r_valid[m] && m_r_ready[m]) begin
        automatic int id, a, exp;
        id = int'(m_r_id[m]);
        if (r_q_addr[m][id].size() == 0) m_err[m]++;
        else begin
          a = r_q_addr[m][id][0] + 4 * r_beat[m][id];
          exp = shadow.exists(a) ? int'(shadow[a]) : int'(32'hDEAD_0000 ^ 32'(a));
          if (int'(m_r_data[m]) != exp) m_err[m]++;
          if (m_r_last[m] != (r_beat[m][id] == r_q_len[m][id][0])) m_err[m]++;
          if (m_r_last[m]) begin busy.delete(r_q_addr[m][id][0]); void'(r_q_addr[m][id].pop_front()); void'(r_q_len[m][id].pop_front());
                                 r_beat[m][id] = 0; m_done_r[m]++; end
          else r_beat[m][id]++;
        end
      end
    end
  end

  initial begin
    longint cyc = 0;
    m_aw_valid <= '0; m_ar_valid <= '0; m_w_valid <= '0; m_b_ready <= '0; m_r_ready <= '0;
    repeat (3) @(posedge clk); rst_n = 1;
    while ((m_done_r[0] + m_done_w[0] < NT || m_done_r[1] + m_done_w[1] < NT) && cyc < 400000) begin @(posedge clk); cyc++; end
    repeat (5) @(posedge clk);
    begin
      int tot, err;
      tot = m_done_r[0] + m_done_w[0] + m_done_r[1] + m_done_w[1];
      err = m_err[0] + m_err[1] + s_misroute + (tot < 2 * NT ? 1 : 0);
      $display("XBAR %s: %0d transactions (%0d reads, %0d writes) in %0d clocks, %0d read beats at s0, %0d at s1, %0d errors",
               err == 0 ? "PASS" : "FAIL", tot, m_done_r[0] + m_done_r[1], m_done_w[0] + m_done_w[1], cyc, s_beats[0], s_beats[1], err);
    end
    $finish;
  end
endmodule
