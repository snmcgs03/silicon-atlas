// tb_periph.sv : class-based (UVM-style) verification of the peripheral subsystem rtl/periph/ps_top.
// Structure, with the UVM class each piece corresponds to:
//   apb_if          interface                          (virtual interface handle in the classes)
//   apb_item        uvm_sequence_item
//   apb_driver      uvm_driver: pin-level APB master, one item at a time from a mailbox (the sequencer)
//   apb_monitor     uvm_monitor: rebuilds every completed transfer from the pins, broadcasts it
//   reg_model       uvm_reg_block (RAL), generated from regs/periph.json (tb/gen/periph_ral.sv): mirror + predict
//   scoreboard      uvm_scoreboard: every read checked against the mirror, PSLVERR against the map
//   coverage        covergroup: register x access, strobes, errors, functional events; Verilator 5.020 does not
//                   support covergroups, so this class counts bins itself (the covergroup it replaces is in
//                   the `ifndef VERILATOR block for commercial simulators)
//   env, tests      uvm_env / uvm_test: register tests, then directed-random functional tests per block
// Models outside the classes: an I2C EEPROM (address 0x50) with clock stretching, a pin-mux reference,
// a switch-delay model for the RTC power domain driven by sec_pmu (Volume 11).
`timescale 1ns/1ps
import periph_ral_pkg::*;

// requester and completer halves in separate interfaces: Verilator 5.020 does not converge when DUT outputs
// are written into the interface whose other signals the classes drive through a virtual interface
interface apb_if (input logic clk);
  logic psel = 0, penable = 0, pwrite = 0; logic [11:0] paddr = 0; logic [31:0] pwdata = 0; logic [3:0] pstrb = 0;
endinterface
interface apb_rsp_if (input logic clk);
  logic [31:0] prdata; logic pready, pslverr;
endinterface

class apb_item;
  bit wr; bit [11:0] addr; bit [31:0] data; bit [3:0] strb = 4'hF; bit [31:0] rdata; bit err;
  function string str(); return $sformatf("%s @%03h d=%08h s=%h -> %08h err=%0d", wr ? "W" : "R", addr, data, strb, rdata, err); endfunction
endclass

class apb_driver;
  virtual apb_if vif; virtual apb_rsp_if rif; mailbox #(apb_item) req, rsp;
  function new(virtual apb_if v, virtual apb_rsp_if r); vif = v; rif = r; req = new(); rsp = new(); endfunction
  task run();
    apb_item it;
    forever begin
      req.get(it);
      @(posedge vif.clk); #1;
      vif.psel = 1; vif.penable = 0; vif.pwrite = it.wr; vif.paddr = it.addr; vif.pwdata = it.data; vif.pstrb = it.wr ? it.strb : 4'h0;
      @(posedge vif.clk); #1; vif.penable = 1;
      do @(posedge vif.clk); while (!rif.pready);
      it.rdata = rif.prdata; it.err = rif.pslverr; #1; vif.psel = 0; vif.penable = 0;
      rsp.put(it);
    end
  endtask
endclass

class apb_monitor;
  virtual apb_if vif; virtual apb_rsp_if rif; mailbox #(apb_item) to_sb, to_cov;
  function new(virtual apb_if v, virtual apb_rsp_if r); vif = v; rif = r; to_sb = new(); to_cov = new(); endfunction
  task run();
    forever begin
      @(posedge vif.clk);
      if (vif.psel && vif.penable && rif.pready) begin
        apb_item it = new(); it.wr = vif.pwrite; it.addr = vif.paddr; it.data = vif.pwdata; it.strb = vif.pstrb;
        it.rdata = rif.prdata; it.err = rif.pslverr; to_sb.put(it); to_cov.put(it);
      end
    end
  endtask
endclass

class reg_model;
  logic [31:0] mirror [NREG]; bit volatile_ro = 1;
  function new(); reset(); endfunction
  function void reset(); for (int i = 0; i < NREG; i++) mirror[i] = reg_reset(i); endfunction
  function int find(bit [11:0] a); for (int i = 0; i < NREG; i++) if (reg_addr(i) == a) return i; return -1; endfunction
  function void predict(apb_item it);
    int i = find(it.addr); logic [31:0] be;
    if (i < 0 || !it.wr) return;
    be = {{8{it.strb[3]}}, {8{it.strb[2]}}, {8{it.strb[1]}}, {8{it.strb[0]}}};
    mirror[i] = (mirror[i] & ~(reg_rw(i) & be)) | (it.data & reg_rw(i) & be);
    mirror[i] = mirror[i] & ~(reg_w1c(i) & it.data & be);
  endfunction
  // bits a read can be checked on: RW always, WP always (reads 0); RO and W1C belong to hardware
  function logic [31:0] check_mask(int i); return reg_rw(i) | reg_wp(i); endfunction
endclass

class scoreboard;
  mailbox #(apb_item) in; reg_model rm; int checks, errors; bit rtc_off;
  function new(mailbox #(apb_item) m, reg_model r); in = m; rm = r; endfunction
  task run();
    apb_item it; int i; logic [31:0] m;
    forever begin
      in.get(it); i = rm.find(it.addr); checks++;
      if (it.addr[9:8] == 2'd2 && rtc_off) begin if (!it.err) begin errors++; $display("SB: RTC access while off did not error: %s", it.str()); end continue; end
      if (i < 0) begin if (!it.err) begin errors++; $display("SB: hole without PSLVERR: %s", it.str()); end continue; end
      if (it.err) begin errors++; $display("SB: unexpected PSLVERR: %s", it.str()); continue; end
      if (!it.wr) begin
        m = rm.check_mask(i);
        if ((it.rdata & m) !== (rm.mirror[i] & m)) begin errors++; $display("SB: %s read %08h expected %08h (mask %08h)", reg_name(i), it.rdata, rm.mirror[i], m); end
      end
      rm.predict(it);
    end
  endtask
endclass

class coverage;
  // what a covergroup would sample: reg x {read, write}, strobe patterns on writes, error accesses,
  // and functional events reported by the tests
  mailbox #(apb_item) in; reg_model rm;
  int unsigned reg_op [NREG][2]; int unsigned strobe [16]; int unsigned holes; int unsigned func [string];
  string func_bins [$] = '{"timer_reload", "timer_oneshot", "timer_irq", "pwm_duty", "pwm_pol", "i2c_write", "i2c_read",
                           "i2c_nack", "i2c_stretch", "i2c_repeated_start", "rtc_count", "rtc_alarm", "rtc_cdc_ratio",
                           "pinmux_gpio", "pinmux_uart", "pinmux_spi", "pinmux_i2c", "pinmux_pwm", "pa_off_access", "pa_restore"};
  function new(mailbox #(apb_item) m, reg_model r); in = m; rm = r; endfunction
  task run(); apb_item it; int i;
    forever begin in.get(it); i = rm.find(it.addr); if (i < 0) holes++; else reg_op[i][it.wr]++; if (it.wr) strobe[it.strb]++; end
  endtask
  function void hit(string b); func[b]++; endfunction
  function void missing(); foreach (func_bins[k]) if (!func.exists(func_bins[k])) $display("COV missing bin %s", func_bins[k]);
    foreach (strobe[s]) if (s != 0 && strobe[s] == 0) $display("COV missing strobe %h", s);
    for (int i = 0; i < NREG; i++) for (int o = 0; o < 2; o++) if (reg_op[i][o] == 0 && !(o == 1 && reg_rw(i) == 0 && reg_w1c(i) == 0 && reg_wp(i) == 0)) $display("COV missing %s %s", reg_name(i), o ? "write" : "read");
  endfunction
  function real pct(output int got, output int all);
    got = 0; all = 0;
    for (int i = 0; i < NREG; i++) for (int o = 0; o < 2; o++) begin
      if (o == 1 && reg_rw(i) == 0 && reg_w1c(i) == 0 && reg_wp(i) == 0) continue;   // read-only: no write bin
      all++; if (reg_op[i][o] > 0) got++;
    end
    foreach (strobe[s]) begin all++; if (strobe[s] > 0 || s == 0) got++; end
    all++; if (holes > 0) got++;
    foreach (func_bins[k]) begin all++; if (func.exists(func_bins[k])) got++; end
    return 100.0 * got / all;
  endfunction
`ifndef VERILATOR
  // the same model as a covergroup (Questa, VCS, Xcelium)
  covergroup cg with function sample(int r, bit wr, bit [3:0] s);
    cp_reg: coverpoint r { bins regs[] = {[0:NREG-1]}; }
    cp_op:  coverpoint wr;
    cp_strb: coverpoint s iff (wr);
    x_reg_op: cross cp_reg, cp_op;
  endgroup
