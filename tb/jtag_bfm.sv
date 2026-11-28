// jtag_bfm.sv : a JTAG / RISC-V DTM bus-functional model (Volume 6 testbench). Drives the SoC's JTAG pins the
// way OpenOCD does: TAP state machine, IR and DR scans, DMI accesses (IR 0x11; DR = addr[7] data[32] op[2];
// op 1 read, 2 write; the result of an access comes back in the next scan, op 3 = busy: retry after
// dtmcs.dmireset). TCK runs at 1/4 of the system clock (TCK_HALF time units per half period).
module jtag_bfm #(parameter int TCK_HALF = 20) (
  output logic tck, tms, tdi, trst_n,
  input  logic tdo);
  localparam logic [4:0] IR_IDCODE = 5'h01, IR_DTMCS = 5'h10, IR_DMI = 5'h11;
  int unsigned n_scans = 0, n_busy = 0;
  initial begin tck = 1'b0; tms = 1'b1; tdi = 1'b0; trst_n = 1'b0; end

  // one TCK cycle: TMS/TDI set while TCK is low, TDO sampled before the rising edge (the TAP changes it on falling)
  task automatic clock(input logic m, input logic d, output logic o);
    tms = m; tdi = d; #(TCK_HALF); o = tdo; tck = 1'b1; #(TCK_HALF); tck = 1'b0;
  endtask
  task automatic tms_seq(input int n, input logic [15:0] bits);   // LSB first
    logic o; for (int i = 0; i < n; i++) clock(bits[i], 1'b0, o);
  endtask
  task automatic reset();
    trst_n = 1'b0; #(4 * TCK_HALF); trst_n = 1'b1;
    tms_seq(6, 16'b011111);                 // five 1s: Test-Logic-Reset, then 0: Run-Test/Idle
  endtask
  // from Run-Test/Idle; back to Run-Test/Idle
  task automatic scan_ir(input logic [4:0] ir);
    logic o;
    tms_seq(4, 16'b0011);                   // Select-DR, Select-IR, Capture-IR, Shift-IR
    for (int i = 0; i < 5; i++) clock(i == 4, ir[i], o);
    tms_seq(2, 16'b01);                     // Update-IR, Run-Test/Idle
  endtask
  task automatic scan_dr(input int n, input logic [63:0] din, output logic [63:0] dout);
    logic o;
    dout = '0;
    tms_seq(3, 16'b001);                    // Select-DR, Capture-DR, Shift-DR
    for (int i = 0; i < n; i++) begin clock(i == n - 1, din[i], o); dout[i] = o; end
    tms_seq(2, 16'b01);                     // Update-DR, Run-Test/Idle
    tms_seq(8, 16'b0);                      // idle cycles for the DMI access (dtmcs.idle hint)
    n_scans++;
  endtask

  task automatic idcode(output logic [31:0] id);
    logic [63:0] d; scan_ir(IR_IDCODE); scan_dr(32, 64'b0, d); id = d[31:0];
  endtask
  task automatic dtmcs(output logic [31:0] v);
    logic [63:0] d; scan_ir(IR_DTMCS); scan_dr(32, 64'b0, d); v = d[31:0];
  endtask
  task automatic dmireset();
    logic [63:0] d; scan_ir(IR_DTMCS); scan_dr(32, 64'h1 << 16, d); scan_ir(IR_DMI);
  endtask

  // a DMI access: send it, then NOPs until the result is not busy
  task automatic dmi(input logic [6:0] a, input logic [31:0] wd, input logic [1:0] op, output logic [31:0] rd, output logic [1:0] st);
    logic [63:0] d;
    scan_ir(IR_DMI);
    forever begin
      scan_dr(41, {23'b0, a, wd, op}, d);
      scan_dr(41, {23'b0, 7'b0, 32'b0, 2'b00}, d);           // NOP: collects the result
      st = d[1:0]; rd = d[33:2];
      if (st != 2'd3) break;
      n_busy++; dmireset();
    end
  endtask
  task automatic dmi_write(input logic [6:0] a, input logic [31:0] v);
    logic [31:0] r; logic [1:0] st; dmi(a, v, 2'd2, r, st);
    if (st != 0) $display("JTAG: DMI write %02x failed (op %0d)", a, st);
  endtask
  task automatic dmi_read(input logic [6:0] a, output logic [31:0] v);
    logic [1:0] st; dmi(a, 32'b0, 2'd1, v, st);
    if (st != 0) $display("JTAG: DMI read %02x failed (op %0d)", a, st);
  endtask
endmodule
