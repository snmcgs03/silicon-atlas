// fv_cdc.sv : formal properties of the APB clock-domain bridge cr_apb_cdc with two free-running clocks of
// any frequency ratio (modelled with yosys clk2fflogic: every clock edge is an event of a global clock).
module fv_cdc (input wire a_clk, b_clk, rst_n,
               input wire a_psel, a_penable, a_pwrite, input wire [7:0] a_paddr, input wire [7:0] a_pwdata,
               input wire [7:0] b_prdata, input wire b_pready);
  wire [31:0] a_prdata, b_paddr, b_pwdata; wire a_pready, a_pslverr, b_psel, b_penable, b_pwrite; wire [3:0] b_pstrb;
  cr_apb_cdc dut (.a_clk, .a_rst_n(rst_n), .a_psel, .a_penable, .a_pwrite, .a_paddr({24'd0, a_paddr}), .a_pwdata({24'd0, a_pwdata}),
                  .a_pstrb(4'hF), .a_prdata, .a_pready, .a_pslverr, .b_clk, .b_rst_n(rst_n), .b_psel, .b_penable, .b_pwrite,
                  .b_paddr, .b_pwdata, .b_pstrb, .b_prdata({24'd0, b_prdata}), .b_pready, .b_pslverr(1'b0));
  (* gclk *) reg gclk;
  reg init = 1; always @(posedge gclk) init <= 0;
  always @(*) if (init) assume (!rst_n);
  always @(posedge gclk) if (!init && $past(rst_n)) assume (rst_n);       // reset once, at the start
  // requester obeys APB in its own domain: SETUP then ACCESS until PREADY, request held stable meanwhile
  reg a_req_on = 0; reg [16:0] a_hold;
  always @(posedge a_clk) if (!rst_n) a_req_on <= 0; else if (a_psel && !a_pready) a_req_on <= 1; else a_req_on <= 0;
  always @(posedge a_clk) a_hold <= {a_pwrite, a_paddr, a_pwdata};
  always @(*) if (rst_n && a_req_on) assume (a_psel && a_penable && {a_pwrite, a_paddr, a_pwdata} == a_hold);
  always @(*) if (rst_n && !a_req_on) assume (!a_penable);
  always @(*) if (!rst_n) assume (!a_psel);
  // transfers counted in each domain
  reg [3:0] na = 0, nb = 0; reg [7:0] last_b_data; reg [16:0] a_req_val;
  always @(posedge a_clk) if (rst_n && a_psel && a_penable && a_pready) na <= na + 1;
  always @(posedge a_clk) if (rst_n && a_psel && !a_penable) a_req_val <= {a_pwrite, a_paddr, a_pwdata};
  always @(posedge b_clk) if (rst_n && b_psel && b_penable && b_pready) begin nb <= nb + 1; last_b_data <= b_prdata; end
  always @(posedge gclk) if (!init && rst_n) begin
    assert (nb == na || nb == na + 1);                                  // each request crosses exactly once
    if (b_psel) assert ({b_pwrite, b_paddr[7:0], b_pwdata[7:0]} == a_req_val);   // the request arrives intact
    if (a_psel && a_penable && a_pready) assert (a_prdata[7:0] == last_b_data);  // the response returns intact
  end
endmodule
