// mc_div.sv : iterative divider for DIV, DIVU, REM, REMU.
// Restoring division, one quotient bit per clock: 32 clocks + 1 to load.
// Signed operations divide the magnitudes and fix the signs at the end.
// The RISC-V special cases never trap:
//   x / 0           -> quotient all ones, remainder x
//   -2^31 / -1      -> quotient -2^31,    remainder 0   (falls out of the algorithm)
module mc_div (
  input  logic        clk, rst_n,
  input  logic        start,          // one-cycle pulse with the operands
  input  logic [1:0]  kind,           // funct3[1:0]: 00 DIV, 01 DIVU, 10 REM, 11 REMU
  input  logic [31:0] a, b,           // dividend, divisor
  output logic        busy,
  output logic        done,           // one-cycle pulse, result valid
  output logic [31:0] result
);
  logic [31:0] q, d;                  // quotient (shifts in), divisor magnitude
  logic [32:0] r;                     // partial remainder, one guard bit
  logic [5:0]  n;
  logic        neg_q, neg_r, want_rem, by_zero;
  logic [31:0] a_orig;

  wire        is_signed = !kind[0];
  wire [31:0] a_mag = (is_signed && a[31]) ? -a : a;
  wire [31:0] b_mag = (is_signed && b[31]) ? -b : b;

  // One step: bring down the next dividend bit, try to subtract.
  wire [32:0] r_sh   = {r[31:0], q[31]};
  wire [32:0] r_try  = r_sh - {1'b0, d};
  wire        fits   = !r_try[32];

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin busy <= 1'b0; done <= 1'b0; end
    else begin
      done <= 1'b0;
      if (start) begin
        busy <= 1'b1; n <= 6'd32;
        q <= a_mag; d <= b_mag; r <= 33'b0;
        want_rem <= kind[1]; by_zero <= (b == 32'b0); a_orig <= a;
        neg_q <= is_signed && (a[31] ^ b[31]);
        neg_r <= is_signed && a[31];
      end else if (busy) begin
        r <= fits ? r_try : r_sh;
        q <= {q[30:0], fits};
        n <= n - 6'd1;
        if (n == 6'd1) begin busy <= 1'b0; done <= 1'b1; end
      end
    end
  end

  // Valid in the cycle 'done' is high: r and q hold the final magnitudes.
  always_comb begin
    if (by_zero)       result = want_rem ? a_orig : 32'hFFFF_FFFF;
    else if (want_rem) result = neg_r ? -r[31:0] : r[31:0];
    else               result = neg_q ? -q : q;
  end
endmodule
