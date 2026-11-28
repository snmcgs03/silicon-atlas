// sec_blocks.sv : Volume 11 RTL.
//   sec_sha256      SHA-256 compression engine: one 512-bit block, 64 rounds, one round per clock
//   sec_pmu         power-domain controller: isolate -> save -> power off -> power on -> restore -> release
//   sec_lockstep    two Atlas-8 cores (Volume 0) in lock-step with an output comparator (ISO 26262 mechanism)
//   sec_secded      Hamming (39,32) single-error-correct, double-error-detect code for memories

// ---------------------------------------------------------------- SHA-256 (FIPS 180-4)
module sec_sha256 (
  input  logic clk, rst_n,
  input  logic start, init,                         // init: begin a new message (load the IV); start: hash block
  input  logic [511:0] block,                       // big-endian: word 0 = block[511:480]
  output logic busy, done,
  output logic [255:0] digest);
  localparam logic [31:0] K [64] = '{
    32'h428a2f98, 32'h71374491, 32'hb5c0fbcf, 32'he9b5dba5, 32'h3956c25b, 32'h59f111f1, 32'h923f82a4, 32'hab1c5ed5,
    32'hd807aa98, 32'h12835b01, 32'h243185be, 32'h550c7dc3, 32'h72be5d74, 32'h80deb1fe, 32'h9bdc06a7, 32'hc19bf174,
    32'he49b69c1, 32'hefbe4786, 32'h0fc19dc6, 32'h240ca1cc, 32'h2de92c6f, 32'h4a7484aa, 32'h5cb0a9dc, 32'h76f988da,
    32'h983e5152, 32'ha831c66d, 32'hb00327c8, 32'hbf597fc7, 32'hc6e00bf3, 32'hd5a79147, 32'h06ca6351, 32'h14292967,
    32'h27b70a85, 32'h2e1b2138, 32'h4d2c6dfc, 32'h53380d13, 32'h650a7354, 32'h766a0abb, 32'h81c2c92e, 32'h92722c85,
    32'ha2bfe8a1, 32'ha81a664b, 32'hc24b8b70, 32'hc76c51a3, 32'hd192e819, 32'hd6990624, 32'hf40e3585, 32'h106aa070,
    32'h19a4c116, 32'h1e376c08, 32'h2748774c, 32'h34b0bcb5, 32'h391c0cb3, 32'h4ed8aa4a, 32'h5b9cca4f, 32'h682e6ff3,
    32'h748f82ee, 32'h78a5636f, 32'h84c87814, 32'h8cc70208, 32'h90befffa, 32'ha4506ceb, 32'hbef9a3f7, 32'hc67178f2};
  localparam logic [255:0] IV = 256'h6a09e667_bb67ae85_3c6ef372_a54ff53a_510e527f_9b05688c_1f83d9ab_5be0cd19;
  function automatic logic [31:0] rotr(input logic [31:0] x, input int n); return (x >> n) | (x << (32 - n)); endfunction
  logic [31:0] w [16];                              // message schedule, sliding window of 16 words
  logic [31:0] a, b, c, d, e, f, g, h;
  logic [6:0] t;
  logic [31:0] wt, s0, s1, ch, maj, t1, t2, ws0, ws1, wnew;
  assign wt  = w[0];
  assign s1  = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
  assign ch  = (e & f) ^ (~e & g);
  assign t1  = h + s1 + ch + K[t[5:0]] + wt;
  assign s0  = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
  assign maj = (a & b) ^ (a & c) ^ (b & c);
  assign t2  = s0 + maj;
  assign ws0 = rotr(w[1], 7) ^ rotr(w[1], 18) ^ (w[1] >> 3);
  assign ws1 = rotr(w[14], 17) ^ rotr(w[14], 19) ^ (w[14] >> 10);
  assign wnew = ws1 + w[9] + ws0 + w[0];            // W[t+16] = s1(W[t+14]) + W[t+9] + s0(W[t+1]) + W[t]
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin busy <= 1'b0; done <= 1'b0; t <= '0; digest <= IV; {a, b, c, d, e, f, g, h} <= IV; end
    else begin
      done <= 1'b0;
      if (init) digest <= IV;
      if (start && !busy) begin
        busy <= 1'b1; t <= '0;
        {a, b, c, d, e, f, g, h} <= init ? IV : digest;
        for (int i = 0; i < 16; i++) w[i] <= block[511 - 32 * i -: 32];
      end else if (busy) begin
        {a, b, c, d, e, f, g, h} <= {t1 + t2, a, b, c, d + t1, e, f, g};
        for (int i = 0; i < 15; i++) w[i] <= w[i+1];
        w[15] <= wnew;
        t <= t + 1'b1;
        if (t == 7'd63) begin
          busy <= 1'b0; done <= 1'b1;
          digest <= {digest[255:224] + (t1 + t2), digest[223:192] + a, digest[191:160] + b, digest[159:128] + c,
                     digest[127:96] + (d + t1), digest[95:64] + e, digest[63:32] + f, digest[31:0] + g};
        end
      end
    end
endmodule

// ---------------------------------------------------------------- power-domain controller
// Order matters and is what UPF describes: outputs of a domain must be clamped (isolated) before its supply
// goes away, retention registers saved before and restored after, and the domain held in reset until its
// supply is stable again (ack from the power switch chain).
module sec_pmu (
  input  logic clk, rst_n,
  input  logic sleep_req, wake_req,                 // from software / wake-up logic
  input  logic pwr_ack,                             // from the power-switch chain: supply state reached
  output logic iso_en, save, restore, pwr_en, dom_rst_n,
  output logic asleep);
  typedef enum logic [3:0] {ON, ISO, SAVE, OFF_REQ, OFF, ON_REQ, RESTORE, UNISO} st_t;
  st_t st;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) st <= ON;
    else unique case (st)
      ON:      if (sleep_req) st <= ISO;
      ISO:     st <= SAVE;
      SAVE:    st <= OFF_REQ;
      OFF_REQ: if (!pwr_ack) st <= OFF;            // wait until the switches report the supply is off
      OFF:     if (wake_req) st <= ON_REQ;
      ON_REQ:  if (pwr_ack) st <= RESTORE;         // wait until the supply is back and stable
      RESTORE: st <= UNISO;
      UNISO:   st <= ON;
      default: st <= ON;
    endcase
  assign iso_en    = st inside {ISO, SAVE, OFF_REQ, OFF, ON_REQ, RESTORE};
  assign save      = st == SAVE;
  assign restore   = st == RESTORE;
  assign pwr_en    = st inside {ON, ISO, SAVE, ON_REQ, RESTORE, UNISO};
  assign dom_rst_n = st inside {ON, ISO, SAVE, RESTORE, UNISO};
  assign asleep    = st == OFF;
