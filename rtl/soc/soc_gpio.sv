// soc_gpio.sv : part of the Volume 6 SoC (split from soc_periph.sv; one module per file).
// ---------------------------------------------------------------- GPIO
//   0x00 IN (read)   0x04 OUT   0x08 OE   0x0C RISE_IE (interrupt on a rising input edge)   0x10 RISE_IP (W1C)
module soc_gpio (
  input  logic clk, rst_n, psel, penable, pwrite, input logic [31:0] paddr, pwdata,
  output logic [31:0] prdata, output logic irq,
  input  logic [31:0] gpio_in, output logic [31:0] gpio_out, gpio_oe);
  logic [31:0] ie, ip, prev;
  wire wr = psel && penable && pwrite;
  always_comb case (paddr[4:2])
    3'd0: prdata = gpio_in; 3'd1: prdata = gpio_out; 3'd2: prdata = gpio_oe; 3'd3: prdata = ie; 3'd4: prdata = ip;
    default: prdata = '0;
  endcase
  assign irq = |(ie & ip);
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin gpio_out <= '0; gpio_oe <= '0; ie <= '0; ip <= '0; prev <= '0; end
    else begin
      prev <= gpio_in;
      ip <= (ip | (gpio_in & ~prev)) & ~((wr && paddr[4:2] == 3'd4) ? pwdata : 32'b0);
      if (wr) case (paddr[4:2]) 3'd1: gpio_out <= pwdata; 3'd2: gpio_oe <= pwdata; 3'd3: ie <= pwdata; default: ; endcase
    end
endmodule

