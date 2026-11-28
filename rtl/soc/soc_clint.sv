// soc_clint.sv : part of the Volume 6 SoC (split from soc_periph.sv; one module per file).
// ---------------------------------------------------------------- CLINT (SiFive layout, = ACLINT MSWI + MTIMER)
//   0x0000 + 4h  msip[h]        0x4000 + 8h  mtimecmp[h] (lo, hi)        0xBFF8  mtime (lo, hi)
module soc_clint #(parameter int N = 2) (
  input  logic clk, rst_n, psel, penable, pwrite, input logic [31:0] paddr, pwdata, input logic [3:0] pstrb,
  output logic [31:0] prdata, output logic [N-1:0] msip, mtip, output logic [63:0] mtime);
  logic [63:0] cmp [N];
  wire [15:0] off = paddr[15:0];
  wire wr = psel && penable && pwrite;
  always_comb begin
    prdata = '0;
    for (int h = 0; h < N; h++) begin
      if (off == 16'(4 * h)) prdata = {31'b0, msip[h]};
      if (off == 16'(16'h4000 + 8 * h)) prdata = cmp[h][31:0];
      if (off == 16'(16'h4004 + 8 * h)) prdata = cmp[h][63:32];
    end
    if (off == 16'hBFF8) prdata = mtime[31:0];
    if (off == 16'hBFFC) prdata = mtime[63:32];
  end
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin msip <= '0; mtime <= '0; for (int h = 0; h < N; h++) cmp[h] <= '1; end
    else begin
      mtime <= mtime + 64'd1;
      if (wr) begin
        for (int h = 0; h < N; h++) begin
          if (off == 16'(4 * h) && pstrb[0]) msip[h] <= pwdata[0];
          if (off == 16'(16'h4000 + 8 * h)) cmp[h][31:0]  <= pwdata;
          if (off == 16'(16'h4004 + 8 * h)) cmp[h][63:32] <= pwdata;
        end
        if (off == 16'hBFF8) mtime[31:0]  <= pwdata;
        if (off == 16'hBFFC) mtime[63:32] <= pwdata;
      end
    end
  always_comb for (int h = 0; h < N; h++) mtip[h] = mtime >= cmp[h];
endmodule

