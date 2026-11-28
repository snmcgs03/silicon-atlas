// mp_cluster.sv : N harts, each with a private coherent L1 (mp_l1), on one snooping bus (mp_bus).
// Volume 5. The harts are the reference core (rtl/mc/mc_core.sv) unchanged except for mhartid and the
// three multi-core signals (mem_lock, the reservation, resv_kill).
//
//     hart 0        hart 1   ...   hart N-1           mhartid = 0 .. N-1, all start at RESET_PC
//       |             |               |
//     L1 (MESI)     L1 (MESI)       L1 (MESI)          16-byte lines, write-back, snooping
//       |             |               |
//   ====+=============+===============+==== bus      one transaction per clock, round robin
//       |                         |
//     memory (line port)        devices (CLINT, UART, test exit) through the io_* port
module mp_cluster #(parameter int N = 2, parameter int SETS = 64,
                    parameter logic [31:0] RESET_PC = 32'h8000_0000) (
  input  logic          clk, rst_n,
  input  logic [7:0]    lat,                     // bus / memory latency in clocks (mp_bus)
  // memory
  output logic [31:0]   mem_raddr,
  input  logic [127:0]  mem_rdata,
  input  logic          mem_rerr,
  output logic          mem_we0, mem_we1,
  output logic [31:0]   mem_waddr0, mem_waddr1,
  output logic [127:0]  mem_wdata0, mem_wdata1,
  // devices
  output logic          io_req,
  output logic [31:0]   io_addr, io_wdata,
  output logic [3:0]    io_wstrb,
  input  logic [31:0]   io_rd,
  input  logic          io_err,
  output logic [31:0]   io_hart,                 // which hart made the IO access
  // per-hart interrupts and time
  input  logic [N-1:0]  mtip, msip, meip, seip,
  input  logic [63:0]   mtime,
  // per-hart retirement trace
  output logic [N-1:0]  retire,
  output logic [31:0]   retire_pc   [N],
  output logic [31:0]   retire_insn [N],
  // events: [hart][hit, miss, upgr, wb, inval, supply]; bus busy, cache-to-cache
  output logic [5:0]    ev [N],
  output logic          ev_busy, ev_c2c,
  // verification: every completed core access, and each cache's arrays
  output logic [N-1:0]  cm_valid, cm_write,
  output logic [31:0]   cm_addr [N], cm_wdata [N], cm_rdata [N],
  output logic [3:0]    cm_wstrb [N],
  output logic [N-1:0]  cm_atomic,                // ... is the data access of an LR, SC or AMO
  output logic [31:0]   cm_insn [N],             // the instruction (atomicity checker: which one)
  output logic [1:0]    d_st   [N][SETS],
  output logic [27:0]   d_line [N][SETS],
  output logic [127:0]  d_data [N][SETS]
);
  // core <-> L1
  logic [31:0]  c_addr [N], c_wdata [N], c_rdata [N], resv_addr [N];
  logic [3:0]   c_wstrb [N];
  logic [1:0]   c_boff [N];
  logic [N-1:0] c_read, c_ready, c_err, c_lock, c_atomic, resv_valid, resv_kill;
  // L1 <-> bus
  logic [N-1:0] b_req, b_lock, b_wb, b_gnt, s_valid, s_hit, s_dirty;
  logic [1:0]   b_cmd [N], s_cmd;
  logic [31:0]  b_addr [N], b_wb_addr [N], b_io_wdata [N], s_addr, io_rdata;
  logic [3:0]   b_io_wstrb [N];
  logic [127:0] b_wb_data [N], s_data [N], fill;
  logic         shared, err;

  logic [31:0] c_insn [N];
  for (genvar h = 0; h < N; h++) begin : hart
    mc_core #(.RESET_PC(RESET_PC), .HARTID(h)) core (
      .clk, .rst_n,
      .mem_addr(c_addr[h]), .mem_wdata(c_wdata[h]), .mem_wstrb(c_wstrb[h]), .mem_read(c_read[h]),
      .mem_rdata(c_rdata[h]), .mem_err(c_err[h]), .mem_ready(c_ready[h]),
      .mem_lock(c_lock[h]), .mem_atomic(c_atomic[h]), .mem_boff(c_boff[h]), .resv_valid_o(resv_valid[h]), .resv_addr_o(resv_addr[h]), .resv_kill(resv_kill[h]), .mem_fence(), .fence_ready(1'b1),
      .mtip(mtip[h]), .msip(msip[h]), .meip(meip[h]), .seip(seip[h]), .ssip_set(1'b0), .ssip_clr(1'b0),
      .mtime, .debug_req(1'b0), .debug_mode(), .insn(c_insn[h]), .retire(retire[h]), .retire_pc(retire_pc[h]), .retire_insn(retire_insn[h]));
    mp_l1 #(.SETS(SETS)) l1 (
      .clk, .rst_n,
      .c_addr(c_addr[h]), .c_wdata(c_wdata[h]), .c_read(c_read[h]), .c_wstrb(c_wstrb[h]), .c_lock(c_lock[h]), .c_boff(c_boff[h]),
      .c_resv_valid(resv_valid[h]), .c_resv_addr(resv_addr[h]),
      .c_rdata(c_rdata[h]), .c_ready(c_ready[h]), .c_err(c_err[h]), .resv_kill(resv_kill[h]),
      .b_req(b_req[h]), .b_lock(b_lock[h]), .b_cmd(b_cmd[h]), .b_addr(b_addr[h]), .b_wb(b_wb[h]),
      .b_wb_addr(b_wb_addr[h]), .b_wb_data(b_wb_data[h]), .b_io_wdata(b_io_wdata[h]), .b_io_wstrb(b_io_wstrb[h]),
      .b_gnt(b_gnt[h]), .b_noalloc(1'b0), .b_fill(fill), .b_shared(shared), .b_io_rdata(io_rdata), .b_err(err),
      .s_valid(s_valid[h]), .s_cmd, .s_addr, .s_hit(s_hit[h]), .s_dirty(s_dirty[h]), .s_data(s_data[h]),
      .ev_hit(ev[h][0]), .ev_miss(ev[h][1]), .ev_upgr(ev[h][2]), .ev_wb(ev[h][3]), .ev_inval(ev[h][4]),
      .ev_supply(ev[h][5]), .d_st(d_st[h]), .d_line(d_line[h]), .d_data(d_data[h]));
    assign cm_valid[h] = c_ready[h] && !c_err[h] && (c_read[h] || |c_wstrb[h]);
    assign cm_write[h] = |c_wstrb[h];
    assign cm_addr[h]  = c_addr[h];  assign cm_wdata[h] = c_wdata[h];
    assign cm_rdata[h] = c_rdata[h]; assign cm_wstrb[h] = c_wstrb[h];
    assign cm_insn[h]  = c_insn[h];
    assign cm_atomic[h] = c_atomic[h];
  end

  mp_bus #(.N(N)) bus (
    .clk, .rst_n, .lat,
    .m_req(b_req), .m_lock(b_lock), .m_cmd(b_cmd), .m_addr(b_addr), .m_wb(b_wb), .m_wb_addr(b_wb_addr),
    .m_wb_data(b_wb_data), .m_io_wdata(b_io_wdata), .m_io_wstrb(b_io_wstrb), .m_gnt(b_gnt),
    .fill, .shared, .io_rdata, .err,
    .s_valid, .s_cmd, .s_addr, .s_hit, .s_dirty, .s_data,
    .mem_raddr, .mem_rdata, .mem_rerr, .mem_we0, .mem_we1, .mem_waddr0, .mem_waddr1, .mem_wdata0, .mem_wdata1,
    .io_req, .io_addr, .io_wdata, .io_wstrb, .io_rd, .io_err, .ev_busy, .ev_c2c);

  always_comb begin
    io_hart = 32'd0;
    for (int h = 0; h < N; h++) if (b_gnt[h]) io_hart = h;
  end
endmodule
