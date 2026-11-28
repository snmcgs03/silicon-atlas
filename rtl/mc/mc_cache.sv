// mc_cache.sv : a unified cache between the multi-cycle core and a slow memory (Volume 4).
// Lines of 16 bytes, SETS sets, WAYS = 1 (direct-mapped) or 2 (two-way, LRU).
// Reads that hit answer in the same clock. Reads that miss fetch the four words of the line
// from memory one after another, then hit. Writes go straight through to memory
// (write-through, no write-allocate), updating the line too if it is present.
// Addresses below 0x8000_0000 (the devices) are never cached.
module mc_cache #(parameter int SETS = 64, parameter int WAYS = 1) (
  input  logic        clk, rst_n,
  // core side
  input  logic [31:0] c_addr, c_wdata,
  input  logic        c_read,
  input  logic [3:0]  c_wstrb,
  output logic [31:0] c_rdata,
  output logic        c_ready, c_err,
  // memory side
  output logic [31:0] m_addr, m_wdata,
  output logic        m_read,
  output logic [3:0]  m_wstrb,
  input  logic [31:0] m_rdata,
  input  logic        m_ready, m_err,
  // statistics
  output logic        ev_fill                    // a line fill completed (one miss)
);
  localparam int IB = $clog2(SETS);
  localparam int TB = 32 - IB - 4;               // tag bits

  logic [31:0]   data  [2 * SETS * 4];             // index {way, set, word}
  logic [TB-1:0] tag   [2 * SETS];                 // index {way, set}
  logic          valid [2 * SETS];
  logic          lru   [SETS];                   // 2-way: the way to replace next

  wire [IB-1:0] idx  = c_addr[IB+3:4];
  wire [TB-1:0] ctag = c_addr[31:IB+4];
  wire [1:0]    wrd  = c_addr[3:2];
  wire          cacheable = c_addr[31];

  logic hit0, hit1, hit;
  always_comb begin
    hit0 = valid[{1'b0, idx}] && tag[{1'b0, idx}] == ctag;
    hit1 = (WAYS == 2) && valid[{1'b1, idx}] && tag[{1'b1, idx}] == ctag;
    hit  = hit0 || hit1;
  end
  wire       hway   = hit1;                       // which way hit
  wire       victim = (WAYS == 2) ? lru[idx] : 1'b0;

  logic       filling;
  logic [1:0] cnt;

  always_comb begin
    // default: uncached pass-through
    m_addr = c_addr; m_wdata = c_wdata; m_read = c_read; m_wstrb = c_wstrb;
    c_rdata = m_rdata; c_ready = m_ready; c_err = m_err;
    if (cacheable) begin
      c_err = 1'b0;
      if (|c_wstrb) begin                         // write-through
        m_read = 1'b0;
      end else if (c_read) begin
        m_wstrb = 4'b0;
        if (hit && !filling) begin                // hit: no memory access at all
          m_read = 1'b0; c_ready = 1'b1;
          c_rdata = data[{hway, idx, wrd}];
        end else begin                            // miss: fetch the line, word by word
          m_read = 1'b1; m_addr = {c_addr[31:4], cnt, 2'b00}; c_ready = 1'b0;
        end
      end else begin
        m_read = 1'b0; m_wstrb = 4'b0; c_ready = 1'b1;
      end
    end
  end

  // Control state (with reset) ...
  wire do_fill  = cacheable && c_read && !(|c_wstrb) && !(hit && !filling);
  wire fill_wr  = do_fill && m_ready;
  wire last     = fill_wr && cnt == 2'd3;
  wire wr_hit   = cacheable && |c_wstrb && m_ready && hit;
  wire [IB:0] vline = {victim, idx};              // line written by a fill
  wire [IB:0] hline = {hway, idx};                // line that hit
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      filling <= 1'b0; cnt <= 2'd0; ev_fill <= 1'b0;
      for (int i = 0; i < 2 * SETS; i++) valid[i] <= 1'b0;
      for (int i = 0; i < SETS; i++) lru[i] <= 1'b0;
    end else begin
      ev_fill <= last;
      if (do_fill) filling <= !last;
      if (fill_wr) cnt <= cnt + 2'd1;
      if (last) valid[vline] <= 1'b1;
      if (WAYS == 2) begin
        if (last) lru[idx] <= !victim;                       // the other way is now older
        else if (wr_hit || (cacheable && c_read && hit && !filling)) lru[idx] <= !hway;
      end
    end
  end
  // ... and the arrays (no reset: they map onto RAM blocks).
  always_ff @(posedge clk) begin
    if (fill_wr) data[{vline, cnt}] <= m_rdata;
    if (last)    tag[vline] <= ctag;
    if (wr_hit)
      for (int b = 0; b < 4; b++)                     // keep the cached copy up to date
        if (c_wstrb[b]) data[{hline, wrd}][8*b +: 8] <= c_wdata[8*b +: 8];
  end
endmodule
