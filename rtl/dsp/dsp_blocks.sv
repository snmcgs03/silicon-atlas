// dsp_blocks.sv : Volume 7 building blocks.
//   dsp_fir     transposed-form FIR filter, NT taps, full-precision output (bit-exact against numpy.convolve)
//   dsp_cordic  pipelined CORDIC in rotation mode: phase -> (cos, sin); 1 result per clock, latency IT+1
//   dsp_crc32   Ethernet / zlib CRC-32, one byte per clock (bit-exact against zlib.crc32)

// ---------------------------------------------------------------- FIR
// y[n] = sum_k h[k] x[n-k]. Transposed form: every multiplier sees the current x, partial sums move through
// a register chain, so the critical path is one multiply and one add whatever NT is.
module dsp_fir #(parameter int NT = 16, W = 16, CW = 16, parameter string CFILE = "build/dsp/fir16.hex",
                 localparam int OW = W + CW + $clog2(NT)) (
  input  logic clk, rst_n, in_valid, input logic signed [W-1:0] x,
  output logic out_valid, output logic signed [OW-1:0] y);
  logic signed [CW-1:0] h [NT];
  initial $readmemh(CFILE, h);
  logic signed [OW-1:0] z [NT];                     // z[k] holds the partial sum for taps k .. NT-1
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin out_valid <= 1'b0; for (int k = 0; k < NT; k++) z[k] <= '0; end
    else begin
      out_valid <= in_valid;
      if (in_valid) begin
        for (int k = 0; k < NT - 1; k++) z[k] <= z[k+1] + OW'(x * h[k]);
        z[NT-1] <= OW'(x * h[NT-1]);
      end
    end
  assign y = z[0];
endmodule

// ---------------------------------------------------------------- CORDIC
// Phase is a W-bit fraction of a full turn (2^W = 2*pi). Quadrant pre-rotation brings it into [-pi/2, pi/2);
// then IT micro-rotations by +-atan(2^-i) drive the residual angle to 0. The x start value already includes
// 1/K (K = prod sqrt(1 + 2^-2i) ~ 1.6468), so the outputs are cos and sin scaled by AMP.
module dsp_cordic #(parameter int W = 16, IT = 16, parameter int AMP = 19000, parameter int G = 4) (   // G guard bits
  input  logic clk, rst_n, in_valid, input logic [W-1:0] phase,
  output logic out_valid, output logic signed [W-1:0] cos_o, sin_o);
  localparam int AW = W + 2 + G;                      // angle: W bits of a turn, 2 quadrant bits, G guard bits
  // atan(2^-i) in units of 2^-AW turns, computed at elaboration
  function automatic logic signed [AW-1:0] atan_tab(input int i);
    return AW'($rtoi($atan(1.0 / (2.0 ** i)) / (2.0 * 3.14159265358979) * (2.0 ** AW) + 0.5));
  endfunction
  localparam int XW = W + 2 + G;
  logic signed [IT:0][XW-1:0] xs, ys;
  logic signed [IT:0][AW-1:0] zs;
  logic [IT:0] vs;
  // stage 0: quadrant pre-rotation (top two phase bits)
  logic [AW-1:0] ph;
  assign ph = {phase, (2+G)'(0)};
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin vs[0] <= 1'b0; xs[0] <= '0; ys[0] <= '0; zs[0] <= '0; end
    else begin
      vs[0] <= in_valid;
      unique case (phase[W-1 -: 2])
        2'b00, 2'b11: begin xs[0] <= XW'(AMP) <<< G; ys[0] <= '0; zs[0] <= AW'(signed'(ph)); end
        2'b01: begin xs[0] <= '0; ys[0] <= XW'(AMP) <<< G;  zs[0] <= AW'(signed'(ph - (AW'(1) <<< (AW-2)))); end   // -90 deg
        2'b10: begin xs[0] <= '0; ys[0] <= -(XW'(AMP) <<< G); zs[0] <= AW'(signed'(ph + (AW'(1) <<< (AW-2)))); end   // +90 deg
      endcase
    end
  for (genvar i = 0; i < IT; i++) begin : g_it
    localparam logic signed [AW-1:0] A = atan_tab(i);
    always_ff @(posedge clk or negedge rst_n)
      if (!rst_n) begin vs[i+1] <= 1'b0; xs[i+1] <= '0; ys[i+1] <= '0; zs[i+1] <= '0; end
      else begin
        vs[i+1] <= vs[i];
        if (zs[i] >= 0) begin                        // rotate counter-clockwise
          xs[i+1] <= xs[i] - (ys[i] >>> i); ys[i+1] <= ys[i] + (xs[i] >>> i); zs[i+1] <= zs[i] - A;
        end else begin
          xs[i+1] <= xs[i] + (ys[i] >>> i); ys[i+1] <= ys[i] - (xs[i] >>> i); zs[i+1] <= zs[i] + A;
        end
      end
  end
  assign out_valid = vs[IT];
  assign cos_o = W'((xs[IT] + (XW'(1) <<< (G-1))) >>> G);   // drop the guard bits, rounded
  assign sin_o = W'((ys[IT] + (XW'(1) <<< (G-1))) >>> G);
  wire unused_z = ^zs[IT];                           // the residual angle after the last step is not needed
endmodule

// ---------------------------------------------------------------- CRC-32
// Reflected polynomial 0xEDB88320, initial value all ones, final XOR all ones (IEEE 802.3, zlib, PNG).
// One byte per clock: eight unrolled shift-and-XOR steps.
module dsp_crc32 (input logic clk, rst_n, clear, in_valid, input logic [7:0] d, output logic [31:0] crc);
  logic [31:0] c, n;
  always_comb begin
    n = c ^ {24'b0, d};
    for (int k = 0; k < 8; k++) n = n[0] ? (n >> 1) ^ 32'hEDB88320 : (n >> 1);
  end
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) c <= '1;
    else if (clear) c <= '1;
    else if (in_valid) c <= n;
  assign crc = ~c;
endmodule
