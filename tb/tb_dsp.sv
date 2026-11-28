// tb_dsp.sv : drives the Volume 7 RTL with the vectors from tools/dsp/gen.py and writes the outputs that
// gen.py check compares with numpy and zlib. FIR and CRC are compared here, bit-exactly.
`timescale 1ns/1ps
module tb_dsp;
  localparam int N = 64, NFR = 40;
  logic clk = 0, rst_n = 0;
  always #5 clk = ~clk;

  // ---------------- FFT
  logic fv, fov; logic signed [15:0] fre, fim, ore, oim; logic [5:0] oidx;
  dsp_fft_sdf #(.N(N), .TWFILE("build/dsp/tw64.hex")) fft (.clk, .rst_n, .in_valid(fv), .in_re(fre), .in_im(fim),
    .out_valid(fov), .out_re(ore), .out_im(oim), .out_idx(oidx));
  logic [31:0] fin [N*NFR];
  // ---------------- FIR
  logic xv, yv; logic signed [15:0] xs; logic signed [35:0] ys;
  dsp_fir #(.NT(16), .CFILE("build/dsp/fir16.hex")) fir (.clk, .rst_n, .in_valid(xv), .x(xs), .out_valid(yv), .y(ys));
  logic [15:0] fx [3000], hcoef [16];
  // ---------------- CORDIC
  logic cv, cov; logic [15:0] cph; logic signed [15:0] cc, cs;
  dsp_cordic cor (.clk, .rst_n, .in_valid(cv), .phase(cph), .out_valid(cov), .cos_o(cc), .sin_o(cs));
  // ---------------- CRC
  logic crc_clr, crc_v; logic [7:0] crc_d; logic [31:0] crc;
  dsp_crc32 crc32 (.clk, .rst_n, .clear(crc_clr), .in_valid(crc_v), .d(crc_d), .crc);

  integer fo, co;
  int nfft = 0, ncor = 0;
  always @(posedge clk) if (rst_n) begin
    if (fov) begin $fwrite(fo, "%0d %0d %0d\n", oidx, ore, oim); nfft++; end
    if (cov) begin $fwrite(co, "%0d %0d %0d\n", ncor, cc, cs); ncor++; end
  end

  initial begin
    int f, ln, err, nm, fir_n, fir_e;
    fv = 0; xv = 0; cv = 0; crc_clr = 0; crc_v = 0; fre = 0; fim = 0; xs = 0; cph = 0; crc_d = 0;
    $readmemh("build/dsp/fft_in.hex", fin); $readmemh("build/dsp/fir_x.hex", fx); $readmemh("build/dsp/fir16.hex", hcoef);
    fo = $fopen("build/dsp/fft_out.txt", "w"); co = $fopen("build/dsp/cordic_out.txt", "w");
    repeat (3) @(posedge clk); rst_n = 1; @(negedge clk);
    // FFT: NFR frames back to back, then one frame of zeros to drain the pipeline
    for (int i = 0; i < N * (NFR + 1); i++) begin
      fv = 1; {fre, fim} = (i < N * NFR) ? fin[i] : 32'h0; @(negedge clk);
    end
    fv = 0;
    // CORDIC: every phase
    for (int i = 0; i < 65536 + 20; i++) begin cv = i < 65536; cph = 16'(i); @(negedge clk); end
    cv = 0;
    // FIR: stream x, compare each output with the direct-form sum computed here from the same taps
    fir_n = 0; fir_e = 0;
    for (int n = 0; n < 3000; n++) begin
      longint acc;
      xv = 1; xs = fx[n]; @(posedge clk); #1;
      acc = 0;
      for (int k = 0; k < 16; k++) if (n - k >= 0) acc += longint'($signed(fx[n-k])) * longint'($signed(hcoef[k]));
      if (yv) begin fir_n++; if (longint'(ys) != acc) fir_e++; end
      @(negedge clk);
    end
    xv = 0;
    // CRC: each message byte by byte, compare with zlib's value from the file
    f = $fopen("build/dsp/crc_in.txt", "r"); nm = 0; err = 0;
    while ($fscanf(f, "%d", ln) == 1) begin
      int b; logic [31:0] exp;
      crc_clr = 1; @(negedge clk); crc_clr = 0;
      for (int i = 0; i < ln; i++) begin void'($fscanf(f, "%h", b)); crc_v = 1; crc_d = 8'(b); @(negedge clk); end
      crc_v = 0; void'($fscanf(f, "%h", exp));
      if (crc !== exp) err++;
      nm++;
    end
    $fclose(fo); $fclose(co);
    begin integer g; g = $fopen("build/dsp/fir_out.txt", "w"); $fwrite(g, "%0d %0d\n", fir_n, fir_e); $fclose(g);
          g = $fopen("build/dsp/crc_out.txt", "w"); $fwrite(g, "%0d %0d\n", nm, err); $fclose(g); end
    $display("DSP fft outputs %0d, cordic outputs %0d, fir %0d/%0d errors, crc %0d messages %0d errors", nfft, ncor, fir_e, fir_n, nm, err);
    $finish;
  end
endmodule