endmodule

// ---------------------------------------------------------------- dual-core lock-step
// Both copies get the same inputs every clock; any difference on their outputs raises a latched alarm.
// A fault in one copy is detected the first time it changes what that copy emits.
module sec_lockstep (
  input  logic clk, rst_n, ld_we, input logic [4:0] ld_addr, input logic [7:0] ld_data,
  input  logic fi_we, input logic [4:0] fi_addr, input logic [7:0] fi_data,   // fault injection: upsets core B's memory only
  output logic [7:0] out, output logic out_valid, halted,
  output logic alarm);
  logic [7:0] out_b; logic ov_b, h_b, c_a, c_b;
  v0_atlas8 core_a (.clk, .rst_n, .out, .out_valid, .halted, .carry(c_a), .ld_we, .ld_addr, .ld_data);
  v0_atlas8 core_b (.clk, .rst_n, .out(out_b), .out_valid(ov_b), .halted(h_b), .carry(c_b),
                    .ld_we(ld_we | fi_we), .ld_addr(fi_we ? fi_addr : ld_addr), .ld_data(fi_we ? fi_data : ld_data));
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) alarm <= 1'b0;
    else if ({out, out_valid, halted, c_a} != {out_b, ov_b, h_b, c_b}) alarm <= 1'b1;
endmodule

// ---------------------------------------------------------------- SECDED (39,32)
// Positions 1..38 hold a Hamming code: parity bits at 1, 2, 4, 8, 16, 32, data in the other 32 positions.
// Bit 0 is overall parity. Syndrome = position of a single error; overall parity separates 1 from 2 errors.
module sec_secded (
  input  logic [31:0] din,  output logic [38:0] code,            // encoder
  input  logic [38:0] rcv,  output logic [31:0] dout,            // decoder
  output logic corrected, uncorrectable);
  function automatic logic [38:0] enc(input logic [31:0] d);
    logic [38:0] c; int j;
    c = '0; j = 0;
    for (int p = 1; p < 39; p++) if ((p & (p - 1)) != 0) begin c[p] = d[j]; j++; end
    for (int k = 0; k < 6; k++) for (int p = 1; p < 39; p++) if (p[k] && p != (1 << k)) c[1 << k] ^= c[p];
    c[0] = ^c[38:1];
    return c;
  endfunction
  assign code = enc(din);
  logic [5:0] syn; logic par; logic [38:0] fixed; int j;
  always_comb begin
    syn = '0;
    for (int k = 0; k < 6; k++) for (int p = 1; p < 39; p++) if (p[k]) syn[k] ^= rcv[p];
    par = ^rcv;
    fixed = rcv;
    corrected = 1'b0; uncorrectable = 1'b0;
    if (par) begin                                   // odd number of flips: assume one, at position syn
      corrected = 1'b1;
      if (syn < 6'd39) fixed[syn] = ~fixed[syn]; else uncorrectable = 1'b1;
    end else if (syn != 6'd0) uncorrectable = 1'b1;  // even and non-zero syndrome: two flips
    dout = '0; j = 0;
    for (int p = 1; p < 39; p++) if ((p & (p - 1)) != 0) begin dout[j] = fixed[p]; j++; end
  end
endmodule
