// serdes_pcs.sv : Volume 10 physical-coding-sublayer blocks.
//   pcs_enc8b10b   8b/10b encoder (IEEE 802.3 clause 36 / Fibre Channel), running disparity tracked
//   pcs_dec8b10b   8b/10b decoder with code-violation and disparity-error flags
//   pcs_prbs       PRBS7 / PRBS31 generator and checker with error counter (link BIST)
// Bit order: the 10-bit code is abcdei fghj; bit 9 = a is transmitted first.

module pcs_enc8b10b (
  input  logic clk, rst_n, valid, k,                // k: send a control symbol (K28.x, K23.7, K27.7, K29.7, K30.7)
  input  logic [7:0] d,                             // HGF EDCBA
  output logic [9:0] code,                          // abcdei fghj
  output logic rd);                                 // running disparity after this symbol (0 = negative)
  logic [5:0] c6; logic [3:0] c4;
  logic rd_mid, rd_n;
  // 5b/6b for RD- (the RD+ form is the complement when the RD- form is unbalanced)
  function automatic logic [5:0] t6(input logic [4:0] x, input logic kk);
    if (kk && x == 5'd28) return 6'b001111;
    case (x)
      5'd0: return 6'b100111;  5'd1: return 6'b011101;  5'd2: return 6'b101101;  5'd3: return 6'b110001;
      5'd4: return 6'b110101;  5'd5: return 6'b101001;  5'd6: return 6'b011001;  5'd7: return 6'b111000;
      5'd8: return 6'b111001;  5'd9: return 6'b100101;  5'd10: return 6'b010101; 5'd11: return 6'b110100;
      5'd12: return 6'b001101; 5'd13: return 6'b101100; 5'd14: return 6'b011100; 5'd15: return 6'b010111;
      5'd16: return 6'b011011; 5'd17: return 6'b100011; 5'd18: return 6'b010011; 5'd19: return 6'b110010;
      5'd20: return 6'b001011; 5'd21: return 6'b101010; 5'd22: return 6'b011010; 5'd23: return 6'b111010;
      5'd24: return 6'b110011; 5'd25: return 6'b100110; 5'd26: return 6'b010110; 5'd27: return 6'b110110;
      5'd28: return 6'b001110; 5'd29: return 6'b101110; 5'd30: return 6'b011110; default: return 6'b101011;
    endcase
  endfunction
  // 3b/4b for RD- (fghj)
  function automatic logic [3:0] t4(input logic [2:0] y, input logic alt, input logic kk);
    case (y)
      3'd0: return 4'b1011; 3'd1: return 4'b1001; 3'd2: return 4'b0101; 3'd3: return 4'b1100;
      3'd4: return 4'b1101; 3'd5: return 4'b1010; 3'd6: return 4'b0110;
      default: return (alt || kk) ? 4'b0111 : 4'b1110;            // D.x.A7 (or any K.x.7) / D.x.P7
    endcase
  endfunction
  function automatic int ones(input logic [5:0] v); int n; n = 0; for (int i = 0; i < 6; i++) n += int'(v[i]); return n; endfunction
  always_comb begin
    logic [5:0] a6; logic [3:0] a4; logic alt;
    a6 = t6(d[4:0], k);
    // the RD- table entry is used when RD is negative; unbalanced entries (and 000111/111000 cases) flip
    if (rd && ones(a6) != 3) c6 = ~a6;
    else if (rd && a6 == 6'b111000) c6 = 6'b000111;
    else c6 = a6;
    rd_mid = (ones(c6) != 3) ? ~rd : (c6 == 6'b000111) ? 1'b1 : (c6 == 6'b111000) ? 1'b0 : rd;
    // D.x.A7 avoids a run of five: x = 17, 18, 20 with RD- and x = 11, 13, 14 with RD+
    alt = (!rd_mid && (d[4:0] == 5'd17 || d[4:0] == 5'd18 || d[4:0] == 5'd20)) ||
          ( rd_mid && (d[4:0] == 5'd11 || d[4:0] == 5'd13 || d[4:0] == 5'd14));
    a4 = t4(d[7:5], alt, k);
    // K28.1, .2, .5, .6 use the complement-on-RD- form for fghj (so that the comma is unique)
    if (k && d[4:0] == 5'd28 && !rd_mid && (d[7:5] == 3'd1 || d[7:5] == 3'd2 || d[7:5] == 3'd5 || d[7:5] == 3'd6)) a4 = ~a4;
    if (rd_mid && (a4 != 4'b0101 && a4 != 4'b1010 && a4 != 4'b0110 && a4 != 4'b1001 && a4 != 4'b0011 && a4 != 4'b1100)) c4 = ~a4;
    else if (rd_mid && a4 == 4'b1100) c4 = 4'b0011;
    else c4 = a4;
    rd_n = ($countones(c4) != 2) ? ~rd_mid : (c4 == 4'b0011) ? 1'b1 : (c4 == 4'b1100) ? 1'b0 : rd_mid;
  end
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin rd <= 1'b0; code <= '0; end
    else if (valid) begin rd <= rd_n; code <= {c6, c4}; end
endmodule

// The decoder inverts the encoder by table search: for each of the 512 (data, k) symbols the expected codes
// for both disparities are computed once at elaboration time with the same rules, so any code not in the
// table is a violation. (Production decoders use the inverse 6b/5b and 4b/3b tables; this form is shorter
// to verify and keeps one source of truth.)
module pcs_dec8b10b (
  input  logic clk, rst_n, valid, input logic [9:0] code,
  output logic [7:0] d, output logic k, code_err, disp_err);
  logic rd;
  logic [9:0] tab_m [512], tab_p [512];             // code for (k, d) when RD is negative / positive
  logic [511:0] okm, okp;
  initial begin
    for (int i = 0; i < 512; i++) begin tab_m[i] = enc(i[7:0], i[8], 1'b0); tab_p[i] = enc(i[7:0], i[8], 1'b1); end
  end
  function automatic logic [9:0] enc(input logic [7:0] dd, input logic kk, input logic r);
    // identical rules to pcs_enc8b10b, used only to fill the tables
    logic [5:0] a6, c6; logic [3:0] a4, c4; logic rm, alt;
    case (dd[4:0])
      5'd0: a6 = 6'b100111;  5'd1: a6 = 6'b011101;  5'd2: a6 = 6'b101101;  5'd3: a6 = 6'b110001;
      5'd4: a6 = 6'b110101;  5'd5: a6 = 6'b101001;  5'd6: a6 = 6'b011001;  5'd7: a6 = 6'b111000;
      5'd8: a6 = 6'b111001;  5'd9: a6 = 6'b100101;  5'd10: a6 = 6'b010101; 5'd11: a6 = 6'b110100;
      5'd12: a6 = 6'b001101; 5'd13: a6 = 6'b101100; 5'd14: a6 = 6'b011100; 5'd15: a6 = 6'b010111;
      5'd16: a6 = 6'b011011; 5'd17: a6 = 6'b100011; 5'd18: a6 = 6'b010011; 5'd19: a6 = 6'b110010;
      5'd20: a6 = 6'b001011; 5'd21: a6 = 6'b101010; 5'd22: a6 = 6'b011010; 5'd23: a6 = 6'b111010;
      5'd24: a6 = 6'b110011; 5'd25: a6 = 6'b100110; 5'd26: a6 = 6'b010110; 5'd27: a6 = 6'b110110;
      5'd28: a6 = 6'b001110; 5'd29: a6 = 6'b101110; 5'd30: a6 = 6'b011110; default: a6 = 6'b101011;
    endcase
    if (kk && dd[4:0] == 5'd28) a6 = 6'b001111;
    if (r && $countones(a6) != 3) c6 = ~a6; else if (r && a6 == 6'b111000) c6 = 6'b000111; else c6 = a6;
    rm = ($countones(c6) != 3) ? ~r : (c6 == 6'b000111) ? 1'b1 : (c6 == 6'b111000) ? 1'b0 : r;
    alt = (!rm && (dd[4:0] == 5'd17 || dd[4:0] == 5'd18 || dd[4:0] == 5'd20)) || (rm && (dd[4:0] == 5'd11 || dd[4:0] == 5'd13 || dd[4:0] == 5'd14));
    case (dd[7:5])
      3'd0: a4 = 4'b1011; 3'd1: a4 = 4'b1001; 3'd2: a4 = 4'b0101; 3'd3: a4 = 4'b1100;
      3'd4: a4 = 4'b1101; 3'd5: a4 = 4'b1010; 3'd6: a4 = 4'b0110; default: a4 = (alt || kk) ? 4'b0111 : 4'b1110;
    endcase
    if (kk && dd[4:0] == 5'd28 && !rm && (dd[7:5] == 3'd1 || dd[7:5] == 3'd2 || dd[7:5] == 3'd5 || dd[7:5] == 3'd6)) a4 = ~a4;
    if (rm && (a4 != 4'b0101 && a4 != 4'b1010 && a4 != 4'b0110 && a4 != 4'b1001 && a4 != 4'b0011 && a4 != 4'b1100)) c4 = ~a4;
    else if (rm && a4 == 4'b1100) c4 = 4'b0011; else c4 = a4;
    return {c6, c4};
  endfunction
  // valid K symbols: K28.0-7, K23.7, K27.7, K29.7, K30.7
  function automatic logic kvalid(input int i);
    return i[8] && (i[4:0] == 5'd28 || (i[7:5] == 3'd7 && (i[4:0] == 5'd23 || i[4:0] == 5'd27 || i[4:0] == 5'd29 || i[4:0] == 5'd30)));
  endfunction
  always_comb begin
    for (int i = 0; i < 512; i++) begin
      okm[i] = (!i[8] || kvalid(i)) && tab_m[i] == code;
      okp[i] = (!i[8] || kvalid(i)) && tab_p[i] == code;
    end
  end
  // running disparity after the received sub-blocks (same rules as the encoder)
  logic r6, rd_after;
  always_comb begin
    r6 = ($countones(code[9:4]) > 3) ? 1'b1 : ($countones(code[9:4]) < 3) ? 1'b0 :
         (code[9:4] == 6'b000111) ? 1'b1 : (code[9:4] == 6'b111000) ? 1'b0 : rd;
    rd_after = ($countones(code[3:0]) > 2) ? 1'b1 : ($countones(code[3:0]) < 2) ? 1'b0 :
               (code[3:0] == 4'b0011) ? 1'b1 : (code[3:0] == 4'b1100) ? 1'b0 : r6;
  end
  logic [8:0] hit; logic found, found_m, found_p;
  always_comb begin
    hit = '0; found = 1'b0; found_m = 1'b0; found_p = 1'b0;
    for (int i = 0; i < 512; i++) begin
      if (okm[i]) found_m = 1'b1;
      if (okp[i]) found_p = 1'b1;
      if (!found && ((rd ? okp[i] : okm[i]))) begin hit = 9'(i); found = 1'b1; end
    end
    if (!found) for (int i = 0; i < 512; i++) if (!found && (okm[i] || okp[i])) begin hit = 9'(i); found = 1'b1; end
  end
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin rd <= 1'b0; d <= '0; k <= 1'b0; code_err <= 1'b0; disp_err <= 1'b0; end
    else if (valid) begin
      d <= hit[7:0]; k <= hit[8];
      code_err <= !(found_m || found_p);
      disp_err <= (found_m || found_p) && !(rd ? found_p : found_m);
      rd <= rd_after;                                 // running disparity follows the received code
    end
endmodule

module pcs_prbs #(parameter int N = 31, TAP = 28) (   // PRBS31: x^31 + x^28 + 1; PRBS7: N = 7, TAP = 6
  input  logic clk, rst_n, en,
  output logic tx,                                  // generated bit
  input  logic rx,                                  // received bit (self-synchronising checker)
  output logic [31:0] errors);
  logic [N-1:0] g, c;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin g <= '1; c <= '1; errors <= '0; end
    else if (en) begin
      g <= {g[N-2:0], g[N-1] ^ g[TAP-1]};
      c <= {c[N-2:0], rx};                          // the checker loads the received stream
      if (rx != (c[N-1] ^ c[TAP-1])) errors <= errors + 1;   // predicted bit from the last N received bits
    end
  assign tx = g[N-1] ^ g[TAP-1];
endmodule
