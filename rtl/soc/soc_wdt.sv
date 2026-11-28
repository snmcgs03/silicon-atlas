// soc_wdt.sv : two-stage watchdog timer (Volume 6). APB4 slave at 0x1009_0000 (slot 9), PLIC source 5.
//
//   0x00 CTRL    [0] EN  count down   [1] RSTEN  the second expiry resets the SoC   [31] LOCK (CTRL and LOAD
//                become read-only until reset; LOCK itself can only be set)
//   0x04 LOAD    reload value in clock cycles (reset 0xFFFF_FFFF)
//   0x08 COUNT   current count (read-only)
//   0x0C KICK    write 0x5A5A_5A5A: COUNT = LOAD and the first-stage flag clears; any other value is ignored
//   0x10 STATUS  [0] BITE1: the counter reached 0 once (interrupt; write 1 to clear, which, like a kick,
//                services the watchdog: the next expiry is a first expiry again)
//
// First expiry: BITE1 = 1 (interrupt) and the counter reloads, giving software one more period to kick.
// Second expiry with BITE1 still set: if RSTEN, wdt_reset pulses for one clock (the SoC reset controller
// resets everything) — the classic "interrupt, then bite" watchdog of microcontrollers and application SoCs.
module soc_wdt (
  input  logic        clk, rst_n,
  input  logic        psel, penable, pwrite,
  input  logic [31:0] paddr, pwdata,
  output logic [31:0] prdata,
  output logic        pready, pslverr,
  output logic        irq,
  output logic        wdt_reset
);
  localparam logic [31:0] KICK_KEY = 32'h5A5A_5A5A;
  logic en, rsten, lock, bite1;
  logic [31:0] load, count;
  wire wr = psel && penable && pwrite;
  assign pready = 1'b1; assign pslverr = 1'b0;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin en <= 1'b0; rsten <= 1'b0; lock <= 1'b0; bite1 <= 1'b0; load <= '1; count <= '1; wdt_reset <= 1'b0; end
    else begin
      wdt_reset <= 1'b0;
      if (wr && paddr[4:2] == 3'd3 && pwdata == KICK_KEY) begin count <= load; bite1 <= 1'b0; end
      else if (en) begin
        if (count == 32'd0) begin
          count <= load;
          if (!bite1) bite1 <= 1'b1; else if (rsten) wdt_reset <= 1'b1;
        end else count <= count - 32'd1;
      end
      if (wr) unique case (paddr[4:2])
        3'd0: if (!lock) begin en <= pwdata[0]; rsten <= pwdata[1]; lock <= pwdata[31]; end
        3'd1: if (!lock) begin load <= pwdata; count <= pwdata; end
        3'd4: if (pwdata[0]) bite1 <= 1'b0;
        default: ;
      endcase
    end
  always_comb
    unique case (paddr[4:2])
      3'd0: prdata = {lock, 29'b0, rsten, en};
      3'd1: prdata = load;
      3'd2: prdata = count;
      3'd4: prdata = {31'b0, bite1};
      default: prdata = '0;
    endcase
  assign irq = bite1;
endmodule