`endif
endclass

module tb_periph;
  logic clk = 0, clk_rtc = 0; always #5 clk = ~clk; real prtc = 37.3; initial begin #1; forever #(prtc / 2) clk_rtc = ~clk_rtc; end
  logic rst_n = 0, rtc_rst_raw;
  apb_if bus (clk); apb_rsp_if rsp (clk);
  // ---------------- RTC power domain: sec_pmu sequences isolation, switches and the domain reset
  logic sleep_req = 0, wake_req = 0, pwr_ack, iso, save, restore, pwr_en, dom_rst_n, asleep; int sw_delay = 5, sw_cnt = 0; logic supply = 1;
  sec_pmu pmu (.clk, .rst_n, .sleep_req, .wake_req, .pwr_ack, .iso_en(iso), .save, .restore, .pwr_en, .dom_rst_n, .asleep);
  always @(posedge clk) if (pwr_en != supply) begin if (sw_cnt >= sw_delay) begin supply <= pwr_en; sw_cnt <= 0; end else sw_cnt <= sw_cnt + 1; end else sw_cnt <= 0;
  assign pwr_ack = supply;
  cr_rst_sync rtc_rs (.clk(clk_rtc), .arst_n(rst_n && dom_rst_n), .rst_n(rtc_rst_raw));
  // ---------------- DUT
  logic [7:0] pad_i, pad_o, pad_oe, pad_pu, gpio_o = 0, gpio_oe = 0, gpio_i; logic uart_tx = 1, uart_rx, sck = 0, mosi = 0, cs_n = 1, miso;
  logic irq_timer, irq_i2c, irq_rtc;
  ps_top dut (.clk, .rst_n, .clk_rtc, .rtc_rst_n(rtc_rst_raw), .rtc_pwr_on(supply), .rtc_iso(iso),
              .psel(bus.psel), .penable(bus.penable), .pwrite(bus.pwrite), .paddr(bus.paddr), .pwdata(bus.pwdata), .pstrb(bus.pstrb),
              .prdata(rsp.prdata), .pready(rsp.pready), .pslverr(rsp.pslverr),
              .pad_i, .pad_o, .pad_oe, .pad_pu, .gpio_o, .gpio_oe, .gpio_i, .uart_tx, .uart_rx,
              .spi_sck(sck), .spi_mosi(mosi), .spi_cs_n(cs_n), .spi_miso(miso), .irq_timer, .irq_i2c, .irq_rtc);
  // ---------------- pads: open-drain I2C lines with pull-ups, the EEPROM on them, everything else looped back
  logic s_scl_oe = 0, s_sda_oe = 0; wire scl = !((pad_oe[6] && !pad_o[6]) || s_scl_oe); wire sda = !((pad_oe[7] && !pad_o[7]) || s_sda_oe);
  logic [7:0] ext_in = 8'h00;
  assign pad_i = {sda, scl, ext_in[5:0]};
  // ---------------- I2C EEPROM model: address 0x50, pointer then data; sequential read; random clock stretching
  logic [7:0] eep [256]; int e_bit, e_state; logic [7:0] e_sh, e_ptr; bit e_rd, e_act, stretch_en = 0; int stretches = 0;
  localparam int E_IDLE = 0, E_ADDR = 1, E_PTR = 2, E_WDATA = 3, E_RDATA = 4, E_ACKOUT = 5, E_ACKIN = 6;
  int e_next;
`ifndef NO_EEP
  always @(negedge sda) if (scl) begin e_state = E_ADDR; e_bit = 0; e_act = 1; s_sda_oe = 0; end          // START
  always @(posedge sda) if (scl) begin e_state = E_IDLE; e_act = 0; s_sda_oe = 0; end                     // STOP
  always @(posedge scl) if (e_act) begin
    case (e_state)
      E_ADDR, E_PTR, E_WDATA: begin e_sh = {e_sh[6:0], sda}; e_bit++; end
      E_ACKIN: begin if (sda) e_state = E_IDLE; else begin e_state = E_RDATA; e_bit = 0; e_sh = eep[e_ptr]; end end   // NACK ends the read
      default: ;
    endcase
  end
  always @(negedge scl) if (e_act) begin
    #2;
    case (e_state)
      E_ADDR: if (e_bit == 8) begin
                if (e_sh[7:1] == 7'h50) begin e_rd = e_sh[0]; s_sda_oe = 1; e_state = E_ACKOUT; e_next = e_rd ? E_RDATA : E_PTR; end
                else begin e_state = E_IDLE; e_act = 0; end                                               // not us: NACK
              end
      E_PTR:   if (e_bit == 8) begin e_ptr = e_sh; s_sda_oe = 1; e_state = E_ACKOUT; e_next = E_WDATA; end
      E_WDATA: if (e_bit == 8) begin eep[e_ptr] = e_sh; e_ptr++; s_sda_oe = 1; e_state = E_ACKOUT; e_next = E_WDATA; end
      E_ACKOUT: begin
                s_sda_oe = 0; e_state = e_next; e_bit = 0;
                if (stretch_en && $urandom % 3 == 0) begin stretches++; s_scl_oe = 1; #($urandom % 3000 + 500); s_scl_oe = 0; end
                if (e_state == E_RDATA) begin e_sh = eep[e_ptr]; s_sda_oe = !e_sh[7]; e_bit = 1; end
              end
      E_RDATA: if (e_bit == 8) begin s_sda_oe = 0; e_ptr++; e_state = E_ACKIN; end
               else begin s_sda_oe = !e_sh[7 - e_bit]; e_bit++; end
      default: ;
    endcase
  end
`endif
  // ---------------- PWM duty measurement on a pad
  int pwm_hi [8], pwm_n;
  always @(posedge clk) begin pwm_n++; for (int k = 0; k < 8; k++) if (pad_o[k]) pwm_hi[k]++; end
  // ---------------- power-aware observation: the RTC's raw interrupt while off is garbage; the isolated one must be 0
  int raw_irq_off = 0, iso_irq_off = 0;
  always @(posedge clk) if (!supply) begin if (dut.r_irq_raw) raw_irq_off++; if (irq_rtc) iso_irq_off++; end

  apb_driver drv; apb_monitor mon; reg_model rm; scoreboard sb; coverage cov; int fails = 0, checks = 0;
  task automatic chk(bit c, string m); checks++; if (!c) begin fails++; if (fails < 15) $display("FAIL %s @%0t", m, $time); end endtask
  task automatic wr(bit [11:0] a, bit [31:0] d, bit [3:0] s = 4'hF); apb_item it = new(); it.wr = 1; it.addr = a; it.data = d; it.strb = s; drv.req.put(it); drv.rsp.get(it); endtask
  task automatic rd(bit [11:0] a, output bit [31:0] d, output bit e); apb_item it = new(); it.addr = a; drv.req.put(it); drv.rsp.get(it); d = it.rdata; e = it.err; endtask
  function automatic bit [11:0] A(string n); for (int i = 0; i < NREG; i++) if (reg_name(i) == n) return 12'(reg_addr(i)); $fatal(1, "no register %s", n); endfunction
  task automatic i2c(bit [4:0] cmd, bit [7:0] tx = 0, output bit [7:0] rx, output bit nack);
    bit [31:0] d; bit e;
    if (cmd[2]) wr(A("i2c.txdata"), tx);
    wr(A("i2c.cmd"), cmd);
    do rd(A("i2c.status"), d, e); while (d[0]);
    chk(d[2] == 1, $sformatf("i2c done after command %05b (status %03b)", cmd, d[2:0]));
    chk(irq_i2c == 1, "i2c done interrupt"); wr(A("i2c.status"), 4);
    rd(A("i2c.rxdata"), d, e); rx = d[7:0]; rd(A("i2c.status"), d, e); nack = d[1];
  endtask

  initial begin
    bit [31:0] d, d2; bit e, nack; bit [7:0] rx; int got, all, n0;
    drv = new(bus, rsp); mon = new(bus, rsp); rm = new(); sb = new(mon.to_sb, rm); cov = new(mon.to_cov, rm);
    fork drv.run(); mon.run(); sb.run(); cov.run(); join_none
    repeat (5) @(posedge clk); rst_n = 1; repeat (40) @(posedge clk);
    // ---- register tests (RAL): reset values, walking ones on every RW bit with random strobes, holes
    for (int i = 0; i < NREG; i++) rd(12'(reg_addr(i)), d, e);
    for (int i = 0; i < NREG; i++) if (reg_rw(i) != 0 && reg_name(i) != "rtc.ctrl" && reg_name(i) != "i2c.ctrl" && reg_name(i) != "timer.ctrl")
      for (int b = 0; b < 32; b++) if (reg_rw(i) & (32'(1) << b)) begin wr(12'(reg_addr(i)), 32'(1) << b, 4'(1 << (b / 8))); rd(12'(reg_addr(i)), d, e); end
    for (int n = 0; n < 400; n++) begin
      int i = $urandom_range(NREG - 1); bit [11:0] a = 12'(reg_addr(i));
      if (reg_name(i) inside {"rtc.ctrl", "i2c.ctrl", "timer.ctrl", "i2c.cmd", "rtc.cmd", "pinmux.func_lo", "pinmux.func_hi"}) continue;
      if ($urandom % 2) wr(a, $urandom, 4'($urandom_range(15))); else rd(a, d, e);
    end
    for (int n = 0; n < 40; n++) begin bit [11:0] a = 12'($urandom_range(4095)) & 12'hFFC; if (rm.find(a) < 0) rd(a, d, e); end
    for (int s = 0; s < 16; s++) wr(A("timer.load"), $urandom, 4'(s));
    // ---- timer: reload period = (load+1)*(div+1); one-shot; interrupt
    wr(A("timer.presc"), 3); wr(A("timer.load"), 9); wr(A("timer.ctrl"), 32'h5);
    repeat (5) begin
      do rd(A("timer.status"), d, e); while (!d[0]);
      n0 = $time; wr(A("timer.status"), 1);
      do rd(A("timer.status"), d, e); while (!d[0]);
      chk(irq_timer, "timer irq"); wr(A("timer.status"), 1);
      chk(($time - n0) / 10 >= 38 && ($time - n0) / 10 <= 42 + 20, $sformatf("timer period %0d clocks", ($time - n0) / 10));
    end
    cov.hit("timer_reload"); cov.hit("timer_irq");
    wr(A("timer.ctrl"), 0); wr(A("timer.load"), 5); wr(A("timer.ctrl"), 3);
    do rd(A("timer.status"), d, e); while (!d[0]); wr(A("timer.status"), 1);
    repeat (300) @(posedge clk); rd(A("timer.status"), d, e); rd(A("timer.count"), d2, e);
    chk(d[0] == 0 && d2 == 0, "one-shot stopped at zero"); cov.hit("timer_oneshot"); wr(A("timer.ctrl"), 0);
    // ---- PWM through the pin mux: channel k on pad k, duty k*20 of 100, channel 3 inverted
    wr(A("pinmux.func_lo"), 32'h4444); wr(A("timer.pwm_period"), 99);
    for (int k = 0; k < 4; k++) wr(A($sformatf("timer.pwm_duty%0d", k)), 20 * (k + 1));
    wr(A("timer.pwm_ctrl"), 32'h8F);
    repeat (5) @(posedge clk); foreach (pwm_hi[k]) pwm_hi[k] = 0; pwm_n = 0; repeat (2000) @(posedge clk);
    for (int k = 0; k < 4; k++) begin
      int exp = k == 3 ? 2000 - 20 * 20 * (k + 1) : 20 * 20 * (k + 1);
      chk(pwm_hi[k] >= exp - 2 && pwm_hi[k] <= exp + 2, $sformatf("pwm %0d: %0d high of 2000, expected %0d", k, pwm_hi[k], exp));
    end
    cov.hit("pwm_duty"); cov.hit("pwm_pol"); cov.hit("pinmux_pwm"); wr(A("timer.pwm_ctrl"), 0);
    // ---- I2C to the EEPROM through pads 6 and 7
    wr(A("pinmux.func_hi"), 32'h3300); wr(A("i2c.presc"), 4); wr(A("i2c.ctrl"), 3); cov.hit("pinmux_i2c");
    for (int r = 0; r < 2; r++) begin
      bit [7:0] base = r ? 8'h80 : 8'h10; bit [7:0] data [16];
      stretch_en = r;
      foreach (data[k]) data[k] = $urandom;
      i2c(5'b00001, 0, rx, nack); i2c(5'b00100, 8'hA0, rx, nack); chk(!nack, "eeprom address ack");
      i2c(5'b00100, base, rx, nack); foreach (data[k]) begin i2c(5'b00100, data[k], rx, nack); chk(!nack, "data ack"); end
      i2c(5'b00010, 0, rx, nack);
      foreach (data[k]) chk(eep[base + k] == data[k], $sformatf("eeprom write %0d", k));
      cov.hit("i2c_write");
      i2c(5'b00001, 0, rx, nack); i2c(5'b00100, 8'hA0, rx, nack); i2c(5'b00100, base, rx, nack);
      i2c(5'b00001, 0, rx, nack); cov.hit("i2c_repeated_start"); i2c(5'b00100, 8'hA1, rx, nack); chk(!nack, "read address ack");
      foreach (data[k]) begin i2c(k == 15 ? 5'b11000 : 5'b01000, 0, rx, nack); chk(rx == data[k], $sformatf("eeprom read %0d: %02h != %02h", k, rx, data[k])); end
      i2c(5'b00010, 0, rx, nack); cov.hit("i2c_read");
    end
    if (stretches > 0) cov.hit("i2c_stretch");
    i2c(5'b00001, 0, rx, nack); i2c(5'b00100, 8'hB0, rx, nack); chk(nack, "wrong address is NACKed"); i2c(5'b00010, 0, rx, nack);
    cov.hit("i2c_nack"); wr(A("i2c.ctrl"), 0);
    // ---- RTC across the clock-domain bridge, two clock ratios
    for (int r = 0; r < 2; r++) begin
      prtc = r ? 371.0 : 37.3;
      wr(A("rtc.presc"), 3); wr(A("rtc.set"), 1000); wr(A("rtc.cmd"), 1); wr(A("rtc.ctrl"), 1);   // 4 RTC clocks per second
      rd(A("rtc.time"), d, e); n0 = d;
      repeat (40) @(posedge clk_rtc); rd(A("rtc.time"), d, e);
      chk(d >= n0 + 9 && d <= n0 + 12, $sformatf("rtc counted %0d s in 10 s", d - n0));
      n0 = d + 12; wr(A("rtc.alarm"), n0); wr(A("rtc.ctrl"), 3);
      wait (irq_rtc); rd(A("rtc.time"), d, e); chk(d >= n0 && d <= n0 + 1, $sformatf("alarm at %0d, set for %0d", d, n0));
      rd(A("rtc.status"), d, e); chk(d[0], "alarm status"); wr(A("rtc.status"), 1); wr(A("rtc.ctrl"), 0);
      repeat (20) @(posedge clk_rtc); chk(!irq_rtc, "alarm cleared");
    end
    cov.hit("rtc_count"); cov.hit("rtc_alarm"); cov.hit("rtc_cdc_ratio"); prtc = 37.3;
    // ---- pin mux against a reference table
    for (int n = 0; n < 300; n++) begin
      bit [3:0] f [8]; bit [7:0] eo, eoe;
      foreach (f[k]) f[k] = 4'($urandom_range(4));
      wr(A("pinmux.func_lo"), {16'd0, f[3], f[2], f[1], f[0]}); wr(A("pinmux.func_hi"), {16'd0, f[7], f[6], f[5], f[4]});
      gpio_o = $urandom; gpio_oe = $urandom; uart_tx = $urandom; sck = $urandom; mosi = $urandom; cs_n = $urandom; ext_in = $urandom;
      #1;
      for (int k = 0; k < 8; k++) begin
        eo[k] = gpio_o[k]; eoe[k] = gpio_oe[k];
        case (f[k])
          1: begin eo[k] = uart_tx; eoe[k] = k == 0; end
          2: begin eo[k] = k == 2 ? sck : k == 3 ? mosi : cs_n; eoe[k] = k inside {2, 3, 5}; end
          3: begin eo[k] = 0; eoe[k] = k == 6 ? dut.scl_oe : k == 7 ? dut.sda_oe : 0; end
          4: begin eo[k] = dut.pwm[k % 4]; eoe[k] = 1; end
          default: ;
        endcase
        if (k != 6 && k != 7) begin chk(pad_o[k] == eo[k] && pad_oe[k] == eoe[k], $sformatf("pad %0d function %0d", k, f[k])); end
      end
      chk(uart_rx == (f[1] == 1 ? pad_i[1] : 1'b1) && miso == (f[4] == 2 ? pad_i[4] : 1'b0), "pinmux inputs");
      foreach (f[k]) case (f[k]) 0: cov.hit("pinmux_gpio"); 1: cov.hit("pinmux_uart"); 2: cov.hit("pinmux_spi"); 3: cov.hit("pinmux_i2c"); default: cov.hit("pinmux_pwm"); endcase
    end
`ifdef ATLAS_PA_SIM
    // ---- power-aware: switch the RTC domain off with an alarm pending, access it, switch it on again
    wr(A("rtc.presc"), 1); wr(A("rtc.set"), 0); wr(A("rtc.cmd"), 1); wr(A("rtc.alarm"), 2); wr(A("rtc.ctrl"), 3);
    wait (irq_rtc); wr(A("rtc.status"), 1); wr(A("rtc.ctrl"), 0);
    @(negedge clk); sleep_req = 1; @(negedge clk); sleep_req = 0; wait (asleep); sb.rtc_off = 1;
    repeat (300) @(posedge clk);
    for (int k = 0; k < 5; k++) begin rd(A("rtc.time"), d, e); chk(e, "access to an unpowered RTC errors"); end
    cov.hit("pa_off_access");
    @(negedge clk); wake_req = 1; @(negedge clk); wake_req = 0; wait (!iso); repeat (20) @(posedge clk_rtc); sb.rtc_off = 0;
    rm.reset();                                            // the domain lost its state: the mirror goes back to reset
    rd(A("rtc.ctrl"), d, e); chk(d == 0 && !e, "RTC registers back at reset values after power-up");
    rd(A("rtc.time"), d, e); chk(d == 0, "RTC time lost (no retention): software reloads it");
    cov.hit("pa_restore");
    $display("PA raw RTC interrupt high for %0d clocks while off; isolated interrupt high for %0d", raw_irq_off, iso_irq_off);
    chk(iso_irq_off == 0, "isolation held the interrupt at 0 while the domain was off");
`endif
    repeat (50) @(posedge clk);
    void'(cov.pct(got, all)); cov.missing();
    $display("PERIPH scoreboard %0d transfers checked, %0d errors; functional coverage %0d / %0d bins (%.1f %%)", sb.checks, sb.errors, got, all, 100.0 * got / all);
    chk(sb.errors == 0, "scoreboard");
    if (fails == 0) $display("PERIPH PASS: %0d checks, 0 failures", checks); else $display("PERIPH FAIL: %0d of %0d", fails, checks);
    $finish;
  end
endmodule
