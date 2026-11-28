// soc_sba.sv : the Debug Module's system bus access port, bridged into the SoC (Volume 6).
// The DM (PULP riscv-dbg, dm_sba) issues one request at a time: req/we/addr/be/wdata with a grant, then waits
// for r_valid (also after writes) with r_err. RAM addresses go to the L2's coherent port (through
// soc_coh_mux, shared with the DMA engine): a debugger's memory read sees the latest value even when it is
// dirty in a hart's L1, and a write invalidates every cached copy. Every other address goes out as one
// AXI4-Lite transaction on the device fabric (port 2 of soc_apb): the debugger can read UART or PLIC
// registers. The address is made word-aligned; the DM has already placed sub-word data in its byte lanes.
module soc_sba #(parameter logic [31:0] RAM_BASE = 32'h8000_0000, parameter logic [31:0] RAM_SIZE = 32'h0010_0000) (
  input  logic        clk, rst_n,
  // from the Debug Module
  input  logic        m_req, m_we,
  input  logic [31:0] m_addr, m_wdata,
  input  logic [3:0]  m_be,
  output logic        m_gnt, m_r_valid, m_r_err,
  output logic [31:0] m_r_rdata,
  // coherent RAM port (to soc_coh_mux)
  output logic        c_req, c_we,
  output logic [31:0] c_addr, c_wdata,
  output logic [3:0]  c_wstrb,
  input  logic        c_ack, c_err,
  input  logic [31:0] c_rdata,
  // AXI4-Lite master to the device fabric
  output logic        aw_valid, w_valid, b_ready, ar_valid, r_ready,
  input  logic        aw_ready, w_ready, b_valid, ar_ready, r_valid,
  output logic [31:0] aw_addr, ar_addr, w_data,
  output logic [3:0]  w_strb,
  input  logic [1:0]  b_resp, r_resp,
  input  logic [31:0] r_data
);
  typedef enum logic [2:0] {S_IDLE, S_COH, S_AW, S_B, S_AR, S_R, S_DONE} st_t;
  st_t st;
  logic        we_q, aw_done, w_done;
  logic [31:0] a_q, wd_q;
  logic [3:0]  be_q;
  wire in_ram = m_addr >= RAM_BASE && (m_addr - RAM_BASE) < RAM_SIZE;
  assign m_gnt = st == S_IDLE && m_req;
  // coherent port: request held until acknowledged
  assign c_req = st == S_COH; assign c_we = we_q; assign c_addr = a_q; assign c_wdata = wd_q; assign c_wstrb = be_q;
  // AXI4-Lite: AW and W together, then B; or AR, then R
  assign aw_valid = st == S_AW && !aw_done; assign w_valid = st == S_AW && !w_done;
  assign aw_addr = a_q; assign w_data = wd_q; assign w_strb = be_q;
  assign b_ready = st == S_B;
  assign ar_valid = st == S_AR; assign ar_addr = a_q;
  assign r_ready = st == S_R;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin st <= S_IDLE; we_q <= 1'b0; a_q <= '0; wd_q <= '0; be_q <= '0; aw_done <= 1'b0; w_done <= 1'b0;
                      m_r_valid <= 1'b0; m_r_err <= 1'b0; m_r_rdata <= '0; end
    else begin
      m_r_valid <= 1'b0;
      unique case (st)
        S_IDLE: if (m_req) begin
          we_q <= m_we; a_q <= {m_addr[31:2], 2'b00}; wd_q <= m_wdata; be_q <= m_we ? m_be : 4'b0;
          aw_done <= 1'b0; w_done <= 1'b0;
          st <= in_ram ? S_COH : m_we ? S_AW : S_AR;
        end
        S_COH: if (c_ack) begin m_r_valid <= 1'b1; m_r_err <= c_err; m_r_rdata <= c_rdata; st <= S_IDLE; end
        S_AW: begin
          if (aw_valid && aw_ready) aw_done <= 1'b1;
          if (w_valid && w_ready) w_done <= 1'b1;
          if ((aw_done || (aw_valid && aw_ready)) && (w_done || (w_valid && w_ready))) st <= S_B;
        end
        S_B: if (b_valid) begin m_r_valid <= 1'b1; m_r_err <= b_resp != 2'b00; m_r_rdata <= '0; st <= S_IDLE; end
        S_AR: if (ar_ready) st <= S_R;
        S_R: if (r_valid) begin m_r_valid <= 1'b1; m_r_err <= r_resp != 2'b00; m_r_rdata <= r_data; st <= S_IDLE; end
        default: st <= S_IDLE;
      endcase
    end
endmodule
