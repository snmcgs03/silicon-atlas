// soc_spi.sv : SPI NOR flash controller with execute-in-place (XIP) (Volume 6). APB4 slave with two windows:
//
//   registers  0x1004_0000 (slot 8)
//     0x00 CTRL    [15:0] DIV: SCLK = clk / (2 x (DIV+1)) (reset 0: clk/2)   [16] CPOL: 0 = SPI mode 0, 1 = mode 3
//                  [24] XIP enable (reset 1)   [25] XIP uses FAST READ 0x0B + 8 dummy clocks (else READ 0x03)
//                  [26] XIP uses QUAD OUTPUT FAST READ 0x6B: command and address on IO0, 8 dummy clocks, data on
//                       IO0-IO3, 4 bits per clock (the flash's QE bit must be set first: status register 2, bit 1)
//     0x04 CS      [0] 1 = drive CS# low (command mode). While set, XIP reads answer SLVERR.
//     0x08 TXRX    write: send the byte (bits [7:0]) and receive one; read: the last byte received
//     0x0C STATUS  [0] busy   [1] XIP stream open (CS# low, the next sequential word costs only 32 clocks)
//     0x10 IE      [0] interrupt when a command-mode byte completes
//     0x14 IP      [0] that event (write 1 to clear)
//   XIP window 0x2000_0000 - 0x20FF_FFFF (slot 7): 32-bit reads (any size; the bridge always asks for the
//     word), little-endian: byte k of the word comes from flash address A + k. Writes answer SLVERR.
//
// XIP protocol: CS# low, opcode (8), address A[23:0] (24, MSB first), [8 dummy clocks], 32 data clocks
// (8 in quad mode).
// The stream stays open (CS# low) after a read; if the next read is for A + 4 it costs only the 32 data
// clocks (the flash auto-increments). A non-sequential read, a register access or 64 idle clocks closes
// it (CS# high for at least one SCLK period, tSHSL). APB PREADY is held low while the flash is busy.
// XIP_OFFSET: flash address of window offset 0. On a board whose flash also holds the FPGA bitstream (Arty A7:
// up to 4 MiB at address 0) the boot image lives above it, and the window starts there.
module soc_spi #(parameter logic [31:0] XIP_BASE = 32'h2000_0000, parameter logic [23:0] XIP_OFFSET = 24'h0) (
  input  logic        clk, rst_n,
  // APB, register window
  input  logic        r_psel, penable, pwrite,
  input  logic [31:0] paddr, pwdata,
  output logic [31:0] r_prdata,
  output logic        r_pready, r_pslverr,
  // APB, XIP window
  input  logic        x_psel,
  output logic [31:0] x_prdata,
  output logic        x_pready, x_pslverr,
  output logic        irq,
  // the SPI pins
  output logic        sck, cs_n,
  output logic        mosi, mosi_oe,     // IO0: data out; released (high-Z) while quad data comes in
  input  logic [3:0]  dq_i               // IO3..IO0 in; single-line MISO is IO1
);
  wire miso = dq_i[1];
  // ---------------- registers ----------------
  logic [15:0] div; logic cpol, xip_en, xip_fast, xip_quad, cs_man, ie, ip;
  logic [7:0]  rxb;
  // ---------------- shift engine: n bits out MSB first, n bits in ----------------
  logic        eng_busy, eng_start, eng_done, eng_quad, eng_q4;   // eng_q4: this job samples 4 bits per clock
  logic [5:0]  eng_n, eng_left;
  logic [39:0] eng_out, eng_sh;
  logic [31:0] eng_in;
  logic [15:0] hc;                    // half-period counter
  logic        sck_i;                 // internal clock: low in the first half of each bit, high in the second
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin eng_busy <= 1'b0; eng_done <= 1'b0; eng_q4 <= 1'b0; hc <= '0; sck_i <= 1'b0; eng_left <= '0; eng_sh <= '0; eng_in <= '0; end
    else begin
      eng_done <= 1'b0;
      if (eng_start && !eng_busy) begin
        eng_busy <= 1'b1; eng_left <= eng_n; eng_sh <= eng_out; hc <= '0; sck_i <= 1'b0; eng_q4 <= eng_quad;
      end else if (eng_busy) begin
        if (hc == div) begin
          hc <= '0;
          if (!sck_i) begin sck_i <= 1'b1; eng_in <= eng_q4 ? {eng_in[27:0], dq_i} : {eng_in[30:0], miso}; end   // rising: sample
          else begin                                                                  // falling edge: next bit
            sck_i <= 1'b0; eng_sh <= {eng_sh[38:0], 1'b0};
            if (eng_left == 6'd1) begin eng_busy <= 1'b0; eng_done <= 1'b1; end
            eng_left <= eng_left - 6'd1;
          end
        end else hc <= hc + 16'd1;
      end
    end
  assign sck  = eng_busy ? sck_i : cpol;   // mode 0 idles low, mode 3 high; both sample on the rising edge
  assign mosi = eng_sh[39];
  // IO0 turns around at the start of the dummy clocks of a quad read (the flash drives it from their end) and
  // stays released while the quad stream is open
  assign mosi_oe = !(xip_quad && (xs == X_DUMMY || xs == X_DATA || xs == X_RESP || (xs == X_IDLE && open_q)));

  // ---------------- XIP sequencer ----------------
  typedef enum logic [2:0] {X_IDLE, X_GAP, X_CMD, X_DUMMY, X_DATA, X_RESP, X_CLOSE} xst_t;
  xst_t        xs;
  logic        open_q;                // CS# low with a read stream in progress
  logic [23:0] next_a;
  logic [6:0]  idle;
  logic [15:0] gap;
  logic        xcs;                   // XIP drives CS# low
  wire  [23:0] xa = (paddr[23:0] + XIP_OFFSET) & 24'hFF_FFFC;
  wire         xreq = x_psel && penable && !pwrite && xip_en && !cs_man;
  wire         reg_acc = r_psel && penable;
  logic [31:0] xword;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin xs <= X_IDLE; open_q <= 1'b0; next_a <= '0; idle <= '0; xcs <= 1'b0; gap <= '0; xword <= '0; end
    else begin
      unique case (xs)
        X_IDLE: begin
          if (xreq) begin
            idle <= '0;
            if (open_q && xa == next_a) xs <= X_DATA;                       // sequential: data only
            else if (open_q) begin xcs <= 1'b0; open_q <= 1'b0; gap <= '0; xs <= X_GAP; end
            else begin xcs <= 1'b1; xs <= X_CMD; end
          end else if (open_q) begin
            if (reg_acc || cs_man || !xip_en || idle == 7'd64) begin xcs <= 1'b0; open_q <= 1'b0; gap <= '0; xs <= X_CLOSE; end
            else idle <= idle + 7'd1;
          end
        end
        X_GAP: if (gap == {div[14:0], 1'b1} + 16'd1) begin xcs <= 1'b1; xs <= X_CMD; end else gap <= gap + 16'd1;
        X_CMD:   if (eng_done) xs <= (xip_fast || xip_quad) ? X_DUMMY : X_DATA;
        X_DUMMY: if (eng_done) xs <= X_DATA;
        X_DATA:  if (eng_done) begin
                   xword <= {eng_in[7:0], eng_in[15:8], eng_in[23:16], eng_in[31:24]};   // first byte = lowest
                   open_q <= 1'b1; next_a <= xa + 24'd4; xs <= X_RESP;
                 end
        X_RESP:  xs <= X_IDLE;
        X_CLOSE: if (gap == {div[14:0], 1'b1} + 16'd1) xs <= X_IDLE; else gap <= gap + 16'd1;   // CS# high >= 1 SCLK
        default: xs <= X_IDLE;
      endcase
    end
  // the engine's next job
  logic cmd_go;                       // a command-mode byte was written this clock
  logic cmd_run;                      // a command-mode byte is shifting (until RXB holds its answer)
  always_comb begin
    eng_start = 1'b0; eng_n = 6'd8; eng_out = '0; eng_quad = 1'b0;
    if (xs == X_CMD && !eng_busy && !eng_done) begin
      eng_start = 1'b1; eng_n = 6'd32; eng_out = {xip_quad ? 8'h6B : xip_fast ? 8'h0B : 8'h03, xa, 8'h00};
    end else if (xs == X_DUMMY && !eng_busy && !eng_done) begin
      eng_start = 1'b1; eng_n = 6'd8;
    end else if (xs == X_DATA && !eng_busy && !eng_done) begin
      eng_start = 1'b1; eng_n = xip_quad ? 6'd8 : 6'd32; eng_quad = xip_quad;
    end else if (cmd_go) begin
      eng_start = 1'b1; eng_n = 6'd8; eng_out = {pwdata[7:0], 32'b0};
    end
  end
  assign cs_n = !(cs_man || xcs);

  // APB responses. XIP: wait states until the word is in; SLVERR for writes or with the controller busy in
  // command mode. Registers: one wait state while a command-mode byte is still shifting (TXRX write/read).
  assign x_pready  = !x_psel || pwrite || !xip_en || cs_man || xs == X_RESP;
  assign x_pslverr = x_psel && (pwrite || !xip_en || cs_man);
  assign x_prdata  = xword;
  // a register access waits while an XIP stream is open or closing (so CS# goes high between an XIP read and a
  // command) and, for TXRX, while a byte is shifting
  wire   r_busy_hit = reg_acc && (open_q || xs != X_IDLE || (paddr[4:2] == 3'd2 && (eng_busy || cmd_run)));
  assign r_pready  = !r_busy_hit;
  assign r_pslverr = 1'b0;
  assign cmd_go = reg_acc && pwrite && paddr[4:2] == 3'd2 && !r_busy_hit;
  always_comb
    unique case (paddr[4:2])
      3'd0: r_prdata = {5'b0, xip_quad, xip_fast, xip_en, 7'b0, cpol, div};
      3'd1: r_prdata = {31'b0, cs_man};
      3'd2: r_prdata = {24'b0, rxb};
      3'd3: r_prdata = {30'b0, open_q, eng_busy || xs != X_IDLE};
      3'd4: r_prdata = {31'b0, ie};
      3'd5: r_prdata = {31'b0, ip};
      default: r_prdata = '0;
    endcase
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin div <= '0; cpol <= 1'b0; xip_en <= 1'b1; xip_fast <= 1'b0; xip_quad <= 1'b0; cs_man <= 1'b0; ie <= 1'b0; ip <= 1'b0; rxb <= '0; cmd_run <= 1'b0; end
    else begin
      if (reg_acc && pwrite && r_pready) unique case (paddr[4:2])
        3'd0: begin div <= pwdata[15:0]; cpol <= pwdata[16]; xip_en <= pwdata[24]; xip_fast <= pwdata[25]; xip_quad <= pwdata[26]; end
        3'd1: cs_man <= pwdata[0];
        3'd4: ie <= pwdata[0];
        3'd5: if (pwdata[0]) ip <= 1'b0;
        default: ;
      endcase
      if (cmd_go) cmd_run <= 1'b1;
      if (cmd_run && eng_done) begin cmd_run <= 1'b0; rxb <= eng_in[7:0]; ip <= 1'b1; end
    end
  assign irq = ie && ip;
endmodule
