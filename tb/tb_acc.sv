// tb_acc.sv : acc_systolic (N = 8) against numpy. tools/acc/acc.py writes the tiles (A and B, int8) and checks
// the products this testbench writes, element by element.
`timescale 1ns/1ps
module tb_acc;
  localparam int N = 8, NT = 200;
  logic clk = 0, rst_n = 0, clear = 0, en = 0;
  always #5 clk = ~clk;
  logic signed [N-1:0][7:0] a_col, b_row;
  logic signed [N-1:0][N-1:0][31:0] c;
  acc_systolic #(.N(N)) dut (.*);
  logic [7:0] mem [0:2000000];
  initial begin
    integer f, k, p, cyc;
    longint busy = 0, macs = 0;
    $readmemh("build/acc/tiles.hex", mem);
    f = $fopen("build/acc/out.txt", "w");
    repeat (3) @(posedge clk); rst_n = 1; @(negedge clk);
    p = 0;
    for (int t = 0; t < NT; t++) begin
      k = int'(mem[p]); p++;                      // K for this tile, then A (N x K, row-major), then B (K x N)
      clear = 1; @(negedge clk); clear = 0;
      for (int kk = 0; kk < k; kk++) begin
        en = 1;
        for (int i = 0; i < N; i++) a_col[i] = mem[p + i * k + kk];
        for (int j = 0; j < N; j++) b_row[j] = mem[p + N * k + kk * N + j];
        @(negedge clk);
      end
      en = 0; a_col = '0; b_row = '0;
      repeat (2 * N - 1) @(negedge clk);           // drain: the last pair reaches PE (N-1, N-1) after 2N-2 clocks
      busy += k + 2 * N - 1 + 1; macs += longint'(k) * N * N;
      p += 2 * N * k;
      for (int i = 0; i < N; i++) begin
        for (int j = 0; j < N; j++) $fwrite(f, "%0d ", c[i][j]);
        $fwrite(f, "\n");
      end
    end
    $fwrite(f, "CYCLES %0d MACS %0d\n", busy, macs);
    $fclose(f); $display("ACC done: %0d tiles, %0d clocks, %0d MACs", NT, busy, macs); $finish;
  end
endmodule
