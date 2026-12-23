"""Proving Ground problem set, part 4: design for test, mixed-signal digital, power control, protocol compliance and ECC.

Same conventions as part 3: a port list shared by the starter and the reference, and a body for the reference.
"""
from lab_problems3 import Q, T
R = ("rst", 1)

PROBLEMS4 = [
# ================================================================ design for test
Q("scanreg4", "Mux-D scan register", "DFT", "Scan", 1, "scanreg4",
  "  input  logic       clk, rst, se, si,\n  input  logic [3:0] d,\n  output logic [3:0] q,\n  output logic       so",
  "  always_ff @(posedge clk) if (rst) q <= 0; else if (se) q <= {q[2:0], si}; else q <= d;\n  assign so = q[3];",
  "<p>Four mux-D scan flops in one chain. Functional mode (<code>se</code> = 0) captures <code>d</code>; shift mode (<code>se</code> = 1) shifts <code>si</code> into <code>q[0]</code>, q[0] into q[1] and so on. <code>so</code> is the last flop, <code>q[3]</code>.</p>",
  "Each flop's next value is a 2:1 mux of its functional input and the previous flop.", "vol20.html#scandesign", R, 16),

Q("misr8", "8-bit MISR", "DFT", "BIST", 2, "misr8",
  "  input  logic       clk, rst, en,\n  input  logic [7:0] d,\n  output logic [7:0] sig",
  "  wire fb = sig[7];\n  always_ff @(posedge clk) if (rst) sig <= 0; else if (en) sig <= {sig[6:0], 1'b0} ^ (fb ? 8'h71 : 8'h00) ^ d;",
  "<p>A multiple-input signature register for x<sup>8</sup> + x<sup>6</sup> + x<sup>5</sup> + x<sup>4</sup> + 1 in Galois form: when <code>en</code>, shift left by one, XOR in <code>8'h71</code> if the bit shifted out (old sig[7]) was 1, and XOR in the eight response bits <code>d</code>.</p>",
  "next = (sig &lt;&lt; 1) ^ (sig[7] ? 8'h71 : 0) ^ d.", "vol20.html#lbist", R, 16),

Q("prpgps", "PRPG with phase shifter", "DFT", "BIST", 2, "prpgps",
  "  input  logic       clk, rst, en,\n  output logic [3:0] s,\n  output logic [2:0] ch",
  "  always_ff @(posedge clk) if (rst) s <= 4'b0001; else if (en) s <= {s[2:0], s[3] ^ s[2]};\n  assign ch = {s[3] ^ s[1], s[2] ^ s[0], s[1] ^ s[0]};",
  "<p>A 4-bit LFSR for x<sup>4</sup> + x<sup>3</sup> + 1: seed 0001, each enabled cycle shift left and put <code>s[3] ^ s[2]</code> in bit 0. A phase shifter feeds three scan chains: <code>ch[0] = s[1]^s[0]</code>, <code>ch[1] = s[2]^s[0]</code>, <code>ch[2] = s[3]^s[1]</code>.</p>",
  "The phase shifter is purely combinational XORs of the LFSR state.", "vol20.html#lbist", R, 20),

Q("occ2p", "On-chip clock controller pulse gate", "DFT", "At-speed", 3, "occ2p",
  "  input  logic       clk, rst, se, trig,\n  output logic       cken,\n  output logic [1:0] cnt",
  "  logic armed;\n  always_ff @(posedge clk)\n    if (rst) begin armed <= 0; cnt <= 0; end\n    else if (se) begin armed <= 0; cnt <= 0; end\n    else if (!armed && cnt == 0 && trig) begin armed <= 1; cnt <= 2'd2; end\n    else if (cnt != 0) cnt <= cnt - 1'b1;\n  assign cken = !se && cnt != 0;",
  "<p>In capture (<code>se</code> = 0) the controller releases exactly two fast clock pulses after <code>trig</code>, once per capture window. Registers: <code>armed</code> and a pulse counter <code>cnt</code>.</p>" + T([
   ("se", "in", "1", "1 = shift: clear armed and cnt"), ("trig", "in", "1", "start request; accepted only when not armed and cnt = 0"),
   ("cnt", "out", "2", "loads 2 on an accepted trig, then counts down to 0"), ("cken", "out", "1", "clock enable: !se and cnt != 0")]),
  "armed stays 1 until the next shift, so a second trig in the same capture window is ignored.", "vol20.html#atspeed", R, 14),

Q("marchaddr", "March address generator", "DFT", "Memory BIST", 2, "marchaddr",
  "  input  logic       clk, rst, start, down,\n  output logic [3:0] addr,\n  output logic       busy, last",
  "  always_ff @(posedge clk)\n    if (rst) begin busy <= 0; addr <= 0; end\n    else if (!busy && start) begin busy <= 1; addr <= down ? 4'hF : 4'h0; end\n    else if (busy) begin if (last) busy <= 0; else addr <= down ? addr - 1'b1 : addr + 1'b1; end\n  assign last = busy && (down ? addr == 4'h0 : addr == 4'hF);",
  "<p>Visits all 16 addresses of a March element, up (0..15) or down (15..0). <code>start</code> while idle begins at the first address for the direction; each busy cycle moves one address; <code>last</code> is 1 on the final address, after which busy clears. <code>down</code> is read every cycle (hold it constant during an element).</p>",
  "last depends on busy, the direction and the end address.", "vol20.html#mbistrep", R, 20),

Q("bistcmp", "MBIST comparator with fail capture", "DFT", "Memory BIST", 2, "bistcmp",
  "  input  logic       clk, rst, chk,\n  input  logic [3:0] addr,\n  input  logic [7:0] exp, act,\n  output logic       fail,\n  output logic [3:0] faddr,\n  output logic [7:0] fbits",
  "  wire mis = chk && (exp != act);\n  always_ff @(posedge clk)\n    if (rst) begin fail <= 0; faddr <= 0; fbits <= 0; end\n    else if (mis && !fail) begin fail <= 1; faddr <= addr; fbits <= exp ^ act; end",
  "<p>When <code>chk</code> is 1, compare the read data <code>act</code> with the expected <code>exp</code>. On the <b>first</b> mismatch set the sticky <code>fail</code>, and capture the address and the failing bit positions (<code>exp ^ act</code>). Later mismatches change nothing.</p>",
  "Capture only while fail is still 0.", "vol20.html#mbistrep", R, 12),

Q("tapfsm", "JTAG TAP controller", "DFT", "JTAG", 3, "tapfsm",
  "  input  logic       clk, rst, tms,\n  output logic [3:0] st",
  "  always_ff @(posedge clk)\n    if (rst) st <= 4'd0;\n    else case (st)\n      4'd0:  st <= tms ? 4'd0 : 4'd1;\n      4'd1:  st <= tms ? 4'd2 : 4'd1;\n      4'd2:  st <= tms ? 4'd9 : 4'd3;\n      4'd3:  st <= tms ? 4'd5 : 4'd4;\n      4'd4:  st <= tms ? 4'd5 : 4'd4;\n      4'd5:  st <= tms ? 4'd8 : 4'd6;\n      4'd6:  st <= tms ? 4'd7 : 4'd6;\n      4'd7:  st <= tms ? 4'd8 : 4'd4;\n      4'd8:  st <= tms ? 4'd2 : 4'd1;\n      4'd9:  st <= tms ? 4'd0 : 4'd10;\n      4'd10: st <= tms ? 4'd12 : 4'd11;\n      4'd11: st <= tms ? 4'd12 : 4'd11;\n      4'd12: st <= tms ? 4'd15 : 4'd13;\n      4'd13: st <= tms ? 4'd14 : 4'd13;\n      4'd14: st <= tms ? 4'd15 : 4'd11;\n      default: st <= tms ? 4'd2 : 4'd1;\n    endcase",
  "<p>The IEEE 1149.1 TAP state machine, advanced on each clock by <code>tms</code>. Synchronous <code>rst</code> goes to Test-Logic-Reset. Use this encoding for <code>st</code>:</p><table><tr><th>st</th><th>State</th><th>st</th><th>State</th></tr><tr><td>0</td><td>Test-Logic-Reset</td><td>8</td><td>Update-DR</td></tr><tr><td>1</td><td>Run-Test/Idle</td><td>9</td><td>Select-IR</td></tr><tr><td>2</td><td>Select-DR</td><td>10</td><td>Capture-IR</td></tr><tr><td>3</td><td>Capture-DR</td><td>11</td><td>Shift-IR</td></tr><tr><td>4</td><td>Shift-DR</td><td>12</td><td>Exit1-IR</td></tr><tr><td>5</td><td>Exit1-DR</td><td>13</td><td>Pause-IR</td></tr><tr><td>6</td><td>Pause-DR</td><td>14</td><td>Exit2-IR</td></tr><tr><td>7</td><td>Exit2-DR</td><td>15</td><td>Update-IR</td></tr></table>",
  "Draw the standard diagram; every state has one tms=0 and one tms=1 successor.", "vol20.html#jtagijtag", R, 16),

Q("idcodedr", "JTAG data register: capture, shift, update", "DFT", "JTAG", 2, "idcodedr",
  "  input  logic       clk, rst, cap, sh, upd, tdi,\n  output logic       tdo,\n  output logic [7:0] q",
  "  logic [7:0] sr;\n  always_ff @(posedge clk)\n    if (rst) begin sr <= 0; q <= 0; end\n    else begin\n      if (cap) sr <= 8'hA5; else if (sh) sr <= {tdi, sr[7:1]};\n      if (upd) q <= sr;\n    end\n  assign tdo = sr[0];",
  "<p>An 8-bit test data register. <code>cap</code> loads the shift stage with the constant <code>8'hA5</code> (the device ID); otherwise <code>sh</code> shifts right with <code>tdi</code> entering bit 7 (LSB leaves first on <code>tdo = sr[0]</code>); <code>upd</code> copies the shift stage to the parallel output <code>q</code> (using the shift stage's value before this cycle's capture or shift).</p>",
  "Two registers: a shift stage and an update stage. Capture has priority over shift.", "vol20.html#jtagijtag", R, 16),

Q("sibseg", "Segment insertion bit", "DFT", "IJTAG", 3, "sibseg",
  "  input  logic clk, rst, sh, upd, si, fso,\n  output logic so, fsi, open",
  "  logic s;\n  always_ff @(posedge clk)\n    if (rst) begin s <= 0; open <= 0; end\n    else begin\n      if (sh) s <= open ? fso : si;\n      if (upd) open <= s;\n    end\n  assign so = s;\n  assign fsi = si;",
  "<p>An IEEE 1687 SIB. Its shift bit <code>s</code> is the scan output. When the segment is open, the scan path goes si &#8594; segment (<code>fsi</code>) &#8594; segment output <code>fso</code> &#8594; s; when closed, si &#8594; s directly. <code>upd</code> copies s into <code>open</code>. <code>fsi</code> always equals si.</p>",
  "The mux in front of the shift bit selects fso when open.", "vol20.html#jtagijtag", R, 16),

Q("xmaskcomp", "X-masking compactor", "DFT", "Compression", 1, "xmaskcomp",
  "  input  logic [7:0] ch, mask,\n  output logic [1:0] o",
  "  wire [7:0] k = ch & ~mask;\n  assign o = {^k[7:4], ^k[3:0]};",
  "<p>Eight scan chain outputs compact into two: <code>o[0]</code> is the XOR of chains 0-3 and <code>o[1]</code> of chains 4-7, after forcing masked chains (<code>mask[i]</code> = 1) to 0.</p>",
  "Mask with AND-NOT, then two XOR reductions.", "vol20.html#dftcomp"),

Q("edtdec", "Linear decompressor", "DFT", "Compression", 2, "edtdec",
  "  input  logic       clk, rst, en,\n  input  logic [1:0] in,\n  output logic [3:0] r,\n  output logic [5:0] chains",
  "  always_ff @(posedge clk) if (rst) r <= 0; else if (en) r <= {r[2:0], r[3] ^ in[0]} ^ {in[1], 3'b000};\n  assign chains = {r[3]^r[0], r[2]^r[1], r[3]^r[2], r[1]^r[0], r[2]^r[0], r[3]^r[1]};",
  "<p>A tiny continuous-flow decompressor: a 4-bit ring register fed by two tester channels, expanded to six chains. When <code>en</code>: next r = {r[2:0], r[3] ^ in[0]} with <code>in[1]</code> XORed into bit 3. The phase shifter: <code>chains = {r3^r0, r2^r1, r3^r2, r1^r0, r2^r0, r3^r1}</code> (MSB first).</p>",
  "Write the next state exactly as specified; the outputs are XORs of state bits.", "vol20.html#dftcomp", R, 16),

Q("bisrmap", "Spare-row repair remap", "DFT", "Memory repair", 2, "bisrmap",
  "  input  logic [5:0] row,\n  input  logic [5:0] bad0, bad1,\n  input  logic       v0, v1,\n  output logic [6:0] prow",
  "  assign prow = (v0 && row == bad0) ? 7'd64 : (v1 && row == bad1) ? 7'd65 : {1'b0, row};",
  "<p>A 64-row memory has two spare rows, physical rows 64 and 65. If repair entry 0 is valid (<code>v0</code>) and the logical row equals <code>bad0</code>, use row 64; else if entry 1 matches, row 65; otherwise the physical row is the logical row. Entry 0 has priority.</p>",
  "Two comparators and a priority mux.", "vol20.html#mbistrep"),

Q("fusereg", "Fuse shadow register with lock", "DFT", "Memory repair", 2, "fusereg",
  "  input  logic       clk, rst, sh, sin, lock,\n  output logic [7:0] f,\n  output logic       locked",
  "  always_ff @(posedge clk)\n    if (rst) begin f <= 0; locked <= 0; end\n    else begin\n      if (sh && !locked) f <= {sin, f[7:1]};\n      if (lock) locked <= 1;\n    end",
  "<p>At power-up the fuse values are shifted serially into a shadow register: when <code>sh</code>, shift right with <code>sin</code> entering bit 7. <code>lock</code> sets the sticky <code>locked</code> flag; once locked (from the next cycle), shifting is ignored until reset.</p>",
  "Gate the shift with the current value of locked.", "vol20.html#mbistrep", R, 16),

Q("flushchk", "Scan flush checker", "DFT", "Scan", 2, "flushchk",
  "  input  logic       clk, rst, v, so,\n  output logic       err,\n  output logic [1:0] ph",
  "  wire e = ph[1];\n  always_ff @(posedge clk)\n    if (rst) begin ph <= 0; err <= 0; end\n    else if (v) begin ph <= ph + 1'b1; if (so != e) err <= 1; end",
  "<p>The chain integrity test shifts the repeating pattern 0011 0011 ... out of a chain. For each valid bit (<code>v</code>), the expected value is bit 1 of a 2-bit phase counter <code>ph</code> (0, 0, 1, 1, ...), which then advances. Set sticky <code>err</code> on any mismatch.</p>",
  "Expected bit = ph[1] before incrementing.", "vol20.html#scandesign", R, 16),

Q("lbistctl", "LBIST pattern controller", "DFT", "BIST", 2, "lbistctl",
  "  input  logic       clk, rst, go,\n  output logic       shift, capture, done,\n  output logic [2:0] bitc,\n  output logic [2:0] pat",
  "  typedef enum logic [1:0] {IDLE, SH, CAP, DONE} s_t; s_t s;\n  always_ff @(posedge clk)\n    if (rst) begin s <= IDLE; bitc <= 0; pat <= 0; end\n    else case (s)\n      IDLE: if (go) begin s <= SH; bitc <= 0; pat <= 0; end\n      SH:   if (bitc == 3'd4) s <= CAP; else bitc <= bitc + 1'b1;\n      CAP:  begin bitc <= 0; if (pat == 3'd5) s <= DONE; else begin pat <= pat + 1'b1; s <= SH; end end\n      DONE: s <= DONE;\n    endcase\n  assign shift = s == SH;\n  assign capture = s == CAP;\n  assign done = s == DONE;",
  "<p>Runs 6 patterns on a 5-flop chain. After <code>go</code> (from idle) it shifts for 5 cycles (<code>bitc</code> 0..4), captures for 1 cycle, and repeats; after the capture of pattern 5 (<code>pat</code> counts 0..5) it stays done until reset.</p>" + T([
   ("shift", "out", "1", "1 in the shift state"), ("capture", "out", "1", "1 in the capture state"), ("done", "out", "1", "1 in the done state"),
   ("bitc", "out", "3", "cleared on go and in capture; counts 0..4 in shift"), ("pat", "out", "3", "cleared on go; increments after each capture except the last")]),
  "Four states: idle, shift, capture, done.", "vol20.html#lbist", R, 24),

Q("tmmux", "Test-mode clock and reset control", "DFT", "Scan", 1, "tmmux",
  "  input  logic tm, fclk, tclk, frst, trst,\n  output logic clk_o, rst_o",
  "  assign clk_o = tm ? tclk : fclk;\n  assign rst_o = tm ? trst : frst;",
  "<p>In test mode (<code>tm</code> = 1) a block's clock and reset come from the tester-controlled <code>tclk</code> and <code>trst</code>; otherwise from the functional sources. (Real designs use a glitch-free clock mux cell; this problem is about the selection.)</p>",
  "Two 2:1 multiplexers selected by tm.", "vol20.html#dftrtl"),

# ================================================================ mixed-signal digital
Q("sar4", "SAR logic", "Mixed-signal", "Converters", 3, "sar4",
  "  input  logic       clk, rst, start, cmp,\n  output logic [3:0] dac,\n  output logic       done",
  "  logic [3:0] bitp;\n  always_ff @(posedge clk)\n    if (rst) begin dac <= 0; bitp <= 0; done <= 0; end\n    else if (start) begin dac <= 4'b1000; bitp <= 4'b1000; done <= 0; end\n    else if (bitp != 0) begin\n      dac <= (cmp ? dac : (dac & ~bitp)) | (bitp >> 1);\n      bitp <= bitp >> 1;\n      if (bitp == 4'b0001) done <= 1;\n    end",
  "<p>The successive-approximation register of a 4-bit SAR ADC. <code>start</code> sets the trial code 1000 and the bit pointer to the MSB. Each following cycle the comparator says whether the input is at least the trial (<code>cmp</code> = 1: keep the current bit, 0: clear it), and the next lower bit is set as the new trial. After deciding bit 0, <code>done</code> = 1 and the code holds.</p>",
  "One-hot bit pointer: keep or clear the pointed bit, then set the next.", "vol22.html#amssar", R, 14),

Q("dsm1", "First-order sigma-delta modulator", "Mixed-signal", "Converters", 2, "dsm1",
  "  input  logic       clk, rst,\n  input  logic [3:0] x,\n  output logic       y,\n  output logic [4:0] acc",
  "  wire [4:0] sum = acc + {1'b0, x};\n  always_ff @(posedge clk) if (rst) acc <= 0; else acc <= sum[4] ? (sum - 5'd16) : sum;\n  assign y = sum[4];",
  "<p>A digital first-order modulator: each cycle add the 4-bit input to the accumulator; if the sum reaches 16, output <code>y</code> = 1 and subtract 16, else y = 0. The density of ones equals x/16.</p>",
  "The carry of the 5-bit sum is the output bit.", "vol22.html#amssd", R, 18),

Q("boxcar4", "Moving sum of a bitstream", "Mixed-signal", "Converters", 1, "boxcar4",
  "  input  logic       clk, rst, b,\n  output logic [2:0] s",
  "  logic [3:0] h;\n  always_ff @(posedge clk) if (rst) h <= 0; else h <= {h[2:0], b};\n  assign s = h[0] + h[1] + h[2] + h[3];",
  "<p>The simplest decimation filter stage: <code>s</code> is the number of ones among the last four input bits (held in a 4-bit history, newest in bit 0).</p>",
  "A shift register and a popcount.", "vol22.html#amssd", R, 12),

Q("th2bin", "Thermometer to binary with bubble correction", "Mixed-signal", "Converters", 2, "th2bin",
  "  input  logic [6:0] t,\n  output logic [2:0] n",
  "  logic [6:0] c;\n  always_comb begin\n    c[0] = t[0] | t[1];\n    for (int i = 1; i < 6; i++) c[i] = (t[i-1] & t[i]) | (t[i] & t[i+1]) | (t[i-1] & t[i+1]);\n    c[6] = t[5] & t[6];\n  end\n  assign n = c[0] + c[1] + c[2] + c[3] + c[4] + c[5] + c[6];",
  "<p>A flash ADC's comparators give a thermometer code that may contain a bubble. Correct each bit with a majority of three neighbours, <code>c[i] = maj(t[i-1], t[i], t[i+1])</code>, treating t[-1] as 1 and t[7] as 0; then <code>n</code> is the number of ones in c.</p>",
  "maj(a,b,c) = ab | bc | ac; the end bits use the fixed neighbours.", "vol22.html#amspipe"),

Q("dwa8", "Data-weighted averaging pointer", "Mixed-signal", "Converters", 3, "dwa8",
  "  input  logic       clk, rst,\n  input  logic [2:0] k,\n  output logic [2:0] p,\n  output logic [7:0] sel",
  "  wire [15:0] w = {8'h00, 8'(({1'b0, 8'h01} << k) - 1)} << p;\n  assign sel = w[7:0] | w[15:8];\n  always_ff @(posedge clk) if (rst) p <= 0; else p <= p + k;",
  "<p>A multi-bit DAC has 8 unit elements. Each cycle it needs <code>k</code> (0..7) of them: select k consecutive elements starting at pointer <code>p</code>, wrapping from 7 to 0, then advance p by k (mod 8). <code>sel[i]</code> = 1 for used elements.</p>",
  "Make k ones, rotate left by p within 8 bits.", "vol22.html#amssd", R, 12),

Q("hystcmp", "Comparator with hysteresis", "Mixed-signal", "Sensors", 1, "hystcmp",
  "  input  logic       clk, rst,\n  input  logic [7:0] t, hi, lo,\n  output logic       alarm",
  "  always_ff @(posedge clk) if (rst) alarm <= 0; else if (t >= hi) alarm <= 1; else if (t <= lo) alarm <= 0;",
  "<p>A temperature alarm from a digitised sensor: set when <code>t &#8805; hi</code>, cleared when <code>t &#8804; lo</code>, otherwise held. Set has priority.</p>",
  "Two thresholds and a register.", "vol22.html#amsmon", R, 12),

Q("lockdet", "PLL lock detector", "Mixed-signal", "Clocks", 2, "lockdet",
  "  input  logic       clk, rst, match,\n  output logic       lock,\n  output logic [2:0] cnt",
  "  always_ff @(posedge clk)\n    if (rst) begin cnt <= 0; lock <= 0; end\n    else if (!match) begin cnt <= 0; lock <= 0; end\n    else if (cnt == 3'd7) lock <= 1;\n    else cnt <= cnt + 1'b1;",
  "<p><code>match</code> is 1 each reference cycle in which the reference and feedback edges align within the window. Count consecutive matches; after 7 counted matches, the next match sets <code>lock</code>. Any mismatch clears the count and lock at once.</p>",
  "Saturating counter that stops at 7.", "vol22.html#amspll", R, 20),

Q("freqmeas", "Frequency counter", "Mixed-signal", "Clocks", 2, "freqmeas",
  "  input  logic       clk, rst, ev,\n  output logic [3:0] f,\n  output logic       upd",
  "  logic [2:0] t; logic [3:0] c;\n  always_ff @(posedge clk)\n    if (rst) begin t <= 0; c <= 0; f <= 0; end\n    else if (t == 3'd7) begin t <= 0; f <= c + {3'b0, ev}; c <= 0; end\n    else begin t <= t + 1'b1; c <= c + {3'b0, ev}; end\n  assign upd = t == 3'd0;",
  "<p>Count events (<code>ev</code>, a synchronised edge pulse) over windows of 8 clock cycles. At the last cycle of a window (timer <code>t</code> = 7) publish the window's count, including this cycle's event, to <code>f</code> and restart. <code>upd</code> is 1 in the first cycle of each window.</p>",
  "A window timer, a running count, and an output register.", "vol22.html#amsmon", R, 20),

Q("dacseg", "Segmented DAC decoder", "Mixed-signal", "Converters", 2, "dacseg",
  "  input  logic [3:0] code,\n  output logic [2:0] unary,\n  output logic [1:0] bin",
  "  assign unary = (3'd1 << code[3:2]) - 3'd1;\n  assign bin = code[1:0];",
  "<p>A 4-bit DAC with segmentation: the two MSBs drive three equal unary elements (thermometer code, value 4 each), the two LSBs drive binary-weighted elements directly.</p>",
  "Thermometer code of the top two bits.", "vol22.html#amsdac"),

Q("chopper", "Chopper modulation and demodulation", "Mixed-signal", "Calibration", 1, "chopper",
  "  input  logic              clk, rst,\n  input  logic signed [7:0] x,\n  output logic              ph,\n  output logic signed [7:0] y",
  "  always_ff @(posedge clk) if (rst) ph <= 0; else ph <= ~ph;\n  assign y = ph ? -x : x;",
  "<p>Chopper control: the phase <code>ph</code> toggles every cycle (0 after reset). The digital demodulator multiplies the sample by &#177;1: <code>y = -x</code> when ph = 1, else x.</p>",
  "A toggle flop and a conditional negation.", "vol22.html#amsnoise", R, 8),

# ================================================================ power control
Q("pgseq", "Power-gating sequencer", "Low power and security", "Power control", 3, "pgseq",
  "  input  logic       clk, rst, off_req, on_req, ack,\n  output logic       iso, save, pwr_en, restore,\n  output logic [2:0] st",
  "  always_ff @(posedge clk)\n    if (rst) st <= 3'd0;\n    else case (st)\n      3'd0: if (off_req) st <= 3'd1;\n      3'd1: st <= 3'd2;\n      3'd2: st <= 3'd3;\n      3'd3: if (on_req) st <= 3'd4;\n      3'd4: if (ack) st <= 3'd5;\n      3'd5: st <= 3'd0;\n      default: st <= 3'd0;\n    endcase\n  assign save = st == 3'd1;\n  assign iso = st != 3'd0;\n  assign pwr_en = !(st == 3'd2 || st == 3'd3);\n  assign restore = st == 3'd5;",
  "<p>Sequence a power domain off and on. Order matters: isolate, save, switch off; switch on, wait for the switch acknowledge, restore, release isolation.</p><table><tr><th>st</th><th>State</th><th>Next</th></tr><tr><td>0</td><td>ON</td><td>1 on off_req</td></tr><tr><td>1</td><td>SAVE (iso=1, save=1)</td><td>2</td></tr><tr><td>2</td><td>SWITCH OFF (pwr_en=0)</td><td>3</td></tr><tr><td>3</td><td>OFF</td><td>4 on on_req</td></tr><tr><td>4</td><td>WAIT ACK (pwr_en=1)</td><td>5 on ack</td></tr><tr><td>5</td><td>RESTORE (restore=1)</td><td>0</td></tr></table><p><code>iso</code> = 1 in every state except ON; <code>pwr_en</code> = 0 only in states 2 and 3.</p>",
  "Outputs are decoded from the state.", "vol21.html#pilp", R, 16),

Q("dvfsseq", "DVFS ordering", "Low power and security", "Power control", 2, "dvfsseq",
  "  input  logic       clk, rst, req, up, vok,\n  output logic       vset, fset, busy",
  "  typedef enum logic [1:0] {IDLE, V1, F, V2} s_t; s_t s; logic dir;\n  always_ff @(posedge clk)\n    if (rst) begin s <= IDLE; dir <= 0; end\n    else case (s)\n      IDLE: if (req) begin dir <= up; s <= up ? V1 : F; end\n      V1: if (vok) s <= F;\n      F: s <= dir ? IDLE : V2;\n      V2: if (vok) s <= IDLE;\n    endcase\n  assign vset = s == V1 || s == V2;\n  assign fset = s == F;\n  assign busy = s != IDLE;",
  "<p>Changing an operating point safely: going <b>up</b>, raise the voltage first (state V1, wait for <code>vok</code>), then the frequency (F, one cycle); going <b>down</b>, lower the frequency first (F), then the voltage (V2, wait for vok). <code>up</code> is sampled with <code>req</code> in idle. <code>vset</code> is 1 in V1 and V2, <code>fset</code> in F, <code>busy</code> outside idle.</p>",
  "Remember the direction when the request is accepted.", "vol21.html#pilp", R, 16),

# ================================================================ protocol compliance
Q("holdsrc", "Compliant VALID/READY source", "Protocols", "Handshakes", 2, "holdsrc",
  "  input  logic       clk, rst, push, ready,\n  input  logic [7:0] din,\n  output logic       valid,\n  output logic [7:0] data,\n  output logic       busy",
  "  always_ff @(posedge clk)\n    if (rst) begin valid <= 0; data <= 0; end\n    else if (!valid || ready) begin valid <= push; if (push) data <= din; end\n  assign busy = valid && !ready;",
  "<p>A one-entry output register that obeys the handshake rules: once <code>valid</code> is 1 it stays 1, with <code>data</code> unchanged, until <code>ready</code>. When the register is empty or being emptied this cycle, it loads <code>push</code>/<code>din</code>. <code>busy</code> tells the producer the register cannot take new data this cycle.</p>",
  "Load only when !valid || ready.", "vol23.html#paxirules", R, 16),

Q("wraplegal", "AXI burst legality", "Protocols", "AMBA", 2, "wraplegal",
  "  input  logic [1:0] burst,\n  input  logic [7:0] len,\n  input  logic [2:0] size,\n  input  logic [11:0] addr,\n  output logic       ok",
  "  wire [11:0] amask = (12'd1 << size) - 12'd1;\n  wire wlen = len == 8'd1 || len == 8'd3 || len == 8'd7 || len == 8'd15;\n  assign ok = burst == 2'b00 ? len <= 8'd15 :\n              burst == 2'b01 ? 1'b1 :\n              burst == 2'b10 ? (wlen && (addr & amask) == 12'd0) : 1'b0;",
  "<p>Check the AXI4 burst rules that depend only on the address-channel fields (<code>len</code> = beats - 1). FIXED (00): at most 16 beats. INCR (01): any length (the 4 KB check is a separate problem). WRAP (10): 2, 4, 8 or 16 beats and the address aligned to the transfer size <code>2<sup>size</sup></code>. Burst type 11 is reserved: not ok.</p>",
  "WRAP lengths as len values are 1, 3, 7, 15.", "vol23.html#paxirules"),

Q("wlastgen", "WLAST generator", "Protocols", "AMBA", 2, "wlastgen",
  "  input  logic       clk, rst, awv, wv, wr,\n  input  logic [3:0] len,\n  output logic       wlast,\n  output logic [3:0] left",
  "  logic act;\n  always_ff @(posedge clk)\n    if (rst) begin act <= 0; left <= 0; end\n    else if (!act) begin if (awv) begin act <= 1; left <= len; end end\n    else if (wv && wr) begin if (left == 0) act <= 0; else left <= left - 1'b1; end\n  assign wlast = act && left == 0;",
  "<p>A write-data channel beat counter. When idle and an address is accepted (<code>awv</code>), load <code>left</code> with the burst's <code>len</code> (beats - 1). Each W handshake (<code>wv && wr</code>) counts down; <code>wlast</code> is 1 while active and left = 0, and the handshake on that beat ends the burst.</p>",
  "WLAST is combinational from the counter.", "vol23.html#paxirules", R, 20),

Q("respmerge", "Merging AXI responses", "Protocols", "AMBA", 1, "respmerge",
  "  input  logic [1:0] r0, r1,\n  output logic [1:0] r",
  "  function automatic [1:0] rank(input [1:0] x); rank = x == 2'b01 ? 2'd0 : x == 2'b00 ? 2'd1 : x == 2'b10 ? 2'd2 : 2'd3; endfunction\n  assign r = rank(r0) >= rank(r1) ? r0 : r1;",
  "<p>An interconnect splitting a transaction in two must return one response: the more severe of the two. Severity from low to high: EXOKAY (01), OKAY (00), SLVERR (10), DECERR (11).</p>",
  "Map each code to a rank, compare, pick.", "vol18.html#praxi"),

Q("prbs7g", "PRBS7 generator and checker", "Protocols", "Serial", 2, "prbs7g",
  "  input  logic       clk, rst, rx,\n  output logic       tx, err,\n  output logic [6:0] s, c",
  "  always_ff @(posedge clk)\n    if (rst) begin s <= 7'h7F; c <= 7'h00; err <= 0; end\n    else begin\n      s <= {s[5:0], s[6] ^ s[5]};\n      c <= {c[5:0], rx};\n      err <= (c[6] ^ c[5]) != rx;\n    end\n  assign tx = s[6];",
  "<p>PRBS7 (x<sup>7</sup> + x<sup>6</sup> + 1) link test. Generator: seed all ones, each cycle shift left inserting <code>s[6] ^ s[5]</code>; <code>tx = s[6]</code>. Self-synchronising checker: a 7-bit history <code>c</code> of received bits (shift left, rx into bit 0); <code>err</code> registers whether rx differs from the prediction <code>c[6] ^ c[5]</code>.</p>",
  "The checker predicts each bit from the previous 7 received bits.", "vol22.html#amsserfe", R, 20),

Q("exmon", "Exclusive access monitor", "Protocols", "AMBA", 3, "exmon",
  "  input  logic       clk, rst,\n  input  logic       rd_ex, wr_ex, wr_other,\n  input  logic [7:0] addr, oaddr,\n  output logic       exokay,\n  output logic       armed",
  "  logic [7:0] a;\n  always_ff @(posedge clk)\n    if (rst) begin armed <= 0; a <= 0; end\n    else if (rd_ex) begin armed <= 1; a <= addr; end\n    else if (wr_ex) armed <= 0;\n    else if (wr_other && armed && oaddr == a) armed <= 0;\n  assign exokay = wr_ex && armed && addr == a;",
  "<p>One manager's exclusive monitor. An exclusive read arms it at <code>addr</code>. An exclusive write succeeds (<code>exokay</code>, combinational) if the monitor is armed at the same address; any exclusive write then disarms it. A write by another manager (<code>wr_other</code>) to the armed address disarms it. Priority: exclusive read, exclusive write, other write.</p>",
  "Track one address and a valid bit.", "vol23.html#paxirules", R, 16),

Q("linkcred", "Link-layer credits", "Protocols", "Coherent interconnect", 2, "linkcred",
  "  input  logic       clk, rst, send, ret,\n  output logic       can,\n  output logic [2:0] cr",
  "  wire go = send && cr != 0;\n  always_ff @(posedge clk) if (rst) cr <= 3'd4; else cr <= cr - {2'b0, go} + {2'b0, ret};\n  assign can = cr != 0;",
  "<p>A CHI-style link sender starts with 4 credits. A flit is sent when <code>send</code> and at least one credit is available (it consumes one); a returned credit (<code>ret</code>) adds one. Both can happen in the same cycle. <code>can</code> = a credit is available.</p>",
  "Net change = returned - consumed.", "vol23.html#pchi", R, 16),

Q("hs4ph", "Four-phase handshake sender", "Protocols", "Handshakes", 2, "hs4ph",
  "  input  logic       clk, rst, go, ack,\n  input  logic [7:0] din,\n  output logic       req,\n  output logic [7:0] data,\n  output logic       idle",
  "  typedef enum logic [1:0] {I, R1, W0} s_t; s_t s;\n  always_ff @(posedge clk)\n    if (rst) begin s <= I; data <= 0; end\n    else case (s)\n      I:  if (go && !ack) begin data <= din; s <= R1; end\n      R1: if (ack) s <= W0;\n      W0: if (!ack) s <= I;\n      default: s <= I;\n    endcase\n  assign req = s == R1;\n  assign idle = s == I;",
  "<p>Send data across a clock-domain crossing with a four-phase handshake: in idle, on <code>go</code> (and ack low) capture <code>din</code> and raise <code>req</code>; hold data and req until <code>ack</code> rises; drop req and wait for ack to fall; then idle. Data stays stable from capture to the end.</p>",
  "Three states: idle, request high, waiting for ack low.", "vol23.html#fvcdc", R, 16),

# ================================================================ ECC
Q("secded8e", "SECDED encoder (8,4)", "RTL design", "ECC", 2, "secded8e",
  "  input  logic [3:0] d,\n  output logic [7:0] c",
  "  wire p1 = d[0] ^ d[1] ^ d[3];\n  wire p2 = d[0] ^ d[2] ^ d[3];\n  wire p4 = d[1] ^ d[2] ^ d[3];\n  wire [6:0] h = {d[3], d[2], d[1], p4, d[0], p2, p1};\n  assign c = {^h, h};",
  "<p>Extended Hamming code: positions 1..7 hold <code>p1 p2 d0 p4 d1 d2 d3</code> (c[0] is position 1), with p1 = d0^d1^d3, p2 = d0^d2^d3, p4 = d1^d2^d3. <code>c[7]</code> is the overall parity of c[6:0], making every codeword even.</p>",
  "Each parity covers the positions whose index has that bit set.", "vol20.html#dftsafety"),

Q("secded8d", "SECDED decoder (8,4)", "RTL design", "ECC", 3, "secded8d",
  "  input  logic [7:0] c,\n  output logic [3:0] d,\n  output logic       ce, ue",
  "  wire [2:0] syn = {c[3]^c[4]^c[5]^c[6], c[1]^c[2]^c[5]^c[6], c[0]^c[2]^c[4]^c[6]};\n  wire par = ^c;\n  logic [6:0] h;\n  always_comb begin h = c[6:0]; if (par && syn != 0) h[syn - 1] = ~h[syn - 1]; end\n  assign d = {h[6], h[5], h[4], h[2]};\n  assign ce = par;\n  assign ue = !par && syn != 0;",
  "<p>Decode the code of the encoder problem. Syndrome bit k is the XOR of the positions (1..7) whose index has bit k set; <code>par</code> is the XOR of all 8 bits. par = 1: single error, correct it if the syndrome points into positions 1..7 (syndrome 0 means c[7] itself flipped) and set <code>ce</code>. par = 0 and syndrome &#8800; 0: double error, set <code>ue</code>. Output the (corrected) data bits from positions 3, 5, 6, 7.</p>",
  "Position p is c[p-1].", "vol20.html#dftsafety"),
]
