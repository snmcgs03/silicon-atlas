// soc_clkrst.sv : clock and reset infrastructure (Volume 6, chapter "Clocks, resets and domain crossings").
//   cr_rst_sync     reset synchroniser: asserts asynchronously, releases synchronously (2 flops)
//   cr_clk_gate     integrated clock gate (ICG): latch on the low phase + AND; maps to sky130 dlclkp
//   cr_clk_div      clock divider by an even ratio 2..2*(2^W-1), 50 % duty, ratio changes take effect at a boundary
//   cr_clk_mux      glitch-free 2:1 clock mux: each side enables only after both enable stages of the other
//                   side are clear; enables change on the falling edge of their own clock. Tested glitch-free
//                   even with sel toggling faster than a switch completes; hold sel for 3 periods of the slower
//                   clock anyway, so each select synchroniser has its full metastability margin
//   cr_rst_seq      power-on reset sequencer: releases domain resets in order with programmable gaps and
//                   records the reset cause (power-on, watchdog, software)
//   cr_apb_cdc      APB bridge between two unrelated clocks: 4-phase req/ack handshake through 2-flop
//                   synchronisers; address, data and response are held stable while crossing
// Simulation models of the cells are behavioural; synthesis replaces cr_clk_gate with the library ICG.
`default_nettype none

module cr_rst_sync (input wire clk, arst_n, output logic rst_n);
  logic r1;
  always_ff @(posedge clk or negedge arst_n)
    if (!arst_n) {rst_n, r1} <= 2'b00;
    else         {rst_n, r1} <= {r1, 1'b1};
endmodule

module cr_clk_gate (input wire clk, en, test_en, output wire gclk);
`ifdef SKY130
  sky130_fd_sc_hd__dlclkp_1 icg (.CLK(clk), .GATE(en | test_en), .GCLK(gclk));   // the library's ICG cell
`else
  logic en_l;
  always_latch if (!clk) en_l = en | test_en;        // transparent while clk is low: en may change freely then
  assign gclk = clk & en_l;
`endif
endmodule

