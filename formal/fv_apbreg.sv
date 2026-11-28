// fv_apbreg.sv : formal properties of a generated APB register block (rtl/periph/gen/timer_regs.sv).
module fv_apbreg (input wire clk, rst_n, psel, penable, pwrite, input wire [7:0] paddr, input wire [31:0] pwdata,
                  input wire [3:0] pstrb, input wire exp_set, input wire [31:0] count_i);
  wire [31:0] prdata; wire pready, pslverr, en, os, ie, expd; wire [15:0] div, per, d0, d1, d2, d3; wire [31:0] load; wire [3:0] pe, pp;
  timer_regs dut (.clk, .rst_n, .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata, .pready, .pslverr,
    .ctrl_en(en), .ctrl_oneshot(os), .ctrl_irq_en(ie), .presc_div(div), .load_val(load), .count_val_i(count_i),
    .status_expired_set(exp_set), .status_expired(expd), .pwm_period_val(per), .pwm_duty0_val(d0), .pwm_duty1_val(d1),
    .pwm_duty2_val(d2), .pwm_duty3_val(d3), .pwm_ctrl_en(pe), .pwm_ctrl_pol(pp));
  reg past_valid = 0; always @(posedge clk) past_valid <= 1;
  always @(*) if (!past_valid) assume (!rst_n);
  wire mapped = paddr == 8'h00 || paddr == 8'h04 || paddr == 8'h08 || paddr == 8'h0C || paddr == 8'h10 || paddr == 8'h20 ||
                paddr == 8'h24 || paddr == 8'h28 || paddr == 8'h2C || paddr == 8'h30 || paddr == 8'h34;
  wire [31:0] be = {{8{pstrb[3]}}, {8{pstrb[2]}}, {8{pstrb[1]}}, {8{pstrb[0]}}};
  always @(*) begin
    assert (pready);                                                   // zero wait states
    assert (pslverr == (psel && penable && !mapped));                  // error exactly on holes
    if (psel && penable && paddr == 8'h08) assert (prdata == load);    // read returns the register
    if (psel && penable && paddr == 8'h0C) assert (prdata == count_i); // RO passes hardware through
  end
  always @(posedge clk) if (past_valid && rst_n && $past(rst_n)) begin
    if ($past(psel && penable && pwrite && paddr == 8'h08))
      assert (load == (($past(load) & ~$past(be)) | ($past(pwdata) & $past(be))));   // byte strobes honoured
    else assert (load == $past(load));                                 // no other access changes it
    if ($past(exp_set)) assert (expd);                                 // W1C: hardware set wins over a clear
    if ($past(!exp_set && psel && penable && pwrite && paddr == 8'h10 && pwdata[0] && pstrb[0])) assert (!expd);
  end
endmodule
