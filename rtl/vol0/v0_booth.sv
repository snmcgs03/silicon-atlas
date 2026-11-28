`timescale 1ns/1ps
// v0_booth.sv : Volume 0, chapter "Adders and multipliers".
// Signed W x W -> 2W multiplier, radix-4 (modified) Booth recoding:
//   multiplier bits (b[2i+1], b[2i], b[2i-1]) select one of {0, +A, +2A, -A, -2A} for partial product i,
//   so W/2 partial products instead of W. They are summed here with a plain adder chain; a real design
//   reduces them with a Wallace or Dadda tree of carry-save adders first (the chapter explains both).
module v0_booth #(parameter int W = 16) (
  input  logic signed [W-1:0]   a, b,
  output logic signed [2*W-1:0] y);
  localparam int N = W / 2;                         // W must be even
  logic [W:0] bx;                                   // b with an implicit 0 below bit 0
  assign bx = {b, 1'b0};
  logic signed [2*W-1:0] pp [N];
  always_comb begin
    logic signed [2*W-1:0] ae;
    ae = (2*W)'(a);                                 // a sign-extended to 2W bits (a is signed)
    for (int i = 0; i < N; i++) begin
      case (bx[2*i +: 3])                           // {b[2i+1], b[2i], b[2i-1]}
        3'b000, 3'b111: pp[i] = '0;
        3'b001, 3'b010: pp[i] =  ae;
        3'b011:         pp[i] =  ae <<< 1;
        3'b100:         pp[i] = -(ae <<< 1);
        3'b101, 3'b110: pp[i] = -ae;
        default:        pp[i] = '0;
      endcase
      pp[i] = pp[i] <<< (2 * i);                    // weight 4^i
    end
    y = '0;
    for (int i = 0; i < N; i++) y = y + pp[i];
  end
endmodule
