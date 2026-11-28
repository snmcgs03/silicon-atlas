// bus_checkers.sv : protocol checkers for the SoC's buses (Volume 6). Pure monitors: no outputs.
// A violation prints "CHECK FAILED cycle n: <bus>: <rule>" and ends the run, like the coherence checkers.
//
//   chk_chan  one VALID/READY channel (AMBA AXI rules A3.2.1 / A3.2.2):
//               C1 VALID is low during reset and is never X/Z
//               C2 once VALID is high it stays high until the handshake (no withdrawal)
//               C3 the payload is stable while VALID is high and READY is low
//   chk_axi4  a whole AXI4 master/slave port: five chk_chan plus
//               A1 a burst never crosses a 4 KiB boundary              A2 ARSIZE/AWSIZE <= the bus width
//               A3 only INCR bursts here (the L2 issues no others)     A4 WLAST exactly on beat AWLEN+1
//               A5 RLAST exactly on beat ARLEN+1 (per ID)              A6 no R beat without an accepted AR of its ID
//               A7 no B without an accepted AW and a completed W burst
//   chk_axil  an AXI4-Lite port: five chk_chan plus L1 no R without AR, L2 no B without AW and W
//   chk_apb   an APB4 bus (AMBA APB 4.1):
//               P1 PSEL is one-hot or zero                 P2 PENABLE rises only in the clock after a setup phase
//               P3 PADDR/PWRITE/PWDATA/PSTRB/PSEL stable from setup to the end of access
//               P4 PENABLE without PSEL is illegal         P5 PSTRB is 0 on reads
// Counting outstanding transactions with the IDs ignored is exact here: the masters issue one at a time.