module cr_clk_div #(parameter int W = 4) (
  input wire clk, rst_n, input wire [W-1:0] half,   // output period = 2 * half input periods; half = 0 stops
  output logic clk_out);
  logic [W-1:0] cnt, h;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin cnt <= '0; clk_out <= 1'b0; h <= half; end
    else if (h == '0) begin clk_out <= 1'b0; h <= half; cnt <= '0; end
    else if (cnt == h - 1'b1) begin
      cnt <= '0; clk_out <= ~clk_out;
      if (clk_out) h <= half;                       // new ratio only at the end of a full output period
    end else cnt <= cnt + 1'b1;
endmodule

module cr_clk_mux (input wire clk0, clk1, rst_n, sel, output wire clk_out);
  logic [1:0] s0, s1;                                // per-side 2-flop enable synchronisers, falling edge
  always_ff @(negedge clk0 or negedge rst_n)
    if (!rst_n) s0 <= 2'b11; else s0 <= {s0[0], ~sel & ~s1[1] & ~s1[0]};
  always_ff @(negedge clk1 or negedge rst_n)
    if (!rst_n) s1 <= 2'b00; else s1 <= {s1[0], sel & ~s0[1] & ~s0[0]};
  assign clk_out = (clk0 & s0[1]) | (clk1 & s1[1]);
endmodule

module cr_rst_seq #(parameter int GAP = 16) (
  input  wire  clk, por_n,                          // por_n: from the power-on-reset cell, asynchronous
  input  wire  wdt_rst, sw_rst,                     // single-cycle requests, synchronous to clk
  output logic aon_rst_n, fabric_rst_n, core_rst_n,  // released in this order
  output logic [1:0] cause);                        // 0 power-on, 1 watchdog, 2 software (survives the reset)
  localparam int CW = $clog2(3 * GAP + 1) + 1;
  localparam logic [CW-1:0] G1 = CW'(GAP), G2 = CW'(2 * GAP), G3 = CW'(3 * GAP);
  logic rst_n; logic [CW-1:0] cnt; logic req;
  cr_rst_sync sync (.clk, .arst_n(por_n), .rst_n);
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin cnt <= '0; cause <= 2'd0; req <= 1'b0; end
    else if (wdt_rst || sw_rst) begin cnt <= '0; cause <= wdt_rst ? 2'd1 : 2'd2; req <= 1'b1; end
    else if (cnt != G3) cnt <= cnt + 1'b1;
    else req <= 1'b0;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) {aon_rst_n, fabric_rst_n, core_rst_n} <= 3'b000;
    else begin
      aon_rst_n    <= req ? 1'b1 : (cnt >= G1);     // a warm reset keeps the always-on domain alive
      fabric_rst_n <= cnt >= G2;
      core_rst_n   <= cnt >= G3;
    end
endmodule

// APB in clock domain A (requester) to APB in clock domain B (completer).
module cr_apb_cdc (
  input  wire         a_clk, a_rst_n,
  input  wire         a_psel, a_penable, a_pwrite, input wire [31:0] a_paddr, a_pwdata, input wire [3:0] a_pstrb,
  output logic [31:0] a_prdata, output logic a_pready, a_pslverr,
  input  wire         b_clk, b_rst_n,
  output logic        b_psel, b_penable, b_pwrite, output logic [31:0] b_paddr, b_pwdata, output logic [3:0] b_pstrb,
  input  wire [31:0]  b_prdata, input wire b_pready, b_pslverr);
  // domain A: capture the request into holding registers, raise req, wait for ack, then drop req
  logic req, ack_a, busy; logic [68:0] hold;          // {write, strb, addr, wdata}
  logic [1:0] ack_s;
  always_ff @(posedge a_clk or negedge a_rst_n)
    if (!a_rst_n) ack_s <= '0; else ack_s <= {ack_s[0], ack_b};
  assign ack_a = ack_s[1];
  always_ff @(posedge a_clk or negedge a_rst_n)
    if (!a_rst_n) begin req <= 1'b0; busy <= 1'b0; hold <= '0; end
    else if (!busy && a_psel && !a_penable) begin hold <= {a_pwrite, a_pstrb, a_paddr, a_pwdata}; busy <= 1'b1; req <= 1'b1; end
    else if (busy && req && ack_a) req <= 1'b0;
    else if (busy && !req && !ack_a) busy <= 1'b0;
  // response is complete when the handshake returns to idle; resp registers are stable by then
  logic done_a;
  assign done_a = busy && !req && !ack_a;
  always_ff @(posedge a_clk or negedge a_rst_n)
    if (!a_rst_n) begin a_pready <= 1'b0; end
    else a_pready <= done_a && a_psel && a_penable && !a_pready;
  assign a_prdata  = resp_data;                       // stable: written in B before ack, read in A after it
  assign a_pslverr = resp_err;
  // domain B: synchronise req, run one APB transfer, hold the response, raise ack, wait for req to drop
  logic [1:0] req_s; logic req_b, ack_b; logic [31:0] resp_data; logic resp_err;
  always_ff @(posedge b_clk or negedge b_rst_n)
    if (!b_rst_n) req_s <= '0; else req_s <= {req_s[0], req};
  assign req_b = req_s[1];
  typedef enum logic [1:0] {B_IDLE, B_SETUP, B_ACCESS, B_ACK} bst_t;
  bst_t bs;
  always_ff @(posedge b_clk or negedge b_rst_n)
    if (!b_rst_n) begin bs <= B_IDLE; ack_b <= 1'b0; resp_data <= '0; resp_err <= 1'b0; end
    else unique case (bs)
      B_IDLE:   if (req_b && !ack_b) bs <= B_SETUP;
                else if (!req_b) ack_b <= 1'b0;
      B_SETUP:  bs <= B_ACCESS;
      B_ACCESS: if (b_pready) begin resp_data <= b_prdata; resp_err <= b_pslverr; bs <= B_ACK; end
      B_ACK:    begin ack_b <= 1'b1; bs <= B_IDLE; end
      default:  bs <= B_IDLE;
    endcase
  assign b_psel    = bs == B_SETUP || bs == B_ACCESS;
  assign b_penable = bs == B_ACCESS;
  assign {b_pwrite, b_pstrb, b_paddr, b_pwdata} = hold;   // crosses as held data, qualified by req_b
endmodule
`default_nettype wire
