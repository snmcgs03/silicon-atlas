// vec_est7.sv : vfrec7.v and vfrsqrt7.v for binary32 (7-bit estimates).
// Bit-exact with the RISC-V V specification tables (the same tables Spike uses).
//   rsqrt = 1: 1/sqrt(x) estimate; rsqrt = 0: 1/x estimate. rm is the dynamic rounding mode
//   (only used by vfrec7 when a tiny subnormal input overflows the result).
module vec_est7 (
  input  logic [31:0] a,
  input  logic        rsqrt,
  input  logic [2:0]  rm,
  output logic [31:0] y,
  output logic [4:0]  flags          // {NV, DZ, OF, UF, NX}
);
  function automatic logic [6:0] t_rsqrt(input logic [6:0] i);
    case (i)
      7'd0: t_rsqrt=7'd52; 7'd1: t_rsqrt=7'd51; 7'd2: t_rsqrt=7'd50; 7'd3: t_rsqrt=7'd48; 7'd4: t_rsqrt=7'd47; 7'd5: t_rsqrt=7'd46; 7'd6: t_rsqrt=7'd44; 7'd7: t_rsqrt=7'd43;
      7'd8: t_rsqrt=7'd42; 7'd9: t_rsqrt=7'd41; 7'd10: t_rsqrt=7'd40; 7'd11: t_rsqrt=7'd39; 7'd12: t_rsqrt=7'd38; 7'd13: t_rsqrt=7'd36; 7'd14: t_rsqrt=7'd35; 7'd15: t_rsqrt=7'd34;
      7'd16: t_rsqrt=7'd33; 7'd17: t_rsqrt=7'd32; 7'd18: t_rsqrt=7'd31; 7'd19: t_rsqrt=7'd30; 7'd20: t_rsqrt=7'd30; 7'd21: t_rsqrt=7'd29; 7'd22: t_rsqrt=7'd28; 7'd23: t_rsqrt=7'd27;
      7'd24: t_rsqrt=7'd26; 7'd25: t_rsqrt=7'd25; 7'd26: t_rsqrt=7'd24; 7'd27: t_rsqrt=7'd23; 7'd28: t_rsqrt=7'd23; 7'd29: t_rsqrt=7'd22; 7'd30: t_rsqrt=7'd21; 7'd31: t_rsqrt=7'd20;
      7'd32: t_rsqrt=7'd19; 7'd33: t_rsqrt=7'd19; 7'd34: t_rsqrt=7'd18; 7'd35: t_rsqrt=7'd17; 7'd36: t_rsqrt=7'd16; 7'd37: t_rsqrt=7'd16; 7'd38: t_rsqrt=7'd15; 7'd39: t_rsqrt=7'd14;
      7'd40: t_rsqrt=7'd14; 7'd41: t_rsqrt=7'd13; 7'd42: t_rsqrt=7'd12; 7'd43: t_rsqrt=7'd12; 7'd44: t_rsqrt=7'd11; 7'd45: t_rsqrt=7'd10; 7'd46: t_rsqrt=7'd10; 7'd47: t_rsqrt=7'd9;
      7'd48: t_rsqrt=7'd9; 7'd49: t_rsqrt=7'd8; 7'd50: t_rsqrt=7'd7; 7'd51: t_rsqrt=7'd7; 7'd52: t_rsqrt=7'd6; 7'd53: t_rsqrt=7'd6; 7'd54: t_rsqrt=7'd5; 7'd55: t_rsqrt=7'd4;
      7'd56: t_rsqrt=7'd4; 7'd57: t_rsqrt=7'd3; 7'd58: t_rsqrt=7'd3; 7'd59: t_rsqrt=7'd2; 7'd60: t_rsqrt=7'd2; 7'd61: t_rsqrt=7'd1; 7'd62: t_rsqrt=7'd1; 7'd63: t_rsqrt=7'd0;
      7'd64: t_rsqrt=7'd127; 7'd65: t_rsqrt=7'd125; 7'd66: t_rsqrt=7'd123; 7'd67: t_rsqrt=7'd121; 7'd68: t_rsqrt=7'd119; 7'd69: t_rsqrt=7'd118; 7'd70: t_rsqrt=7'd116; 7'd71: t_rsqrt=7'd114;
      7'd72: t_rsqrt=7'd113; 7'd73: t_rsqrt=7'd111; 7'd74: t_rsqrt=7'd109; 7'd75: t_rsqrt=7'd108; 7'd76: t_rsqrt=7'd106; 7'd77: t_rsqrt=7'd105; 7'd78: t_rsqrt=7'd103; 7'd79: t_rsqrt=7'd102;
      7'd80: t_rsqrt=7'd100; 7'd81: t_rsqrt=7'd99; 7'd82: t_rsqrt=7'd97; 7'd83: t_rsqrt=7'd96; 7'd84: t_rsqrt=7'd95; 7'd85: t_rsqrt=7'd93; 7'd86: t_rsqrt=7'd92; 7'd87: t_rsqrt=7'd91;
      7'd88: t_rsqrt=7'd90; 7'd89: t_rsqrt=7'd88; 7'd90: t_rsqrt=7'd87; 7'd91: t_rsqrt=7'd86; 7'd92: t_rsqrt=7'd85; 7'd93: t_rsqrt=7'd84; 7'd94: t_rsqrt=7'd83; 7'd95: t_rsqrt=7'd82;
      7'd96: t_rsqrt=7'd80; 7'd97: t_rsqrt=7'd79; 7'd98: t_rsqrt=7'd78; 7'd99: t_rsqrt=7'd77; 7'd100: t_rsqrt=7'd76; 7'd101: t_rsqrt=7'd75; 7'd102: t_rsqrt=7'd74; 7'd103: t_rsqrt=7'd73;
      7'd104: t_rsqrt=7'd72; 7'd105: t_rsqrt=7'd71; 7'd106: t_rsqrt=7'd70; 7'd107: t_rsqrt=7'd70; 7'd108: t_rsqrt=7'd69; 7'd109: t_rsqrt=7'd68; 7'd110: t_rsqrt=7'd67; 7'd111: t_rsqrt=7'd66;
      7'd112: t_rsqrt=7'd65; 7'd113: t_rsqrt=7'd64; 7'd114: t_rsqrt=7'd63; 7'd115: t_rsqrt=7'd63; 7'd116: t_rsqrt=7'd62; 7'd117: t_rsqrt=7'd61; 7'd118: t_rsqrt=7'd60; 7'd119: t_rsqrt=7'd59;
      7'd120: t_rsqrt=7'd59; 7'd121: t_rsqrt=7'd58; 7'd122: t_rsqrt=7'd57; 7'd123: t_rsqrt=7'd56; 7'd124: t_rsqrt=7'd56; 7'd125: t_rsqrt=7'd55; 7'd126: t_rsqrt=7'd54; 7'd127: t_rsqrt=7'd53;
      default: ;
    endcase
  endfunction
  function automatic logic [6:0] t_recip(input logic [6:0] i);
    case (i)
      7'd0: t_recip=7'd127; 7'd1: t_recip=7'd125; 7'd2: t_recip=7'd123; 7'd3: t_recip=7'd121; 7'd4: t_recip=7'd119; 7'd5: t_recip=7'd117; 7'd6: t_recip=7'd116; 7'd7: t_recip=7'd114;
      7'd8: t_recip=7'd112; 7'd9: t_recip=7'd110; 7'd10: t_recip=7'd109; 7'd11: t_recip=7'd107; 7'd12: t_recip=7'd105; 7'd13: t_recip=7'd104; 7'd14: t_recip=7'd102; 7'd15: t_recip=7'd100;
      7'd16: t_recip=7'd99; 7'd17: t_recip=7'd97; 7'd18: t_recip=7'd96; 7'd19: t_recip=7'd94; 7'd20: t_recip=7'd93; 7'd21: t_recip=7'd91; 7'd22: t_recip=7'd90; 7'd23: t_recip=7'd88;
      7'd24: t_recip=7'd87; 7'd25: t_recip=7'd85; 7'd26: t_recip=7'd84; 7'd27: t_recip=7'd83; 7'd28: t_recip=7'd81; 7'd29: t_recip=7'd80; 7'd30: t_recip=7'd79; 7'd31: t_recip=7'd77;
      7'd32: t_recip=7'd76; 7'd33: t_recip=7'd75; 7'd34: t_recip=7'd74; 7'd35: t_recip=7'd72; 7'd36: t_recip=7'd71; 7'd37: t_recip=7'd70; 7'd38: t_recip=7'd69; 7'd39: t_recip=7'd68;
      7'd40: t_recip=7'd66; 7'd41: t_recip=7'd65; 7'd42: t_recip=7'd64; 7'd43: t_recip=7'd63; 7'd44: t_recip=7'd62; 7'd45: t_recip=7'd61; 7'd46: t_recip=7'd60; 7'd47: t_recip=7'd59;
      7'd48: t_recip=7'd58; 7'd49: t_recip=7'd57; 7'd50: t_recip=7'd56; 7'd51: t_recip=7'd55; 7'd52: t_recip=7'd54; 7'd53: t_recip=7'd53; 7'd54: t_recip=7'd52; 7'd55: t_recip=7'd51;
      7'd56: t_recip=7'd50; 7'd57: t_recip=7'd49; 7'd58: t_recip=7'd48; 7'd59: t_recip=7'd47; 7'd60: t_recip=7'd46; 7'd61: t_recip=7'd45; 7'd62: t_recip=7'd44; 7'd63: t_recip=7'd43;
      7'd64: t_recip=7'd42; 7'd65: t_recip=7'd41; 7'd66: t_recip=7'd40; 7'd67: t_recip=7'd40; 7'd68: t_recip=7'd39; 7'd69: t_recip=7'd38; 7'd70: t_recip=7'd37; 7'd71: t_recip=7'd36;
      7'd72: t_recip=7'd35; 7'd73: t_recip=7'd35; 7'd74: t_recip=7'd34; 7'd75: t_recip=7'd33; 7'd76: t_recip=7'd32; 7'd77: t_recip=7'd31; 7'd78: t_recip=7'd31; 7'd79: t_recip=7'd30;
      7'd80: t_recip=7'd29; 7'd81: t_recip=7'd28; 7'd82: t_recip=7'd28; 7'd83: t_recip=7'd27; 7'd84: t_recip=7'd26; 7'd85: t_recip=7'd25; 7'd86: t_recip=7'd25; 7'd87: t_recip=7'd24;
      7'd88: t_recip=7'd23; 7'd89: t_recip=7'd23; 7'd90: t_recip=7'd22; 7'd91: t_recip=7'd21; 7'd92: t_recip=7'd21; 7'd93: t_recip=7'd20; 7'd94: t_recip=7'd19; 7'd95: t_recip=7'd19;
      7'd96: t_recip=7'd18; 7'd97: t_recip=7'd17; 7'd98: t_recip=7'd17; 7'd99: t_recip=7'd16; 7'd100: t_recip=7'd15; 7'd101: t_recip=7'd15; 7'd102: t_recip=7'd14; 7'd103: t_recip=7'd14;
      7'd104: t_recip=7'd13; 7'd105: t_recip=7'd12; 7'd106: t_recip=7'd12; 7'd107: t_recip=7'd11; 7'd108: t_recip=7'd11; 7'd109: t_recip=7'd10; 7'd110: t_recip=7'd9; 7'd111: t_recip=7'd9;
      7'd112: t_recip=7'd8; 7'd113: t_recip=7'd8; 7'd114: t_recip=7'd7; 7'd115: t_recip=7'd7; 7'd116: t_recip=7'd6; 7'd117: t_recip=7'd5; 7'd118: t_recip=7'd5; 7'd119: t_recip=7'd4;
      7'd120: t_recip=7'd4; 7'd121: t_recip=7'd3; 7'd122: t_recip=7'd3; 7'd123: t_recip=7'd2; 7'd124: t_recip=7'd2; 7'd125: t_recip=7'd1; 7'd126: t_recip=7'd1; 7'd127: t_recip=7'd0;
      default: ;
    endcase
  endfunction

  wire        s    = a[31];
  wire [7:0]  e    = a[30:23];
  wire [22:0] m    = a[22:0];
  wire        zero = (e == 8'd0) && (m == 23'd0);
  wire        sub  = (e == 8'd0) && (m != 23'd0);
  wire        inf  = (e == 8'hFF) && (m == 23'd0);
  wire        nan  = (e == 8'hFF) && (m != 23'd0);
  wire        snan = nan && !m[22];

  // Normalise a subnormal: shift the significand up until its top bit is 1, then drop that bit.
  // ne is the (signed) exponent of the normalised value: 0 for normals' field, 0 - k for subnormals.
  logic signed [9:0] ne;
  logic [22:0]       nm;
  always_comb begin
    ne = {2'b0, e}; nm = m;
    if (sub) begin
      ne = 10'sd0;
      for (int k = 0; k < 23; k++) if (!nm[22]) begin nm = nm << 1; ne = ne - 10'sd1; end
      nm = nm << 1;
    end
  end

  logic signed [10:0] oe;
  logic [22:0]        os;
  always_comb begin
    y = 32'b0; flags = 5'b0; oe = '0; os = '0;
    if (rsqrt) begin
      if (nan || (s && !zero)) begin y = 32'h7FC0_0000; flags[4] = snan || !nan; end   // negative or NaN
      else if (zero)           begin y = {s, 8'hFF, 23'b0}; flags[3] = 1'b1; end       // 1/sqrt(+-0) = +-inf
      else if (inf)            y = 32'b0;
      else begin
        oe = (11'sd380 - {ne[9], ne}) >>> 1;
        y  = {1'b0, oe[7:0], t_rsqrt({ne[0], nm[22:17]}), 16'b0};
      end
    end else begin
      if (nan)       begin y = 32'h7FC0_0000; flags[4] = snan; end
      else if (inf)  y = {s, 31'b0};
      else if (zero) begin y = {s, 8'hFF, 23'b0}; flags[3] = 1'b1; end
      else if (sub && ne < -10'sd1) begin                 // 1/x overflows: inf or the largest finite
        flags = 5'b00101;                                 // OF, NX
        if (rm == 3'd1 || (rm == 3'd2 && !s) || (rm == 3'd3 && s)) y = {s, 31'h7F7F_FFFF};
        else                                                       y = {s, 31'h7F80_0000};
      end else begin
        oe = 11'sd253 - {ne[9], ne};
        os = {t_recip(nm[22:16]), 16'b0};
        if (oe == 11'sd0 || oe == -11'sd1) begin           // result is subnormal
          os = {1'b1, os[22:1]};
          if (oe == -11'sd1) begin os = os >> 1; oe = 11'sd0; end
        end
        y = {s, oe[7:0], os};
      end
    end
  end
endmodule
