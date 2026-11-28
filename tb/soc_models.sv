// soc_models.sv : board-level models around the SoC (Volume 6 testbench).
//
//   spi_flash_model  SPI NOR flash, the command set of the Winbond W25Q series (JEDEC ID EF 40 14 = W25Q80, 1 MiB):
//                    03 READ, 0B FAST READ (8 dummy clocks), 9F JEDEC ID, 05 READ STATUS-1 (BUSY, WEL),
//                    06 WRITE ENABLE, 04 WRITE DISABLE, 02 PAGE PROGRAM (256-byte page, wraps; NOR: bits only 1 -> 0),
//                    20 SECTOR ERASE (4 KiB), D8 BLOCK ERASE (64 KiB), C7/60 CHIP ERASE, AB RELEASE POWER-DOWN.
//                    35 READ STATUS-2, 31 WRITE STATUS-2 (QE = bit 1, needs WREN), 6B QUAD OUTPUT FAST READ
//                    (needs QE: command and address on IO0, 8 dummy clocks, then 4 bits per clock on IO3-IO0).
//                    SPI modes 0 and 3: MOSI sampled on SCK rising, MISO changes on SCK falling. Program/erase
//                    start when CS# rises, need WEL, and keep BUSY for T_PP / T_SE clocks; while BUSY every
//                    command except 05 is ignored. Protocol errors (a command while busy, a write without WEL,
//                    an unknown opcode) are counted and printed at the end.
//   uart_model       a terminal on the UART pins, 8N1 at BIT clocks per bit: prints what the SoC sends, flags
//                    framing errors, and sends a string to the SoC's RX pin.

