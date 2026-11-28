// soc_uart.sv : NS16550A-compatible UART (Volume 6). APB4 slave, one byte register per address
// (reg-shift 0, the layout of QEMU virt, OpenSBI's uart8250 and Linux's 8250 driver), serial TX/RX pins.
//
//   off  read                 write          notes
//   0    RBR (pops RX FIFO)   THR (pushes)   DLL when LCR.DLAB = 1
//   1    IER                  IER            DLM when LCR.DLAB = 1; IER[3:0] = MSI RLSI THRI RDI
//   2    IIR                  FCR            IIR[7:6] = 11 (FIFOs on); FCR: [0] FIFO enable, [1] clear RX, [2] clear TX, [7:6] RX trigger 1/4/8/14
//   3    LCR                  LCR            [1:0] 5-8 data bits, [2] 2 stop bits, [3] parity on, [4] even, [5] stick, [6] break, [7] DLAB
//   4    MCR                  MCR            [4] loopback (TX -> RX inside, the TX pin idles high)
//   5    LSR                  -              [0] DR [1] OE [2] PE [3] FE [4] BI [5] THRE [6] TEMT [7] error in RX FIFO; OE/PE/FE/BI clear on read
//   6    MSR                  -              CTS, DSR, DCD asserted (no modem lines); loopback maps MCR
//   7    SCR                  SCR
//
// Baud: one bit = 16 ticks, one tick every DIV = {DLM,DLL} clocks (0 counts as 1). Reset DIV = 1 (16 clocks per
// bit): a simulation-friendly value; software (OpenSBI, the boot ROM) programs the real divisor.
// RX: 2-flop synchroniser, start bit confirmed at mid-bit (tick 8), data/parity/stop sampled at mid-bit.
// Interrupt identification, highest priority first (IIR[3:0]): 6 line status, 4 RX data at trigger, C RX
// timeout (data below the trigger and no RX activity or RBR read for 4 character times), 2 THR empty, 1 none.
// THRE interrupt: armed when the TX FIFO becomes empty or IER.THRI is set with it empty; cleared by a THR
// write or by reading IIR while it reports 2 (16550 behaviour, what Linux's 8250 driver relies on).
module soc_uart #(parameter int DEPTH = 16) (
  input  logic        clk, rst_n,
  input  logic        psel, penable, pwrite,
  input  logic [31:0] paddr, pwdata,
  input  logic [3:0]  pstrb,
  output logic [31:0] prdata,
  output logic        pready, pslverr,
  output logic        irq,
  output logic        tx,             // serial out (idle high)
  input  logic        rx              // serial in (asynchronous)
);
  localparam int AW = $clog2(DEPTH);
  assign pready = 1'b1; assign pslverr = 1'b0;

  logic [7:0] ier, lcr, mcr, scr, dll, dlm;
  logic [1:0] rxtrig;
  wire        dlab = lcr[7];
  wire        loop = mcr[4];
  wire [1:0]  boff = paddr[1:0];
  wire        acc  = psel && penable;
  // byte write enables per register: APB PSTRB selects the byte lane, PADDR[2] the word
  function automatic logic we(input int r);
    return acc && pwrite && paddr[2] == r[2] && pstrb[r[1:0]];
  endfunction
  wire rd_rbr = acc && !pwrite && !paddr[2] && boff == 2'd0 && !dlab;
  wire rd_iir = acc && !pwrite && !paddr[2] && boff == 2'd2;
  wire rd_lsr = acc && !pwrite &&  paddr[2] && boff == 2'd1;
  wire wr_thr = we(0) && !dlab;
  wire wr_fcr = we(2);

  // ---------------- baud tick (16x) ----------------
  logic [15:0] bcnt; logic tick;
  wire  [15:0] div = {dlm, dll} == 16'd0 ? 16'd1 : {dlm, dll};
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin bcnt <= '0; tick <= 1'b0; end
    else if (bcnt >= div - 16'd1) begin bcnt <= '0; tick <= 1'b1; end
    else begin bcnt <= bcnt + 16'd1; tick <= 1'b0; end

  // frame format
  wire [3:0] nbits  = 4'd5 + {2'b0, lcr[1:0]};
  wire       par_on = lcr[3];
  function automatic logic parity(input logic [7:0] d, input logic [3:0] n);
    logic p; p = 1'b0;
    for (int i = 0; i < 8; i++) if (i < int'(n)) p ^= d[i];
    // even parity: the parity bit makes the count of ones even; odd: odd. Stick parity: forced 0/1.
    if (lcr[5]) return !lcr[4];
    return lcr[4] ? p : !p;
  endfunction

  // ---------------- TX FIFO and shifter ----------------
  logic [7:0]  txf [DEPTH];
  logic [AW:0] txn; logic [AW-1:0] txh, txt;
  logic        tx_busy, tx_line;
  logic [10:0] tx_sh;                 // frame bits still to send, LSB first
  logic [3:0]  tx_left, tx_tk;        // bits left, ticks into the current bit
  wire         tx_pop = !tx_busy && txn != 0 && tick;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin txn <= '0; txh <= '0; txt <= '0; tx_busy <= 1'b0; tx_line <= 1'b1; tx_sh <= '1; tx_left <= '0; tx_tk <= '0; end
    else begin
      if (wr_fcr && pwdata[16 + 2]) begin txn <= '0; txh <= '0; txt <= '0; end
      else begin
        if (wr_thr && txn != (AW+1)'(DEPTH)) begin txf[txt] <= pwdata[7:0]; txt <= txt + 1'b1; end
        if (tx_pop) txh <= txh + 1'b1;
        txn <= txn + ((wr_thr && txn != (AW+1)'(DEPTH)) ? 1 : 0) - (tx_pop ? 1 : 0);
      end
      if (tx_pop) begin
        // start bit, data (nbits), optional parity, 1 or 2 stop bits; built as an LSB-first vector
        automatic logic [7:0] d = txf[txh];
        automatic logic [10:0] f = '1;
        automatic int n = int'(nbits);
        f[0] = 1'b0;
        for (int i = 0; i < 8; i++) if (i < n) f[1 + i] = d[i];
        if (par_on) f[1 + n] = parity(d, nbits);
        tx_sh <= f; tx_busy <= 1'b1; tx_tk <= '0;
        tx_left <= 4'(1 + n + (par_on ? 1 : 0) + (lcr[2] ? 2 : 1));
        tx_line <= 1'b0;
      end else if (tx_busy && tick) begin
        if (tx_tk == 4'd15) begin
          tx_tk <= '0;
          if (tx_left == 4'd1) begin tx_busy <= 1'b0; tx_line <= 1'b1; end
          else begin tx_left <= tx_left - 4'd1; tx_sh <= {1'b1, tx_sh[10:1]}; tx_line <= tx_sh[1]; end
        end else tx_tk <= tx_tk + 4'd1;
      end
    end
  assign tx = loop ? 1'b1 : (tx_line && !lcr[6]);      // LCR[6]: send break (line held low)

  // ---------------- RX sampler ----------------
  logic [1:0] rs; logic rxs;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) rs <= 2'b11; else rs <= {rs[0], loop ? (tx_line && !lcr[6]) : rx};
  assign rxs = rs[1];
  logic       rx_busy; logic [3:0] rx_tk, rx_bit; logic [7:0] rx_d; logic rx_p;
  logic       rx_push; logic [10:0] rx_word;              // {BI, FE, PE, data}
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin rx_busy <= 1'b0; rx_tk <= '0; rx_bit <= '0; rx_d <= '0; rx_p <= 1'b0; rx_push <= 1'b0; rx_word <= '0; end
    else begin
      rx_push <= 1'b0;
      if (tick) begin
        if (!rx_busy) begin
          if (!rxs) begin rx_busy <= 1'b1; rx_tk <= 4'd1; rx_bit <= '0; rx_d <= '0; end
        end else begin
          rx_tk <= rx_tk + 4'd1;
          if (rx_tk == 4'd7) begin                          // mid-bit
            if (rx_bit == 4'd0) begin if (rxs) rx_busy <= 1'b0; end     // false start: a glitch
            else if (rx_bit <= nbits) rx_d[rx_bit - 4'd1] <= rxs;
            else if (par_on && rx_bit == nbits + 4'd1) rx_p <= rxs;
            else begin                                       // stop bit
              automatic logic fe = !rxs;
              automatic logic pe = par_on && (rx_p != parity(rx_d, nbits));
              automatic logic bi = fe && rx_d == 8'h00 && (!par_on || !rx_p);
              rx_word <= {bi, fe, pe, rx_d}; rx_push <= 1'b1; rx_busy <= 1'b0;
            end
            rx_bit <= rx_bit + 4'd1;
          end
        end
      end
    end

  // ---------------- RX FIFO ----------------
  logic [10:0] rxf [DEPTH];
  logic [AW:0] rxn; logic [AW-1:0] rxh, rxt;
  logic        oe;                   // overrun: a character arrived with the FIFO full
  wire         rx_pop = rd_rbr && rxn != 0;
  logic [AW:0] nerr;                 // characters in the FIFO with an error flag
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin rxn <= '0; rxh <= '0; rxt <= '0; oe <= 1'b0; nerr <= '0; end
    else begin
      if (wr_fcr && pwdata[16 + 1]) begin rxn <= '0; rxh <= '0; rxt <= '0; nerr <= '0; end
      else begin
        automatic logic push = rx_push && rxn != (AW+1)'(DEPTH);
        if (push) begin rxf[rxt] <= rx_word; rxt <= rxt + 1'b1; end
        if (rx_pop) rxh <= rxh + 1'b1;
        rxn <= rxn + (push ? 1 : 0) - (rx_pop ? 1 : 0);
        nerr <= nerr + ((push && |rx_word[10:8]) ? 1 : 0) - ((rx_pop && |rxf[rxh][10:8]) ? 1 : 0);
      end
      if (rx_push && rxn == (AW+1)'(DEPTH)) oe <= 1'b1;
      else if (rd_lsr) oe <= 1'b0;
    end
  wire [10:0] head = rxf[rxh];
  logic       hd_seen;               // LSR was read since this head character arrived: its PE/FE/BI are cleared
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) hd_seen <= 1'b0;
    else if (rx_pop || (wr_fcr && pwdata[17])) hd_seen <= 1'b0;
    else if (rd_lsr) hd_seen <= 1'b1;
  wire        hd_ok = rxn != 0 && !hd_seen;
  wire [7:0] lsr = {nerr != 0, txn == 0 && !tx_busy, txn == 0,
                    hd_ok && head[10], hd_ok && head[9], hd_ok && head[8],
                    oe, rxn != 0};

  // ---------------- interrupts ----------------
  logic       thre_ip, tx_was_empty;
  logic [11:0] tmo;                  // RX timeout counter in ticks (4 characters ~ 4 x 10 x 16)
  wire        trig_hit = rxn >= (rxtrig == 2'd0 ? 1 : rxtrig == 2'd1 ? 4 : rxtrig == 2'd2 ? 8 : 14);
  wire        to_ip = rxn != 0 && tmo >= 12'd640;
  logic [3:0] iid;
  always_comb begin
    if      (ier[2] && (lsr[1] || lsr[2] || lsr[3] || lsr[4])) iid = 4'h6;
    else if (ier[0] && trig_hit)                               iid = 4'h4;
    else if (ier[0] && to_ip)                                  iid = 4'hC;
    else if (ier[1] && thre_ip)                                iid = 4'h2;
    else                                                       iid = 4'h1;
  end
  assign irq = iid != 4'h1;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin thre_ip <= 1'b0; tx_was_empty <= 1'b1; tmo <= '0; end
    else begin
      tx_was_empty <= txn == 0;
      if (wr_thr || (rd_iir && iid == 4'h2)) thre_ip <= 1'b0;
      else if ((txn == 0 && !tx_was_empty) || (we(1) && !dlab && pwdata[9] && !ier[1] && txn == 0)) thre_ip <= 1'b1;
      if (rx_push || rx_pop || rxn == 0) tmo <= '0; else if (tick && tmo != 12'hFFF) tmo <= tmo + 12'd1;
    end

  // ---------------- registers ----------------
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin ier <= '0; lcr <= 8'h03; mcr <= '0; scr <= '0; dll <= 8'd1; dlm <= '0; rxtrig <= '0; end
    else begin
      if (we(0) && dlab) dll <= pwdata[7:0];
      if (we(1)) begin if (dlab) dlm <= pwdata[15:8]; else ier <= {4'b0, pwdata[11:8]}; end
      if (wr_fcr) rxtrig <= pwdata[23:22];
      if (we(3)) lcr <= pwdata[31:24];
      if (we(4)) mcr <= {3'b0, pwdata[4:0]};
      if (we(7)) scr <= pwdata[31:24];
    end
  wire [7:0] msr = loop ? {mcr[3], mcr[2], mcr[0], mcr[1], 4'b0} : 8'hB0;
  wire [7:0] iir = {2'b11, 2'b00, iid};
  always_comb
    if (!paddr[2]) prdata = {lcr, iir, dlab ? dlm : ier, dlab ? dll : head[7:0]};
    else           prdata = {scr, msr, lsr, mcr};
endmodule
