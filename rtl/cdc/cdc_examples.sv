// cdc_examples.sv : designs for the clock-domain-crossing checker (tools/cdc/cdc_check.py).
//   cdc_demo   the APB bridge (rtl/soc/soc_clkrst.sv) with a register completer in domain B and a read-data
//              capture register in domain A: every crossing is a synchroniser or qualified held data
//   cdc_bad    three classic mistakes next to one correct synchroniser
`default_nettype none
module cdc_demo (
  input  wire a_clk, a_rst_n, b_clk, b_rst_n,
  input  wire a_psel, a_penable, a_pwrite, input wire [31:0] a_paddr, a_pwdata,
  output logic [31:0] a_rd_q, output logic a_pready, a_pslverr);
  logic b_psel, b_penable, b_pwrite; logic [31:0] b_paddr, b_pwdata, b_prdata; logic [3:0] b_pstrb; logic [31:0] a_prdata;
  logic [31:0] regs [4];
  cr_apb_cdc br (.a_clk, .a_rst_n, .a_psel, .a_penable, .a_pwrite, .a_paddr, .a_pwdata, .a_pstrb(4'hF),
                 .a_prdata, .a_pready, .a_pslverr, .b_clk, .b_rst_n, .b_psel, .b_penable, .b_pwrite, .b_paddr,
                 .b_pwdata, .b_pstrb, .b_prdata, .b_pready(1'b1), .b_pslverr(1'b0));
  always_ff @(posedge b_clk or negedge b_rst_n)
    if (!b_rst_n) for (int i = 0; i < 4; i++) regs[i] <= '0;
    else if (b_psel && b_penable && b_pwrite) regs[b_paddr[3:2]] <= b_pwdata;
  assign b_prdata = regs[b_paddr[3:2]];
  always_ff @(posedge a_clk or negedge a_rst_n)
    if (!a_rst_n) a_rd_q <= '0; else if (a_pready) a_rd_q <= a_prdata;
  wire _unused = &{b_pstrb, 1'b0};
endmodule

module cdc_bad (
  input  wire a_clk, b_clk, rst_n, input wire [7:0] a_in, input wire a_x, a_y,
  output logic [7:0] b_bus, output logic b_and_s, b_ok_s);
  logic [7:0] a_bus; logic a_x_q, a_y_q, a_flag; logic [1:0] s_and, s_ok;
  always_ff @(posedge a_clk or negedge rst_n)
    if (!rst_n) {a_bus, a_x_q, a_y_q, a_flag} <= '0; else {a_bus, a_x_q, a_y_q, a_flag} <= {a_in, a_x, a_y, a_x ^ a_y};
  always_ff @(posedge b_clk or negedge rst_n)
    if (!rst_n) b_bus <= '0; else b_bus <= a_bus;                              // 1: multi-bit bus, no qualifier
  always_ff @(posedge b_clk or negedge rst_n)
    if (!rst_n) s_and <= '0; else s_and <= {s_and[0], a_x_q & a_y_q};          // 2: logic before the synchroniser
  always_ff @(posedge b_clk or negedge rst_n)
    if (!rst_n) s_ok <= '0; else s_ok <= {s_ok[0], a_flag};                    // 3: correct 2-flop synchroniser
  assign b_and_s = s_and[1]; assign b_ok_s = s_ok[1];
endmodule
`default_nettype wire
