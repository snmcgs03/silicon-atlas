// dsp_fft_sdf.sv : streaming radix-2 decimation-in-frequency FFT, single-path delay feedback (R2SDF).
// Volume 7, chapter "The FFT in hardware".
//   N points (power of two), one complex sample in per clock, one out per clock, continuous frames.
//   Stage s (s = 0 .. log2N-1) has a delay line of D = N / 2^(s+1) samples:
//     first D samples of each 2D block: stored in the delay line, the delay line's old content (the previous
//       block's "difference" outputs) goes to the next stage;
//     next D samples: butterfly with the delayed sample: sum goes on, difference x twiddle goes into the delay line.
//   Fixed point: W-bit two's-complement I and Q, each butterfly scales by 1/2 (so the output is FFT/N and never
//   overflows); twiddles are TW-bit, from a ROM written by tools/dsp/gen.py (rounded to nearest).
//   Output order: bit-reversed index (as every in-place DIF FFT); out_idx gives the natural frequency index.
module dsp_fft_sdf #(parameter int N = 64, W = 16, TW = 16, parameter string TWFILE = "build/dsp/tw64.hex") (
  input  logic clk, rst_n, in_valid,
  input  logic signed [W-1:0] in_re, in_im,
  output logic out_valid,
  output logic signed [W-1:0] out_re, out_im,
  output logic [$clog2(N)-1:0] out_idx);
  localparam int L = $clog2(N);
  logic [2*TW-1:0] tw_rom [N/2];                     // {cos, sin} of 2*pi*k/N, k = 0 .. N/2-1; W_N^k = cos - j sin
  initial $readmemh(TWFILE, tw_rom);

  for (genvar s = 0; s < L; s++) begin : g_st
    localparam int D = N >> (s + 1);
    localparam int CW = $clog2(2*D+1);
    // this stage's input (the previous stage's output) and output
    logic iv, ov;
    logic signed [W-1:0] ire, iim, ore, oim;
    if (s == 0) begin : g_in assign iv = in_valid; assign ire = in_re; assign iim = in_im; end
    else begin : g_in assign iv = g_st[s-1].ov; assign ire = g_st[s-1].ore; assign iim = g_st[s-1].oim; end
    logic signed [W-1:0] dre [D], dim [D];             // delay line (D = 1 for the last stage)
    logic [CW-1:0] cnt;                                // position in the 2D block
    wire second = cnt >= CW'(D);                            // second half of the block: butterfly
    logic signed [W:0] sum_re, sum_im, dif_re, dif_im;
    assign sum_re = dre[D-1] + ire;  assign sum_im = dim[D-1] + iim;
    assign dif_re = dre[D-1] - ire;  assign dif_im = dim[D-1] - iim;
    // twiddle for the difference: W_N^(k * 2^s), k = position within the half block
    logic [CW-1:0] koff;
    assign koff = cnt - CW'(D);                        // position within the second half
    wire [L-2:0] tidx = (L-1)'(32'(koff) << s);
    logic signed [TW-1:0] c, sn;
    assign {c, sn} = tw_rom[tidx];
    logic signed [W-1:0] dre_s, dim_s;                 // difference scaled by 1/2
    assign dre_s = W'((dif_re + (W+1)'(1)) >>> 1); assign dim_s = W'((dif_im + (W+1)'(1)) >>> 1);   // /2, rounded
    logic signed [W+TW:0] pr, pi;                      // (a + jb)(c - js) = (ac + bs) + j(bc - as)
    assign pr = (W+TW+1)'(dre_s * c) + (W+TW+1)'(dim_s * sn);
    assign pi = (W+TW+1)'(dim_s * c) - (W+TW+1)'(dre_s * sn);
    logic signed [W-1:0] rot_re, rot_im;
    // round to nearest: TW-1 fractional bits
    assign rot_re = W'((pr + (1 <<< (TW-2))) >>> (TW-1));
    assign rot_im = W'((pi + (1 <<< (TW-2))) >>> (TW-1));
    always_ff @(posedge clk or negedge rst_n)
      if (!rst_n) begin cnt <= '0; ov <= 1'b0; ore <= '0; oim <= '0; end
      else begin
        ov <= 1'b0;
        if (iv) begin
          // shift the delay line
          for (int i = D - 1; i > 0; i--) begin dre[i] <= dre[i-1]; dim[i] <= dim[i-1]; end
          if (!second) begin
            dre[0] <= ire; dim[0] <= iim;
            ore <= dre[D-1]; oim <= dim[D-1];          // previous block's rotated differences
          end else begin
            dre[0] <= rot_re; dim[0] <= rot_im;
            ore <= W'((sum_re + (W+1)'(1)) >>> 1); oim <= W'((sum_im + (W+1)'(1)) >>> 1);
          end
          ov <= 1'b1;
          cnt <= (cnt == CW'(2*D - 1)) ? '0 : cnt + 1'b1;
        end
      end
  end

  // output frame counter (latency: N - 1 samples)
  logic [L-1:0] ocnt;
  logic [L:0] warm;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin ocnt <= '0; warm <= '0; end
    else if (g_st[L-1].ov) begin
      if (warm != (L+1)'(N - 1)) warm <= warm + 1'b1;   // the first N - 1 outputs are the pipeline filling
      else ocnt <= ocnt + 1'b1;
    end
  assign out_valid = g_st[L-1].ov && warm == (L+1)'(N - 1);
  assign out_re = g_st[L-1].ore; assign out_im = g_st[L-1].oim;
  always_comb for (int i = 0; i < L; i++) out_idx[i] = ocnt[L-1-i];   // bit reversal
endmodule
