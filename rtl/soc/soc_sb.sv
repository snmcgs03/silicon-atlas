// soc_sb.sv : store buffer between one hart and its L1 (Volume 6).
//
// A store to cacheable RAM retires into this FIFO in one clock and becomes visible to other harts later,
// when it drains into the L1 (which gets write permission through the coherence protocol). Loads that do
// not touch a buffered word go straight to the L1 and so can complete before older stores are visible:
// store->load reordering, the one relaxation of TSO, now observable with the SB litmus test.
//
//   access                                   what the store buffer does
//   store to RAM                             enqueue (wait only if full); the core goes on at once
//   load, no buffered byte of its word       pass to the L1
//   load, every byte of its word buffered    forward from the buffer (youngest entry wins per byte)
//   load, some bytes buffered                wait until the buffer has drained those entries
//   LR, SC, AMO, device access, any access   drain first, then pass to the L1
//     outside RAM
//   FENCE / SYSTEM instruction in EXEC       fence_ready only when the buffer is empty
//
// Stores drain in program order (FIFO), loads are in order: the hart is TSO, which RVWMO allows.
// Draining shares the L1 port with the core and is lazy, as in real store buffers that drain in the
// background: the buffer drains when it is full, when the core needs it empty (fence, atomic, device
// access, a load that partly overlaps a buffered store), or when its oldest entry has waited DRAIN_AGE
// clocks. The age limit is the forward-progress guarantee: every store becomes visible in bounded time,
// even if the hart only spins fetching instructions. (A first version drained at the first free clock: the
// buffer never let a later load overtake, and the SB litmus test showed no relaxed outcome.)
module soc_sb #(parameter int DEPTH = 4, parameter int DRAIN_AGE = 16,
                parameter logic [31:0] RAM_BASE = 32'h8000_0000, parameter logic [31:0] RAM_SIZE = 32'h0010_0000) (
  input  logic        clk, rst_n,
  // core side
  input  logic [31:0] c_addr, c_wdata,
  input  logic        c_read,
  input  logic [3:0]  c_wstrb,
  input  logic        c_lock, c_atomic, c_fence,
  output logic [31:0] c_rdata,
  output logic        c_ready, c_err,
  output logic        fence_ready,
  // L1 side
  output logic [31:0] m_addr, m_wdata,
  output logic        m_read,
  output logic [3:0]  m_wstrb,
  output logic        m_lock, m_atomic,
  input  logic [31:0] m_rdata,
  input  logic        m_ready, m_err,
  // statistics
  output logic        ev_fwd, ev_full, ev_drain
);
  localparam int PW = $clog2(DEPTH);
  logic [29:0] e_word [DEPTH];
  logic [31:0] e_data [DEPTH];
  logic [3:0]  e_strb [DEPTH];
  logic [PW-1:0] head, tail;
  logic [PW:0]   count;
  logic [7:0]    age;              // clocks the oldest entry has waited

  wire req     = c_read || |c_wstrb;
  wire in_ram  = c_addr >= RAM_BASE && (c_addr - RAM_BASE) < RAM_SIZE;
  wire special = c_atomic || c_lock || !in_ram;          // must see an empty buffer
  wire store   = |c_wstrb && !special;
  wire load    = c_read && !special;
  wire empty   = count == 0;
  wire full    = count == DEPTH;

  // byte-wise forwarding: oldest to youngest, a later entry overrides
  logic [31:0] fwd;
  logic [3:0]  cov;
  always_comb begin
    fwd = '0; cov = '0;
    for (int k = 0; k < DEPTH; k++) begin
      automatic logic [PW-1:0] i = head + PW'(k);
      if (k < int'(count) && e_word[i] == c_addr[31:2])
        for (int b = 0; b < 4; b++) if (e_strb[i][b]) begin fwd[8*b +: 8] = e_data[i][8*b +: 8]; cov[b] = 1'b1; end
    end
  end

  // what the core wants this clock
  wire core_fwd  = load && cov == 4'b1111;                         // answered by the buffer
  wire core_pass = req && ((load && cov == 4'b0000) || (special && empty));   // needs the L1 port
  // The choice is sticky: an access presented to the L1 stays presented until it completes, because the
  // L2 may be working on it for many clocks (a miss to DRAM) and must not see it change underneath.
  logic hold_drain, hold_core;
  wire core_blocked = (req && special && !empty) || c_fence || (load && cov != 4'b0000 && cov != 4'b1111) || (store && full);
  wire urgent       = full || age >= 8'(DRAIN_AGE) || core_blocked;
  wire drain_sel = !empty && (hold_drain || (!hold_core && urgent));
  wire core_sel  = core_pass && !drain_sel;

  always_comb begin
    m_addr = c_addr; m_wdata = c_wdata; m_wstrb = c_wstrb; m_read = c_read; m_lock = c_lock; m_atomic = c_atomic;
    c_rdata = m_rdata; c_ready = 1'b0; c_err = 1'b0;
    if (drain_sel) begin
      m_addr = {e_word[head], 2'b00}; m_wdata = e_data[head]; m_wstrb = e_strb[head];
      m_read = 1'b0; m_lock = 1'b0; m_atomic = 1'b0;
    end else if (!core_sel) begin
      m_read = 1'b0; m_wstrb = '0; m_lock = 1'b0; m_atomic = 1'b0;   // nothing for the L1
    end
    if (core_fwd)                      begin c_ready = 1'b1; c_rdata = fwd; end
    else if (store)                    c_ready = !full;
    else if (core_sel)                 begin c_ready = m_ready; c_err = m_err; end
  end
  assign fence_ready = empty;

  wire enq = store && !full;
  wire deq = drain_sel && m_ready;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin head <= '0; tail <= '0; count <= '0; age <= '0; hold_drain <= 1'b0; hold_core <= 1'b0; end
    else begin
      if (enq) begin e_word[tail] <= c_addr[31:2]; e_data[tail] <= c_wdata; e_strb[tail] <= c_wstrb; tail <= tail + 1'b1; end
      if (deq) head <= head + 1'b1;
      count <= count + (enq ? 1 : 0) - (deq ? 1 : 0);
      hold_drain <= drain_sel && !m_ready;
      hold_core  <= core_sel && !m_ready;
      if (deq || empty) age <= '0; else if (age != 8'hFF) age <= age + 8'd1;
`ifndef SYNTHESIS
      if (deq && m_err) $display("SB: buffered store to %08x faulted after retirement", {e_word[head], 2'b00});
`endif
    end

  assign ev_fwd = core_fwd; assign ev_full = store && full; assign ev_drain = deq;
endmodule
