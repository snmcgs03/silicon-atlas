"""Proving Ground problem set, part 5: hardware security and cryptography (Volume 24).

Same conventions as part 3: a port list shared by the starter and the reference, and a body for the reference.
"""
from lab_problems3 import Q, T
R = ("rst", 1)

def _sbox_table():
    def gmul(a, b):
        p = 0
        for _ in range(8):
            if b & 1: p ^= a
            hi = a & 0x80; a = (a << 1) & 0xFF
            if hi: a ^= 0x1B
            b >>= 1
        return p
    inv = [0] * 256
    for x in range(1, 256):
        inv[x] = next(y for y in range(1, 256) if gmul(x, y) == 1)
    def aff(b):
        return sum((((b >> i) ^ (b >> ((i + 4) % 8)) ^ (b >> ((i + 5) % 8)) ^ (b >> ((i + 6) % 8)) ^ (b >> ((i + 7) % 8)) ^ (0x63 >> i)) & 1) << i for i in range(8))
    return [aff(inv[x]) for x in range(256)]
SBOX = _sbox_table()
SBOX_CASE = "\n".join("      " + " ".join(f"8'h{i:02x}: sb = 8'h{SBOX[i]:02x};" for i in range(r, r + 8)) for r in range(0, 256, 8))
SBOX_FN = f"  function automatic [7:0] sb(input [7:0] x);\n    case (x)\n{SBOX_CASE}\n    endcase\n  endfunction"