module chk_chan #(parameter string NAME = "", parameter int W = 32) (
  input logic clk, rst_n, valid, ready, input logic [W-1:0] payload);
  logic         pv, pr; logic [W-1:0] pp; longint cyc = 0;
  always @(posedge clk) begin
    cyc++;
    if (!rst_n) begin
      if (valid === 1'b1) begin $display("CHECK FAILED cycle %0d: %s: VALID high during reset (C1)", cyc, NAME); $finish; end
      pv <= 1'b0; pr <= 1'b0;
    end else begin
      if ($isunknown(valid)) begin $display("CHECK FAILED cycle %0d: %s: VALID is X (C1)", cyc, NAME); $finish; end
      if (pv && !pr && !valid) begin $display("CHECK FAILED cycle %0d: %s: VALID withdrawn before READY (C2)", cyc, NAME); $finish; end
      if (pv && !pr && valid && payload !== pp)
        begin $display("CHECK FAILED cycle %0d: %s: payload changed while waiting for READY (C3): %h -> %h", cyc, NAME, pp, payload); $finish; end
      pv <= valid; pr <= ready; pp <= payload;
    end
  end
endmodule

module chk_axi4 #(parameter string NAME = "", parameter int DW = 32, parameter int IDW = 4) (
  input logic        clk, rst_n,
  input logic        aw_valid, aw_ready, input logic [IDW-1:0] aw_id, input logic [31:0] aw_addr, input logic [7:0] aw_len,
  input logic [2:0]  aw_size, input logic [1:0] aw_burst,
  input logic        w_valid, w_ready, input logic [DW-1:0] w_data, input logic [DW/8-1:0] w_strb, input logic w_last,
  input logic        b_valid, b_ready, input logic [IDW-1:0] b_id, input logic [1:0] b_resp,
  input logic        ar_valid, ar_ready, input logic [IDW-1:0] ar_id, input logic [31:0] ar_addr, input logic [7:0] ar_len,
  input logic [2:0]  ar_size, input logic [1:0] ar_burst,
  input logic        r_valid, r_ready, input logic [IDW-1:0] r_id, input logic [DW-1:0] r_data, input logic [1:0] r_resp, input logic r_last);
  chk_chan #({NAME, ".AW"}, IDW+32+8+3+2)  caw (clk, rst_n, aw_valid, aw_ready, {aw_id, aw_addr, aw_len, aw_size, aw_burst});
  chk_chan #({NAME, ".W"},  DW+DW/8+1)     cw  (clk, rst_n, w_valid,  w_ready,  {w_data, w_strb, w_last});
  chk_chan #({NAME, ".B"},  IDW+2)         cb  (clk, rst_n, b_valid,  b_ready,  {b_id, b_resp});
  chk_chan #({NAME, ".AR"}, IDW+32+8+3+2)  car (clk, rst_n, ar_valid, ar_ready, {ar_id, ar_addr, ar_len, ar_size, ar_burst});
  chk_chan #({NAME, ".R"},  IDW+DW+2+1)    cr  (clk, rst_n, r_valid,  r_ready,  {r_id, r_data, r_resp, r_last});

  // AXI4 ordering model (A5.2): transactions with the same ID complete in order; different IDs in any order,
  // and read data of different IDs may interleave beat by beat. Write data is not interleaved (AXI4).
  localparam int MAXSZ = $clog2(DW / 8);
  localparam int NID = 1 << IDW;
  int ar_q [NID][$];                      // per ID: burst lengths of accepted, unfinished reads
  int r_beat [NID];
  int aw_q [$], awid_q [$];               // accepted writes in order: length and ID
  int w_beat = 0, w_done = 0;             // W bursts completed and waiting for B
  int bpend [NID];                        // per ID: writes whose W is complete, waiting for B
  longint cyc = 0, n_bursts = 0, n_reorder = 0;
  int last_rid = -1;
  bit failed = 0;
  task automatic bad(string r); failed = 1; $display("CHECK FAILED cycle %0d: %s: %s", cyc, NAME, r); $finish; endtask
  function automatic bit cross4k(logic [31:0] a, logic [7:0] len, logic [2:0] sz);
    longint last = longint'(a) + ((longint'(len) + 1) << sz) - 1;
    return (a >> 12) != (last >> 12);
  endfunction
  always @(posedge clk) begin
    cyc++;
    if (!rst_n) begin
      for (int i = 0; i < NID; i++) begin ar_q[i].delete(); r_beat[i] = 0; bpend[i] = 0; end
      aw_q.delete(); awid_q.delete(); w_beat = 0; w_done = 0;
    end else begin
      if (aw_valid && aw_ready) begin
        if (cross4k(aw_addr, aw_len, aw_size)) bad("write burst crosses a 4 KiB boundary (A1)");
        if (aw_size > 3'(MAXSZ)) bad("AWSIZE wider than the bus (A2)");
        if (aw_burst != 2'b01) bad("AWBURST is not INCR (A3)");
        aw_q.push_back(int'(aw_len)); awid_q.push_back(int'(aw_id)); n_bursts++;
      end
      if (ar_valid && ar_ready) begin
        if (cross4k(ar_addr, ar_len, ar_size)) bad("read burst crosses a 4 KiB boundary (A1)");
        if (ar_size > 3'(MAXSZ)) bad("ARSIZE wider than the bus (A2)");
        if (ar_burst != 2'b01) bad("ARBURST is not INCR (A3)");
        ar_q[ar_id].push_back(int'(ar_len)); n_bursts++;
      end
      if (w_valid && w_ready) begin
        if (aw_q.size() > w_done) begin
          automatic int len = aw_q[w_done];
          if (w_last != (w_beat == len)) bad($sformatf("WLAST on beat %0d of a %0d-beat burst (A4)", w_beat + 1, len + 1));
        end
        if (w_last) begin
          w_beat = 0;
          if (aw_q.size() > w_done) bpend[awid_q[w_done]]++;
          w_done++;
        end else w_beat++;
      end
      if (r_valid && r_ready) begin
        automatic int id = int'(r_id);
        if (ar_q[id].size() == 0) bad($sformatf("R beat with ID %0d and no outstanding AR of that ID (A6)", id));
        else begin
          if (r_last != (r_beat[id] == ar_q[id][0]))
            bad($sformatf("RLAST on beat %0d of a %0d-beat burst, ID %0d (A5)", r_beat[id] + 1, ar_q[id][0] + 1, id));
          if (last_rid >= 0 && last_rid != id && r_beat[last_rid] != 0) n_reorder++;   // interleaved
          last_rid = id;
          if (r_last) begin r_beat[id] = 0; void'(ar_q[id].pop_front()); end else r_beat[id]++;
        end
      end
      if (b_valid && b_ready) begin
        automatic int id = int'(b_id);
        if (bpend[id] == 0) bad($sformatf("B with ID %0d before its AW and whole W burst (A7)", id));
        else begin
          bpend[id]--;
          // remove the oldest write of this ID from the in-order lists
          for (int k = 0; k < aw_q.size(); k++) if (awid_q[k] == id) begin aw_q.delete(k); awid_q.delete(k); w_done--; break; end
        end
      end
    end
  end
  final if (!failed) $display("BUSCHECK %s: %0d bursts, %0d interleaved read beats, AXI4 rules held (IDs, per-ID order)", NAME, n_bursts, n_reorder);
endmodule

module chk_axil #(parameter string NAME = "") (
  input logic        clk, rst_n,
  input logic        aw_valid, aw_ready, input logic [31:0] aw_addr,
  input logic        w_valid, w_ready, input logic [31:0] w_data, input logic [3:0] w_strb,
  input logic        b_valid, b_ready, input logic [1:0] b_resp,
  input logic        ar_valid, ar_ready, input logic [31:0] ar_addr,
  input logic        r_valid, r_ready, input logic [31:0] r_data, input logic [1:0] r_resp);
  chk_chan #({NAME, ".AW"}, 32) caw (clk, rst_n, aw_valid, aw_ready, aw_addr);
  chk_chan #({NAME, ".W"},  36) cw  (clk, rst_n, w_valid,  w_ready,  {w_data, w_strb});
  chk_chan #({NAME, ".B"},  2)  cb  (clk, rst_n, b_valid,  b_ready,  b_resp);
  chk_chan #({NAME, ".AR"}, 32) car (clk, rst_n, ar_valid, ar_ready, ar_addr);
  chk_chan #({NAME, ".R"},  34) cr  (clk, rst_n, r_valid,  r_ready,  {r_data, r_resp});
  int naw = 0, nw = 0, nar = 0; longint cyc = 0, n_tx = 0;
  bit failed = 0;
  task automatic bad(string r); failed = 1; $display("CHECK FAILED cycle %0d: %s: %s", cyc, NAME, r); $finish; endtask
  always @(posedge clk) begin
    cyc++;
    if (!rst_n) begin naw = 0; nw = 0; nar = 0; end
    else begin
      if (aw_valid && aw_ready) naw++;
      if (w_valid && w_ready) nw++;
      if (ar_valid && ar_ready) nar++;
      if (r_valid && r_ready) begin if (nar == 0) bad("R with no outstanding AR (L1)"); else begin nar--; n_tx++; end end
      if (b_valid && b_ready) begin if (naw == 0 || nw == 0) bad("B before its AW and W (L2)"); else begin naw--; nw--; n_tx++; end end
    end
  end
  final if (!failed) $display("BUSCHECK %s: %0d transactions, AXI4-Lite rules held", NAME, n_tx);
endmodule

module chk_apb #(parameter string NAME = "", parameter int NS = 8) (
  input logic clk, rst_n, input logic [NS-1:0] psel, input logic penable, pwrite,
  input logic [31:0] paddr, pwdata, input logic [3:0] pstrb, input logic [NS-1:0] pready);
  logic [NS-1:0] s_sel; logic s_wr; logic [31:0] s_addr, s_wd; logic [3:0] s_st; logic was_setup, in_acc;
  longint cyc = 0, n_tx = 0;
  bit failed = 0;
  task automatic bad(string r); failed = 1; $display("CHECK FAILED cycle %0d: %s: %s", cyc, NAME, r); $finish; endtask
  always @(posedge clk) begin
    cyc++;
    if (!rst_n) begin was_setup <= 1'b0; in_acc <= 1'b0; end
    else begin
      if ($isunknown({psel, penable})) bad("PSEL/PENABLE is X");
      if (!$onehot0(psel)) bad("more than one PSEL (P1)");
      if (penable && psel == '0) bad("PENABLE without PSEL (P4)");
      if (|psel && !pwrite && pstrb != 4'b0) bad("PSTRB not zero on a read (P5)");
      if (penable && !was_setup && !in_acc) bad("PENABLE without a setup phase (P2)");
      if (penable && (was_setup || in_acc) && (psel != s_sel || pwrite != s_wr || paddr != s_addr ||
                      (pwrite && (pwdata != s_wd || pstrb != s_st))))
        bad("address/control/data changed between setup and the end of access (P3)");
      // phase tracking
      if (|psel && !penable) begin
        was_setup <= 1'b1; in_acc <= 1'b0; s_sel <= psel; s_wr <= pwrite; s_addr <= paddr; s_wd <= pwdata; s_st <= pstrb;
      end else if (|psel && penable) begin
        was_setup <= 1'b0;
        if (|(psel & pready)) begin in_acc <= 1'b0; n_tx++; end else in_acc <= 1'b1;
      end else begin was_setup <= 1'b0; in_acc <= 1'b0; end
    end
  end
  final if (!failed) $display("BUSCHECK %s: %0d transfers, APB rules held", NAME, n_tx);
endmodule
