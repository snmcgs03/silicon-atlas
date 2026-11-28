// ps_periph.sv : peripheral subsystem (Volume 6, chapter "A second peripheral subsystem").
// Register blocks are generated (rtl/periph/gen, from regs/periph.json); this file holds the behaviour.
//   ps_timer    32-bit down counter with prescaler, reload or one-shot, interrupt; 4 PWM channels
//   ps_i2c      I2C controller: byte commands (start, stop, write+ACK, read+ACK/NACK), open-drain pins,
//               clock stretching, 2-flop pin synchronisers
//   ps_rtc      real-time clock in its own clock domain (32.768 kHz) and power domain
//   ps_pinmux   8 pads, each routed to GPIO, UART, SPI, I2C or PWM
//   ps_top      APB decode (4 x 256 B), the RTC behind the APB clock-domain bridge, isolation of the RTC
//               power domain (a powered-off RTC answers with PSLVERR and a clamped interrupt)
// Define ATLAS_PA_SIM for power-aware simulation: a powered-off domain's registers are corrupted every clock.
`default_nettype none

module ps_timer #(parameter bit CG = 1'b0) (                // CG: clock-gate the counter and PWM groups when idle
  input wire clk, rst_n,
  input wire psel, penable, pwrite, input wire [7:0] paddr, input wire [31:0] pwdata, input wire [3:0] pstrb,
  output logic [31:0] prdata, output logic pready, pslverr,
  output logic irq, output logic [3:0] pwm);
  logic ctrl_en, ctrl_oneshot, ctrl_irq_en, st_exp, exp_set; logic [15:0] div, period, d0, d1, d2, d3; logic [31:0] load, cnt;
  logic [3:0] pwm_en, pwm_pol;
  timer_regs regs (.clk, .rst_n, .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata, .pready, .pslverr,
    .ctrl_en, .ctrl_oneshot, .ctrl_irq_en, .presc_div(div), .load_val(load), .count_val_i(cnt),
    .status_expired_set(exp_set), .status_expired(st_exp), .pwm_period_val(period), .pwm_duty0_val(d0),
    .pwm_duty1_val(d1), .pwm_duty2_val(d2), .pwm_duty3_val(d3), .pwm_ctrl_en(pwm_en), .pwm_ctrl_pol(pwm_pol));
  logic [15:0] pre; logic tick, en_q, stopped; logic clk_t, clk_p;
  if (CG) begin : g_cg
    cr_clk_gate cg_t (.clk, .en(ctrl_en || en_q), .test_en(1'b0), .gclk(clk_t));   // en_q: one more clock to settle
    cr_clk_gate cg_p (.clk, .en(|pwm_en), .test_en(1'b0), .gclk(clk_p));
  end else begin : g_nocg
    assign clk_t = clk; assign clk_p = clk;
  end
  assign tick = ctrl_en && pre == div;
  always_ff @(posedge clk_t or negedge rst_n)
    if (!rst_n) begin pre <= '0; cnt <= '0; en_q <= 1'b0; stopped <= 1'b0; end
    else begin
      en_q <= ctrl_en;
      pre <= (!ctrl_en || tick) ? 16'd0 : pre + 16'd1;
      if (ctrl_en && !en_q) begin cnt <= load; stopped <= 1'b0; end           // enable loads the counter
      else if (tick && !stopped) begin
        if (cnt == 32'd0) begin if (ctrl_oneshot) stopped <= 1'b1; else cnt <= load; end
        else cnt <= cnt - 32'd1;
      end
    end
  assign exp_set = tick && !stopped && cnt == 32'd0 && !(ctrl_en && !en_q);
  assign irq = st_exp && ctrl_irq_en;
  logic [15:0] pc;
  always_ff @(posedge clk_p or negedge rst_n)
    if (!rst_n) pc <= '0; else pc <= (pc >= period) ? 16'd0 : pc + 16'd1;
  assign pwm = (pwm_en & {pc < d3, pc < d2, pc < d1, pc < d0}) ^ pwm_pol;
endmodule

module ps_i2c (
  input wire clk, rst_n,
  input wire psel, penable, pwrite, input wire [7:0] paddr, input wire [31:0] pwdata, input wire [3:0] pstrb,
  output logic [31:0] prdata, output logic pready, pslverr,
  input wire scl_i, sda_i, output logic scl_oe, sda_oe,    // oe = 1 pulls the line low; 0 releases it
  output logic irq);
  logic en, irq_en, c_start, c_stop, c_write, c_read, c_nack, busy, rx_nack, done, done_set; logic [15:0] div;
  logic [7:0] tx, rx; logic busy_q;
  i2c_regs regs (.clk, .rst_n, .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata, .pready, .pslverr,
    .ctrl_en(en), .ctrl_irq_en(irq_en), .presc_div(div), .txdata_val(tx), .rxdata_val_i(rx),
    .cmd_start_p(c_start), .cmd_stop_p(c_stop), .cmd_write_p(c_write), .cmd_read_p(c_read), .cmd_nack_p(c_nack),
    .status_busy_i(busy || busy_q), .status_rx_nack_i(rx_nack), .status_done_set(done_set), .status_done(done));
  assign irq = done && irq_en;
  logic [1:0] scl_s, sda_s; logic scl, sda;                // pin synchronisers
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin scl_s <= 2'b11; sda_s <= 2'b11; end else begin scl_s <= {scl_s[0], scl_i}; sda_s <= {sda_s[0], sda_i}; end
  assign scl = scl_s[1]; assign sda = sda_s[1];
  logic [15:0] q; logic qt;                                 // quarter-period ticks
  assign qt = q == div;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) q <= '0; else q <= (qt || !busy) ? 16'd0 : q + 16'd1;
  typedef enum logic [2:0] {IDLE, START, STOP, BITS} op_t;
  op_t op; logic [1:0] ph; logic [3:0] nb; logic [8:0] sh; logic rd;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin op <= IDLE; ph <= '0; nb <= '0; sh <= '0; rd <= 1'b0; scl_oe <= 1'b0; sda_oe <= 1'b0;
                      rx <= '0; rx_nack <= 1'b0; end
    else if (!en) begin op <= IDLE; scl_oe <= 1'b0; sda_oe <= 1'b0; end
    else if (op == IDLE) begin
      ph <= '0;
      if (c_start) op <= START;
      else if (c_stop) op <= STOP;
      else if (c_write) begin op <= BITS; rd <= 1'b0; nb <= 4'd9; sh <= {tx, 1'b1}; end      // 8 data + release for ACK
      else if (c_read)  begin op <= BITS; rd <= 1'b1; nb <= 4'd9; sh <= {8'hFF, c_nack}; end   // release; ACK = drive 0
    end else if (qt) begin
      unique case (op)
        START: unique case (ph)                              // SDA released, SCL released (wait), SDA low, SCL low
          2'd0: begin sda_oe <= 1'b0; ph <= 2'd1; end
          2'd1: begin scl_oe <= 1'b0; if (scl) ph <= 2'd2; end
          2'd2: begin sda_oe <= 1'b1; ph <= 2'd3; end
          default: begin scl_oe <= 1'b1; op <= IDLE; end
        endcase
        STOP: unique case (ph)                               // SDA low, SCL released (wait), SDA released
          2'd0: begin sda_oe <= 1'b1; scl_oe <= 1'b1; ph <= 2'd1; end
          2'd1: begin scl_oe <= 1'b0; if (scl) ph <= 2'd2; end
          default: begin sda_oe <= 1'b0; op <= IDLE; end
        endcase
        BITS: unique case (ph)                               // SCL low + set SDA, SCL released (wait), sample, SCL low
          2'd0: begin scl_oe <= 1'b1; sda_oe <= ~sh[8]; ph <= 2'd1; end
          2'd1: begin scl_oe <= 1'b0; if (scl) ph <= 2'd2; end
          2'd2: begin                                     // 8 data bits (nb 9..2), then the ACK bit (nb 1)
                  if (nb == 4'd1) begin if (!rd) rx_nack <= sda; end
                  else if (rd) rx <= {rx[6:0], sda};
                  ph <= 2'd3;
                end
          default: begin
                  scl_oe <= 1'b1; ph <= 2'd0; nb <= nb - 4'd1; sh <= {sh[7:0], 1'b1};
                  if (nb == 4'd1) op <= IDLE;               // SCL stays low; SDA is set by the next command
                end
        endcase
        default: op <= IDLE;
      endcase
    end
  assign busy = op != IDLE;
  // status.busy stays high until status.done is set, so polling software never sees "not busy, not done"
  // (the class-based testbench caught that one-clock window in the first version)
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) busy_q <= 1'b0; else busy_q <= busy;
  assign done_set = busy_q && !busy;
endmodule

module ps_rtc (
  input wire clk, rst_n,                                   // the 32.768 kHz domain
  input wire pa_off,                                       // domain unpowered (used only with ATLAS_PA_SIM)
  input wire psel, penable, pwrite, input wire [7:0] paddr, input wire [31:0] pwdata, input wire [3:0] pstrb,
  output logic [31:0] prdata, output logic pready, pslverr,
  output logic irq);
  logic en, alarm_en, load_p, st_alarm, alarm_set; logic [15:0] div; logic [31:0] setv, t, alarm;
  rtc_regs regs (.clk, .rst_n, .pa_off, .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata, .pready, .pslverr,
    .ctrl_en(en), .ctrl_alarm_en(alarm_en), .presc_div(div), .set_val(setv), .cmd_load_p(load_p), .time_val_i(t),
    .alarm_val(alarm), .status_alarm_set(alarm_set), .status_alarm(st_alarm));
  logic [15:0] pre; logic sec;
  assign sec = en && pre == div;
  always_ff @(posedge clk or negedge rst_n)
`ifdef ATLAS_PA_SIM
    if (pa_off) begin pre <= 16'($urandom); t <= $urandom; end else   // unpowered: garbage, whatever the reset