PROBLEMS5 = [
Q("sha256sig", "SHA-256 sigma functions", "Security", "Hashes", 1, "sha256sig",
  "  input  logic [31:0] x,\n  output logic [31:0] bs0, bs1, ss0, ss1",
  "  function automatic [31:0] rotr(input [31:0] v, input integer n); rotr = (v >> n) | (v << (32 - n)); endfunction\n"
  "  assign bs0 = rotr(x, 2) ^ rotr(x, 13) ^ rotr(x, 22);\n  assign bs1 = rotr(x, 6) ^ rotr(x, 11) ^ rotr(x, 25);\n"
  "  assign ss0 = rotr(x, 7) ^ rotr(x, 18) ^ (x >> 3);\n  assign ss1 = rotr(x, 17) ^ rotr(x, 19) ^ (x >> 10);",
  "<p>The four SHA-256 functions of one 32-bit word (FIPS 180-4). ROTR is rotate right, SHR shift right.</p>" + T([
   ("bs0", "out", "32", "&#931;0 = ROTR2 ^ ROTR13 ^ ROTR22"), ("bs1", "out", "32", "&#931;1 = ROTR6 ^ ROTR11 ^ ROTR25"),
   ("ss0", "out", "32", "&#963;0 = ROTR7 ^ ROTR18 ^ SHR3"), ("ss1", "out", "32", "&#963;1 = ROTR17 ^ ROTR19 ^ SHR10")]),
  "A rotate is (x &gt;&gt; n) | (x &lt;&lt; (32 - n)).", "vol24.html#crysha"),

Q("sha512sig", "SHA-512 sigma functions", "Security", "Hashes", 1, "sha512sig",
  "  input  logic [63:0] x,\n  output logic [63:0] bs0, bs1, ss0, ss1",
  "  function automatic [63:0] rotr(input [63:0] v, input integer n); rotr = (v >> n) | (v << (64 - n)); endfunction\n"
  "  assign bs0 = rotr(x, 28) ^ rotr(x, 34) ^ rotr(x, 39);\n  assign bs1 = rotr(x, 14) ^ rotr(x, 18) ^ rotr(x, 41);\n"
  "  assign ss0 = rotr(x, 1) ^ rotr(x, 8) ^ (x >> 7);\n  assign ss1 = rotr(x, 19) ^ rotr(x, 61) ^ (x >> 6);",
  "<p>The SHA-512 (and SHA-384) functions of one 64-bit word.</p>" + T([
   ("bs0", "out", "64", "&#931;0 = ROTR28 ^ ROTR34 ^ ROTR39"), ("bs1", "out", "64", "&#931;1 = ROTR14 ^ ROTR18 ^ ROTR41"),
   ("ss0", "out", "64", "&#963;0 = ROTR1 ^ ROTR8 ^ SHR7"), ("ss1", "out", "64", "&#963;1 = ROTR19 ^ ROTR61 ^ SHR6")]),
  "Same structure as SHA-256, 64-bit words and other amounts.", "vol24.html#crysha"),

Q("chmaj", "Choose and majority", "Security", "Hashes", 1, "chmaj",
  "  input  logic [31:0] a, b, c,\n  output logic [31:0] ch, maj",
  "  assign ch = (a & b) ^ (~a & c);\n  assign maj = (a & b) ^ (a & c) ^ (b & c);",
  "<p>The SHA-2 bitwise functions: <code>ch</code>: for each bit, b where a is 1, c where a is 0. <code>maj</code>: the majority of a, b and c.</p>",
  "Ch is a bitwise multiplexer selected by a.", "vol24.html#crysha"),

Q("sha256w", "SHA-256 message schedule word", "Security", "Hashes", 2, "sha256w",
  "  input  logic [31:0] w16, w15, w7, w2,\n  output logic [31:0] w",
  "  function automatic [31:0] rotr(input [31:0] v, input integer n); rotr = (v >> n) | (v << (32 - n)); endfunction\n"
  "  wire [31:0] s0 = rotr(w15, 7) ^ rotr(w15, 18) ^ (w15 >> 3);\n  wire [31:0] s1 = rotr(w2, 17) ^ rotr(w2, 19) ^ (w2 >> 10);\n  assign w = s1 + w7 + s0 + w16;",
  "<p>One new schedule word: W[t] = &#963;1(W[t-2]) + W[t-7] + &#963;0(W[t-15]) + W[t-16], all modulo 2<sup>32</sup>. Inputs are named by their distance back (w2 = W[t-2] and so on).</p>",
  "Four-input 32-bit addition; overflow wraps.", "vol24.html#crysha"),

Q("sha256rnd", "One SHA-256 round", "Security", "Hashes", 3, "sha256rnd",
  "  input  logic [31:0] a, b, c, d, e, f, g, h, k, w,\n  output logic [31:0] na, ne",
  "  function automatic [31:0] rotr(input [31:0] v, input integer n); rotr = (v >> n) | (v << (32 - n)); endfunction\n"
  "  wire [31:0] t1 = h + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + k + w;\n"
  "  wire [31:0] t2 = (rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c));\n  assign na = t1 + t2;\n  assign ne = d + t1;",
  "<p>The two new working words of a SHA-256 round. T1 = h + &#931;1(e) + Ch(e,f,g) + K[t] + W[t]; T2 = &#931;0(a) + Maj(a,b,c); new a = T1 + T2; new e = d + T1. (The other six words only shift: b=a, c=b, d=c, f=e, g=f, h=g.)</p>",
  "Build T1 and T2 from the functions of the previous problems.", "vol24.html#crysha"),

Q("aesxtime", "GF(2^8) multiply by 2 and 3", "Security", "AES", 1, "aesxtime",
  "  input  logic [7:0] b,\n  output logic [7:0] m2, m3",
  "  assign m2 = {b[6:0], 1'b0} ^ (b[7] ? 8'h1B : 8'h00);\n  assign m3 = m2 ^ b;",
  "<p>AES field arithmetic modulo x<sup>8</sup> + x<sup>4</sup> + x<sup>3</sup> + x + 1. <code>m2</code> = xtime(b): shift left, XOR 0x1B if the top bit was 1. <code>m3</code> = 3&#183;b = xtime(b) XOR b.</p>",
  "xtime(0x80) = 0x1B.", "vol24.html#cryaes"),

Q("gfmul8", "GF(2^8) multiplier", "Security", "AES", 2, "gfmul8",
  "  input  logic [7:0] a, b,\n  output logic [7:0] p",
  "  always_comb begin\n    logic [7:0] x, y; x = a; y = b; p = 0;\n    for (int i = 0; i < 8; i++) begin\n      if (y[0]) p = p ^ x;\n      x = {x[6:0], 1'b0} ^ (x[7] ? 8'h1B : 8'h00);\n      y = y >> 1;\n    end\n  end",
  "<p>Full multiplication of two bytes in the AES field (polynomial 0x11B): for each bit of b from bit 0, if set XOR the current a into the product, then a = xtime(a). Example: 0x57 &#183; 0x83 = 0xC1.</p>",
  "Russian-peasant multiplication with XOR instead of add.", "vol24.html#cryaes"),

Q("aesmixcol", "AES MixColumns on one column", "Security", "AES", 2, "aesmixcol",
  "  input  logic [31:0] c,\n  output logic [31:0] m",
  "  function automatic [7:0] x2(input [7:0] v); x2 = {v[6:0], 1'b0} ^ (v[7] ? 8'h1B : 8'h00); endfunction\n"
  "  wire [7:0] s0 = c[31:24], s1 = c[23:16], s2 = c[15:8], s3 = c[7:0];\n"
  "  assign m[31:24] = x2(s0) ^ (x2(s1) ^ s1) ^ s2 ^ s3;\n  assign m[23:16] = s0 ^ x2(s1) ^ (x2(s2) ^ s2) ^ s3;\n"
  "  assign m[15:8]  = s0 ^ s1 ^ x2(s2) ^ (x2(s3) ^ s3);\n  assign m[7:0]   = (x2(s0) ^ s0) ^ s1 ^ s2 ^ x2(s3);",
  "<p>Multiply one state column <code>c = {s0, s1, s2, s3}</code> (s0 in the top byte) by the circulant matrix with rows [2 3 1 1], [1 2 3 1], [1 1 2 3], [3 1 1 2] in GF(2<sup>8</sup>). Test vector: db 13 53 45 &#8594; 8e 4d a1 bc.</p>",
  "3&#183;x = xtime(x) ^ x.", "vol24.html#cryaes"),

Q("aesshift", "AES ShiftRows", "Security", "AES", 1, "aesshift",
  "  input  logic [127:0] s,\n  output logic [127:0] o",
  "  function automatic [7:0] byt(input [127:0] v, input integer i); byt = v[127 - 8*i -: 8]; endfunction\n"
  "  always_comb for (int c = 0; c < 4; c++) for (int r = 0; r < 4; r++) o[127 - 8*(4*c + r) -: 8] = byt(s, 4*((c + r) % 4) + r);",
  "<p>The state is 16 bytes, byte 0 in s[127:120] and byte 15 in s[7:0], stored column by column: byte index = 4&#183;column + row. ShiftRows rotates row r left by r positions: out[row r, column c] = in[row r, column (c + r) mod 4].</p>",
  "Row 0 stays; row 1 moves one column left, row 2 two, row 3 three.", "vol24.html#cryaes"),

Q("aessbox", "AES S-box", "Security", "AES", 2, "aessbox",
  "  input  logic [7:0] x,\n  output logic [7:0] y",
  SBOX_FN + "\n  assign y = sb(x);",
  "<p>The AES substitution box: y = affine(x<sup>-1</sup>) in GF(2<sup>8</sup>), with 0 mapping to 0 before the affine step (constant 0x63). Checks: S(00) = 63, S(01) = 7C, S(53) = ED, S(FF) = 16. A 256-entry case table is the expected implementation; computing the inverse in logic is also accepted.</p>",
  "Generate the table with a short script from the definition, or copy it from FIPS 197.", "vol24.html#cryaes"),

Q("aeskeyw", "AES-128 key expansion word", "Security", "AES", 3, "aeskeyw",
  "  input  logic [31:0] w4, w1,\n  input  logic [7:0]  rcon,\n  input  logic        first,\n  output logic [31:0] w",
  SBOX_FN + "\n  wire [31:0] rot = {w1[23:0], w1[31:24]};\n  wire [31:0] sub = {sb(rot[31:24]), sb(rot[23:16]), sb(rot[15:8]), sb(rot[7:0])};\n  assign w = first ? (w4 ^ sub ^ {rcon, 24'h0}) : (w4 ^ w1);",
  "<p>One word of the AES-128 key schedule: w[i] = w[i-4] XOR temp. When <code>first</code> (i mod 4 = 0), temp = SubWord(RotWord(w[i-1])) XOR {rcon, 00, 00, 00}; otherwise temp = w[i-1]. RotWord moves the top byte to the bottom; SubWord applies the S-box to each byte.</p>",
  "Reuse the S-box; RotWord is {w[23:0], w[31:24]}.", "vol24.html#cryaes"),

Q("ctrinc32", "GCM counter increment", "Security", "AES", 1, "ctrinc32",
  "  input  logic [127:0] cb,\n  output logic [127:0] nx",
  "  assign nx = {cb[127:32], cb[31:0] + 32'd1};",
  "<p>AES-GCM's inc32: add 1 to the low 32 bits of the 128-bit counter block, modulo 2<sup>32</sup>; the upper 96 bits (the IV) never change.</p>",
  "Only the low word increments and it wraps.", "vol24.html#crymac"),

Q("tagcmp", "Constant-time tag compare", "Security", "AES", 2, "tagcmp",
  "  input  logic [127:0] t, r,\n  input  logic [4:0]   len,\n  output logic         ok",
  "  logic [15:0] diff;\n  always_comb for (int i = 0; i < 16; i++) diff[i] = (t[127 - 8*i -: 8] != r[127 - 8*i -: 8]) && (i < len);\n  assign ok = len >= 5'd4 && len <= 5'd16 && diff == 0;",
  "<p>Check a received authentication tag <code>r</code> against the computed tag <code>t</code>, comparing only the first <code>len</code> bytes (byte 0 in bits 127:120). Lengths below 4 or above 16 are rejected. The design must evaluate every byte (no early exit), which a combinational comparison does by construction.</p>",
  "Build a per-byte difference vector, mask it by length, then reduce.", "vol24.html#crymac"),

Q("otpword", "OTP word with write-once bits and lock", "Security", "Keys and boot", 2, "otpword",
  "  input  logic       clk, rst, prog, lock, rd_eng, rd_bus,\n  input  logic [7:0] din,\n  output logic [7:0] word,\n  output logic       locked,\n  output logic [7:0] eng, bus",
  "  always_ff @(posedge clk)\n    if (rst) begin word <= 0; locked <= 0; end\n    else begin\n      if (prog && !locked) word <= word | din;\n      if (lock) locked <= 1;\n    end\n  assign eng = rd_eng ? word : 8'h00;\n  assign bus = (rd_bus && !locked) ? word : 8'h00;",
  "<p>A model of one OTP key word. Programming (<code>prog</code>) can only set bits (0 &#8594; 1), never clear them, and is ignored once <code>locked</code>. <code>lock</code> sets the sticky lock. The crypto engine port <code>eng</code> always reads the word when requested; the bus port <code>bus</code> reads it only while unlocked, else returns 0. (Reset here stands for a fresh model; real OTP keeps its value.)</p>",
  "OR the new data in; gate the bus read with the lock.", "vol24.html#cryotp", R, 14),

Q("lcstate", "Lifecycle state machine", "Security", "Keys and boot", 3, "lcstate",
  "  input  logic       clk, rst, req,\n  input  logic [2:0] tgt,\n  output logic [2:0] st,\n  output logic       dbg_en, err",
  "  wire ok = (tgt == 3'd5 && st != 3'd5) ||\n            (st == 3'd0 && tgt == 3'd1) ||\n            (st == 3'd1 && (tgt == 3'd2 || tgt == 3'd3)) ||\n            (st == 3'd2 && tgt == 3'd3) ||\n            (st == 3'd3 && tgt == 3'd4);\n"
  "  always_ff @(posedge clk)\n    if (rst) begin st <= 3'd0; err <= 0; end\n    else if (req) begin if (ok) begin st <= tgt; err <= 0; end else err <= 1; end\n  assign dbg_en = st == 3'd1 || st == 3'd2 || st == 3'd4;",
  "<p>A device lifecycle that only moves forward. States: 0 RAW, 1 TEST, 2 DEV, 3 PROD, 4 RMA, 5 SCRAP. On <code>req</code>, move to <code>tgt</code> if the transition is allowed, clearing <code>err</code>; otherwise stay and set <code>err</code>.</p><table><tr><th>From</th><th>Allowed targets</th></tr><tr><td>RAW</td><td>TEST, SCRAP</td></tr><tr><td>TEST</td><td>DEV, PROD, SCRAP</td></tr><tr><td>DEV</td><td>PROD, SCRAP</td></tr><tr><td>PROD</td><td>RMA, SCRAP</td></tr><tr><td>RMA</td><td>SCRAP</td></tr><tr><td>SCRAP</td><td>none</td></tr></table><p>Debug is enabled (<code>dbg_en</code>) only in TEST, DEV and RMA.</p>",
  "List the legal pairs; everything else is an error.", "vol24.html#cryotp", R, 14),

Q("antirb", "Anti-rollback check and update", "Security", "Keys and boot", 2, "antirb",
  "  input  logic       clk, rst, commit,\n  input  logic [3:0] ver,\n  output logic [7:0] fuse,\n  output logic [3:0] minv,\n  output logic       accept",
  "  assign minv = fuse[0] + fuse[1] + fuse[2] + fuse[3] + fuse[4] + fuse[5] + fuse[6] + fuse[7];\n  assign accept = ver >= minv;\n"
  "  wire [7:0] th = ver >= 4'd8 ? 8'hFF : 8'((9'd1 << ver) - 9'd1);\n  always_ff @(posedge clk) if (rst) fuse <= 0; else if (commit && accept) fuse <= fuse | th;",
  "<p>The minimum security version is stored as a thermometer of fuse bits: <code>minv</code> = number of blown fuses (0..8). An image with version <code>ver</code> is accepted if ver &#8805; minv. On <code>commit</code> of an accepted image, blow fuses so the count becomes min(ver, 8): OR in a thermometer code with ver ones. Fuses never clear.</p>",
  "Thermometer of ver: (1 &lt;&lt; ver) - 1, saturating at 8 ones.", "vol24.html#cryboot", R, 14),

Q("keysel", "Boot key check with revocation", "Security", "Keys and boot", 2, "keysel",
  "  input  logic [15:0] h, k0, k1, k2, k3,\n  input  logic [3:0]  rev,\n  output logic         ok,\n  output logic [1:0]  idx",
  "  wire [3:0] m = {h == k3 && !rev[3], h == k2 && !rev[2], h == k1 && !rev[1], h == k0 && !rev[0]};\n  assign ok = |m;\n  assign idx = m[0] ? 2'd0 : m[1] ? 2'd1 : m[2] ? 2'd2 : m[3] ? 2'd3 : 2'd0;",
  "<p>The boot ROM hashes the image's public key (<code>h</code>, shortened to 16 bits here) and looks for it among four key-hash slots in OTP. A slot matches only if its revocation bit is 0. <code>ok</code> = some slot matches; <code>idx</code> = the lowest matching slot (0 when none).</p>",
  "A match vector and a priority encoder.", "vol24.html#cryboot"),

Q("dualchk", "Glitch-resistant check encoding", "Security", "Keys and boot", 1, "dualchk",
  "  input  logic [3:0] c1, c2,\n  output logic       go, alarm",
  "  assign go = c1 == 4'b1010 && c2 == 4'b0101;\n  assign alarm = !go && !(c1 == 4'b0101 && c2 == 4'b1010);",
  "<p>Two independent signature checks report with multi-bit codes instead of single bits, so one glitch cannot forge a pass: PASS is c1 = 1010 with c2 = 0101; FAIL is c1 = 0101 with c2 = 1010. <code>go</code> only for PASS. Any other combination is impossible in normal operation and raises <code>alarm</code>.</p>",
  "Two legal codewords; everything else is tampering.", "vol24.html#cryboot"),

Q("rctest", "Entropy repetition count test", "Security", "Keys and boot", 2, "rctest",
  "  input  logic       clk, rst, v,\n  input  logic [3:0] s,\n  output logic       fail,\n  output logic [2:0] run",
  "  logic [3:0] last;\n  always_ff @(posedge clk)\n    if (rst) begin last <= 0; run <= 0; fail <= 0; end\n    else if (v) begin\n      last <= s;\n      if (run != 0 && s == last) begin if (run != 3'd7) run <= run + 1'b1; if (run + 1'b1 >= 3'd5) fail <= 1; end\n      else run <= 3'd1;\n    end",
  "<p>SP 800-90B repetition count test on 4-bit noise samples with cutoff 5. For each valid sample: if it equals the previous sample, the run length grows (saturating at 7); otherwise the run restarts at 1 (the first sample also starts at 1). When the run reaches 5, set the sticky <code>fail</code>.</p>",
  "Compare with the previous sample; count runs; fail at the cutoff.", "vol24.html#crytrng", R, 14),

Q("nttbfly", "NTT butterfly (scaled-down ML-KEM)", "Security", "Post-quantum", 3, "nttbfly",
  "  input  logic [4:0] a, b, w,\n  output logic [4:0] x, y",
  "  wire [9:0] p = w * b;\n  wire [4:0] t = 5'(p % 10'd17);\n  wire [5:0] s = a + t;\n  assign x = 5'(s % 6'd17);\n  assign y = 5'(({1'b0, a} + 6'd17 - {1'b0, t}) % 6'd17);",
  "<p>The Cooley-Tukey butterfly of ML-KEM's number-theoretic transform, scaled down to q = 17 and 5-bit values so it can be proved in seconds (ML-KEM uses q = 3329 and 12-bit values with exactly this structure): t = w&#183;b mod q, x = (a + t) mod q, y = (a - t) mod q as a value 0..q-1. Inputs may be any 5-bit values, including ones &#8805; q.</p>",
  "Same as an FFT butterfly, with modular arithmetic instead of complex numbers; add q before subtracting so the value stays positive.", "vol24.html#pqc"),

Q("keccakchi", "Keccak chi step", "Security", "Post-quantum", 1, "keccakchi",
  "  input  logic [24:0] a,\n  output logic [24:0] o",
  "  always_comb for (int y = 0; y < 5; y++) for (int x = 0; x < 5; x++)\n    o[5*y + x] = a[5*y + x] ^ (~a[5*y + (x + 1) % 5] & a[5*y + (x + 2) % 5]);",
  "<p>The only non-linear step of Keccak (SHA-3, SHAKE), on one 5 &#215; 5 slice: bit (x, y) is a[5y + x]; o[x, y] = a[x, y] XOR (NOT a[x+1, y] AND a[x+2, y]), indices mod 5.</p>",
  "Each row of five bits is processed independently.", "vol24.html#crysha"),
]