module spi_flash_model #(parameter int WORDS = 1 << 18, parameter int T_PP = 3000, parameter int T_SE = 12000) (
  input logic clk, sck, cs_n, mosi, output logic [3:0] dq, output logic [3:0] dq_oe);
  logic miso; logic qe = 0, quad = 0, q_lo = 0; logic [7:0] q_byte; logic [3:0] q_nib;
  assign dq = quad ? q_nib : {2'b00, miso, 1'b0};
  assign dq_oe = cs_n ? 4'b0000 : quad ? 4'b1111 : 4'b0010;
  logic [31:0] words [WORDS];
  localparam int BYTES = WORDS * 4;
  function automatic logic [7:0] rd8(input int a); a = a % BYTES; return words[a >> 2][8*(a & 3) +: 8]; endfunction
  task automatic wr8(input int a, input logic [7:0] v); a = a % BYTES; words[a >> 2][8*(a & 3) +: 8] = v; endtask

  logic [7:0] cmd, in_b, out_sh; int nbit, nbyte, addr, out_bit; logic [23:0] a24;
  logic wel = 0; int busy = 0; int errors = 0, n_reads = 0, n_prog = 0, n_erase = 0;
  logic [7:0] page [256]; int page_n, page_start;

  initial miso = 1'b0;
  always @(negedge cs_n) begin nbit = 0; nbyte = 0; out_bit = 8; page_n = 0; end
  always @(posedge clk) if (busy > 0) busy--;

  function automatic logic [7:0] status1(); return {6'b0, wel, busy > 0}; endfunction

  always @(posedge sck) if (!cs_n && !quad) begin
    in_b = {in_b[6:0], mosi}; nbit++;
    if (nbit == 8) begin
      nbit = 0;
      if (nbyte == 0) begin
        cmd = in_b;
        if (busy > 0 && cmd != 8'h05) begin errors++; $display("FLASH: command %02x while busy", cmd); cmd = 8'hFF; end
        unique case (cmd)
          8'h9F: begin out_sh = 8'hEF; out_bit = 0; end
          8'h05: begin out_sh = status1(); out_bit = 0; end
          8'h35: begin out_sh = {6'b0, qe, 1'b0}; out_bit = 0; end
          8'h6B: if (!qe) begin errors++; $display("FLASH: quad read 6B with QE = 0"); cmd = 8'hFF; end
          8'h03, 8'h0B, 8'h02, 8'h20, 8'hD8, 8'h06, 8'h04, 8'hC7, 8'h60, 8'hAB, 8'hFF, 8'h31: ;
          default: begin errors++; $display("FLASH: unknown command %02x", cmd); end
        endcase
      end else begin
        unique case (cmd)
          8'h9F: begin out_sh = nbyte == 1 ? 8'h40 : nbyte == 2 ? 8'h14 : 8'h00; out_bit = 0; end
          8'h05: begin out_sh = status1(); out_bit = 0; end
          8'h35: begin out_sh = {6'b0, qe, 1'b0}; out_bit = 0; end
          8'h31: if (nbyte == 1) begin if (!wel) begin errors++; $display("FLASH: write status-2 without WREN"); end
                                    else begin qe = in_b[1]; wel = 0; end end
          8'h6B: begin
            if (nbyte <= 3) a24 = {a24[15:0], in_b};
            if (nbyte == 3) addr = int'(a24);
            if (nbyte == 4) begin quad = 1; q_byte = rd8(addr); addr++; q_lo = 0; n_reads++; end   // dummy byte done
          end
          8'h03, 8'h0B, 8'h02, 8'h20, 8'hD8: begin
            if (nbyte <= 3) a24 = {a24[15:0], in_b};
            if (nbyte == 3) addr = int'(a24);
            if (cmd == 8'h03 && nbyte >= 3) begin out_sh = rd8(addr); addr++; out_bit = 0; n_reads++; end
            if (cmd == 8'h0B && nbyte >= 4) begin out_sh = rd8(addr); addr++; out_bit = 0; n_reads++; end
            if (cmd == 8'h02 && nbyte >= 4) begin
              if (page_n == 0) page_start = addr;
              page[(addr + page_n) & 255] = in_b; page_n = page_n < 256 ? page_n + 1 : 256;
            end
          end
          default: ;
        endcase
      end
      nbyte++;
    end
  end
  always @(negedge sck) if (!cs_n && out_bit < 8) begin miso = out_sh[7 - out_bit]; out_bit++; end
  // quad data: a nibble per falling edge, high nibble first
  always @(negedge sck) if (!cs_n && quad) begin
    if (!q_lo) begin q_nib = q_byte[7:4]; q_lo = 1; end
    else begin q_nib = q_byte[3:0]; q_lo = 0; q_byte = rd8(addr); addr++; n_reads++; end
  end
  always @(posedge cs_n) begin
    miso = 1'b0; quad = 0;
    if (nbyte >= 1 && nbit == 0) unique case (cmd)
      8'h06: wel = 1;
      8'h04: wel = 0;
      8'h02: if (!wel) begin errors++; $display("FLASH: page program without WREN"); end
             else if (nbyte >= 5) begin
               for (int i = 0; i < page_n; i++) begin
                 automatic int a = (page_start & ~255) | ((page_start + i) & 255);
                 wr8(a, rd8(a) & page[a & 255]);
               end
               wel = 0; busy = T_PP; n_prog++;
             end
      8'h20, 8'hD8: if (!wel) begin errors++; $display("FLASH: erase without WREN"); end
             else if (nbyte == 4) begin
               automatic int sz = cmd == 8'h20 ? 4096 : 65536;
               for (int i = 0; i < sz; i++) wr8((addr & ~(sz - 1)) + i, 8'hFF);
               wel = 0; busy = T_SE; n_erase++;
             end
      8'hC7, 8'h60: if (!wel) begin errors++; $display("FLASH: chip erase without WREN"); end
             else begin for (int i = 0; i < WORDS; i++) words[i] = '1; wel = 0; busy = T_SE * 4; n_erase++; end
      default: ;
    endcase
  end
  final $display("FLASH: %0d bytes read, %0d page programs, %0d erases, %0d protocol errors", n_reads, n_prog, n_erase, errors);
endmodule

module uart_model #(parameter int BIT = 16) (input logic clk, input logic tx, output logic rx);
  function automatic bit idle(); return st == 0 && ts == 0; endfunction
  // receive (the SoC's TX)
  int st = 0, cnt = 0, bitn = 0; logic [7:0] sh; int framing = 0, nchar = 0; bit idle_seen = 0;
  always @(posedge clk) begin
    if (tx === 1'b1) idle_seen = 1;                       // ignore the line until it has idled high (out of reset)
    if (!idle_seen) ;
    else if (st == 0) begin if (!tx) begin st = 1; cnt = BIT + BIT / 2; bitn = 0; end end       // start: middle of bit 0
    else if (st == 1) begin
      if (--cnt == 0) begin
        if (bitn < 8) begin sh[bitn] = tx; bitn++; cnt = BIT; end
        else begin
          if (!tx) begin framing++; $display("\nUART: framing error"); end
          else begin $write("%c", sh); $fflush(); nchar++; if (!armed && sh == trig) begin armed = 1; at_clk = int'(now) + gap; end end
          st = 2; cnt = BIT / 2;                          // wait to the end of the stop bit, then look for a start
        end
      end
    end else if (--cnt <= 0) st = 0;
  end
  // transmit (the SoC's RX): send(s, at, gap) queues a string
  string q; int qi = 0, at_clk = 0, gap = 0; longint now = 0; byte trig = 0; bit armed = 1;
  int ts = 0, tcnt = 0, tbit = 0; logic [9:0] frame;
  initial rx = 1'b1;
  // send s from clock `at`, `g` clocks between characters; with t != 0, start only after the SoC has sent the
  // character t (a prompt), so the test does not depend on how long the boot takes
  task automatic send(input string s, input int at, input int g, input byte t = 0);
    q = s; qi = 0; at_clk = at; gap = g; trig = t; armed = t == 0;
  endtask
  always @(posedge clk) begin
    now++;
    if (ts == 0) begin
      if (armed && qi < q.len() && now >= at_clk) begin frame = {1'b1, q[qi], 1'b0}; ts = 1; tbit = 0; tcnt = BIT; rx <= 1'b0; qi++; end
    end else if (--tcnt == 0) begin
      tbit++;
      if (tbit == 10) begin ts = 0; rx <= 1'b1; at_clk = int'(now) + gap; end
      else begin rx <= frame[tbit]; tcnt = BIT; end
    end
  end
  final if (framing != 0) $display("UART: %0d framing errors", framing);
endmodule