`endif
    if (!rst_n) begin pre <= '0; t <= '0; end
    else begin
      pre <= (!en || sec) ? 16'd0 : pre + 16'd1;
      if (load_p) t <= setv; else if (sec) t <= t + 32'd1;
    end
  assign alarm_set = sec && t + 32'd1 == alarm;
  assign irq = st_alarm && alarm_en;
endmodule

module ps_pinmux (
  input wire clk, rst_n,
  input wire psel, penable, pwrite, input wire [7:0] paddr, input wire [31:0] pwdata, input wire [3:0] pstrb,
  output logic [31:0] prdata, output logic pready, pslverr,
  input  wire [7:0] pad_i, output logic [7:0] pad_o, pad_oe, pad_pu,
  input  wire [7:0] gpio_o, gpio_oe, output logic [7:0] gpio_i,
  input  wire uart_tx, output logic uart_rx,
  input  wire spi_sck, spi_mosi, spi_cs_n, output logic spi_miso,
  input  wire i2c_scl_oe, i2c_sda_oe, output logic i2c_scl_i, i2c_sda_i,
  input  wire [3:0] pwm);
  // fixed function-to-pad assignment (a real pin-mux table): UART tx 0 rx 1; SPI sck 2 mosi 3 miso 4 cs 5;
  // I2C scl 6 sda 7; PWM channel k on pads k and k+4; GPIO (function 0) bit k on pad k
  localparam logic [3:0] F_UART = 1, F_SPI = 2, F_I2C = 3, F_PWM = 4;
  logic [3:0] f [8]; logic [7:0] in_s1, in_s2;
  pinmux_regs regs (.clk, .rst_n, .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata, .pready, .pslverr,
    .func_lo_pad0(f[0]), .func_lo_pad1(f[1]), .func_lo_pad2(f[2]), .func_lo_pad3(f[3]),
    .func_hi_pad4(f[4]), .func_hi_pad5(f[5]), .func_hi_pad6(f[6]), .func_hi_pad7(f[7]), .pull_up(pad_pu), .pad_in_val_i(in_s2));
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin in_s1 <= '0; in_s2 <= '0; end else begin in_s1 <= pad_i; in_s2 <= in_s1; end
  always_comb begin
    for (int k = 0; k < 8; k++) begin
      pad_o[k] = gpio_o[k]; pad_oe[k] = gpio_oe[k];      // GPIO is the default and the fallback
      unique case (f[k])
        F_UART: begin pad_o[k] = uart_tx; pad_oe[k] = k == 0; end
        F_SPI:  begin pad_o[k] = k == 2 ? spi_sck : k == 3 ? spi_mosi : spi_cs_n; pad_oe[k] = k == 2 || k == 3 || k == 5; end
        F_I2C:  begin pad_o[k] = 1'b0; pad_oe[k] = k == 6 ? i2c_scl_oe : k == 7 ? i2c_sda_oe : 1'b0; end
        F_PWM:  begin pad_o[k] = pwm[k % 4]; pad_oe[k] = 1'b1; end
        default: ;
      endcase
    end
  end
  always_comb begin                                         // inputs: a separate block, no false loop through the pads
    gpio_i    = pad_i;
    uart_rx   = f[1] == F_UART ? pad_i[1] : 1'b1;
    spi_miso  = f[4] == F_SPI  ? pad_i[4] : 1'b0;
    i2c_scl_i = f[6] == F_I2C  ? pad_i[6] : 1'b1;
    i2c_sda_i = f[7] == F_I2C  ? pad_i[7] : 1'b1;
  end
endmodule

module ps_top (
  input  wire clk, rst_n, clk_rtc, rtc_rst_n,
  input  wire rtc_pwr_on, rtc_iso,                         // from the power controller (sec_pmu, Volume 11);
                                                            // rtc_rst_n is the domain reset it also drives
  input  wire psel, penable, pwrite, input wire [11:0] paddr, input wire [31:0] pwdata, input wire [3:0] pstrb,
  output logic [31:0] prdata, output logic pready, pslverr,
  input  wire [7:0] pad_i, output logic [7:0] pad_o, pad_oe, pad_pu,
  input  wire [7:0] gpio_o, gpio_oe, output logic [7:0] gpio_i,
  input  wire uart_tx, output logic uart_rx,
  input  wire spi_sck, spi_mosi, spi_cs_n, output logic spi_miso,
  output logic irq_timer, irq_i2c, irq_rtc);
  logic [3:0] sel; logic [31:0] rd [4]; logic [3:0] rdy, err;
  always_comb for (int k = 0; k < 4; k++) sel[k] = psel && paddr[9:8] == 2'(k);
  wire unused_hi = |paddr[11:10];
  wire _unused_pa;
  logic [3:0] pwm; logic scl_oe, sda_oe, scl_i, sda_i;
  ps_timer tim (.clk, .rst_n, .psel(sel[0]), .penable, .pwrite, .paddr(paddr[7:0]), .pwdata, .pstrb,
                .prdata(rd[0]), .pready(rdy[0]), .pslverr(err[0]), .irq(irq_timer), .pwm);
  ps_i2c i2c (.clk, .rst_n, .psel(sel[1]), .penable, .pwrite, .paddr(paddr[7:0]), .pwdata, .pstrb,
              .prdata(rd[1]), .pready(rdy[1]), .pslverr(err[1]), .scl_i, .sda_i, .scl_oe, .sda_oe, .irq(irq_i2c));
  // RTC: APB crosses into clk_rtc; accesses while the domain is off are answered with an error at once
  logic r_psel, r_pen, r_pw; logic [31:0] r_pa, r_pwd, r_prd, r_prd_raw; logic [3:0] r_ps; logic r_rdy, r_err, r_rdy_raw, r_err_raw, r_irq_raw;
  logic b_sel, b_rdy, b_err; logic [31:0] b_rd; logic off_q;
  assign off_q = rtc_iso;
  assign b_sel = sel[2] && !off_q;
  cr_apb_cdc br (.a_clk(clk), .a_rst_n(rst_n), .a_psel(b_sel), .a_penable(penable), .a_pwrite(pwrite), .a_paddr({24'd0, paddr[7:0]}),
                 .a_pwdata(pwdata), .a_pstrb(pstrb), .a_prdata(b_rd), .a_pready(b_rdy), .a_pslverr(b_err),
                 .b_clk(clk_rtc), .b_rst_n(rtc_rst_n), .b_psel(r_psel), .b_penable(r_pen), .b_pwrite(r_pw), .b_paddr(r_pa), .b_pwdata(r_pwd),
                 .b_pstrb(r_ps), .b_prdata(r_prd), .b_pready(r_rdy), .b_pslverr(r_err));
  ps_rtc rtc (.clk(clk_rtc), .rst_n(rtc_rst_n), .pa_off(!rtc_pwr_on), .psel(r_psel), .penable(r_pen), .pwrite(r_pw), .paddr(r_pa[7:0]),
              .pwdata(r_pwd), .pstrb(r_ps), .prdata(r_prd_raw), .pready(r_rdy_raw), .pslverr(r_err_raw), .irq(r_irq_raw));
`ifdef ATLAS_NO_ISO
  assign {r_prd, r_rdy, r_err} = {r_prd_raw, r_rdy_raw, r_err_raw};
  wire irq_rtc_iso = r_irq_raw;
`else
  // isolation cells (UPF set_isolation, clamp 0; pready/pslverr clamp 1 so a request never hangs)
  assign r_prd = rtc_iso ? 32'd0 : r_prd_raw;
  assign r_rdy = rtc_iso ? 1'b1  : r_rdy_raw;
  assign r_err = rtc_iso ? 1'b1  : r_err_raw;
  wire irq_rtc_iso = rtc_iso ? 1'b0 : r_irq_raw;
`endif
  assign _unused_pa = &{r_pa[31:8], 1'b0};
  logic [1:0] irq_s;                                        // RTC interrupt is a level: 2-flop synchroniser
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) irq_s <= '0; else irq_s <= {irq_s[0], irq_rtc_iso};
  assign irq_rtc = irq_s[1];
  assign rd[2] = b_rd; assign rdy[2] = off_q ? 1'b1 : b_rdy; assign err[2] = off_q ? 1'b1 : b_err;
  ps_pinmux pmx (.clk, .rst_n, .psel(sel[3]), .penable, .pwrite, .paddr(paddr[7:0]), .pwdata, .pstrb,
                 .prdata(rd[3]), .pready(rdy[3]), .pslverr(err[3]), .pad_i, .pad_o, .pad_oe, .pad_pu, .gpio_o, .gpio_oe, .gpio_i,
                 .uart_tx, .uart_rx, .spi_sck, .spi_mosi, .spi_cs_n, .spi_miso,
                 .i2c_scl_oe(scl_oe), .i2c_sda_oe(sda_oe), .i2c_scl_i(scl_i), .i2c_sda_i(sda_i), .pwm);
  always_comb begin
    prdata = '0; pready = 1'b1; pslverr = 1'b0;
    for (int k = 0; k < 4; k++) if (sel[k]) begin prdata = rd[k]; pready = rdy[k]; pslverr = err[k]; end
    if (psel && unused_hi) pslverr = 1'b1;
  end
endmodule
`default_nettype wire
