"""Proving Ground problem set, part 7 (releases 18-20): networks-on-chip, functional safety, silicon debug
and performance counters, and AI number formats. Every reference is graded by formal proof like the rest."""
from lab_problems3 import Q, T, R

PROBLEMS7 = [
# ================================================================ networks-on-chip (Volume 28)
Q("xyroute", "XY routing in a 4 x 4 mesh", "SoC", "Networks-on-chip", 1, "xyroute",
  "  input  logic [1:0] cx, cy,    // this router\n  input  logic [1:0] dx, dy,    // the packet's destination\n  output logic [4:0] port       // one-hot: {local, south, north, west, east}",
  "  always_comb\n    if (dx > cx)      port = 5'b00001;\n    else if (dx < cx) port = 5'b00010;\n    else if (dy > cy) port = 5'b00100;\n    else if (dy < cy) port = 5'b01000;\n    else              port = 5'b10000;",
  "<p>Dimension-order (XY) routing: move in X until the column matches, then in Y, then deliver locally. "
  "X grows to the east, Y grows to the north. Exactly one bit of <code>port</code> is set.</p>" + T([
   ("cx, cy", "in", "2 each", "this router's coordinates"), ("dx, dy", "in", "2 each", "destination coordinates"),
   ("port", "out", "5", "bit 0 east, 1 west, 2 north, 3 south, 4 local")]),
  "Compare X first; only when X matches look at Y.", "vol28.html#nocbasics"),

Q("tokbucket", "Token-bucket rate regulator", "SoC", "Networks-on-chip", 2, "tokbucket",
  "  input  logic       clk, rst,\n  input  logic       tick,      // add one token\n  input  logic       req,       // initiator wants to send\n  output logic       grant,     // send now\n  output logic [2:0] tokens",
  "  assign grant = req && tokens != 0;\n  always_ff @(posedge clk)\n    if (rst) tokens <= 3'd4;\n    else if (tick && !grant && tokens != 3'd7) tokens <= tokens + 3'd1;\n    else if (grant && !tick) tokens <= tokens - 3'd1;",
  "<p>A QoS regulator in front of a NoC initiator. The bucket holds up to 7 tokens and starts with 4 after reset. "
  "A request is granted (combinationally) when at least one token is present; each grant spends one token. "
  "<code>tick</code> adds a token, except when the bucket is full. A tick and a grant in the same cycle cancel.</p>" + T([
   ("tick", "in", "1", "refill pulse from a rate timer"), ("req", "in", "1", "send request"), ("grant", "out", "1", "req and a token available"),
   ("tokens", "out", "3", "current token count (0 to 7)")]),
  "Four cases per cycle: tick only, grant only, both (no change), neither.", "vol28.html#nocdeadlock", rst=R, cycles=24),

Q("wormlock", "Wormhole output lock", "SoC", "Networks-on-chip", 2, "wormlock",
  "  input  logic       clk, rst,\n  input  logic [1:0] req,       // input ports requesting this output\n  input  logic [1:0] tail,      // the requesting flit is a tail flit\n  input  logic       ready,     // downstream can take a flit\n  output logic [1:0] gnt,       // one-hot grant this cycle\n  output logic       busy",
  "  logic       own;    // which input holds the output while busy\n  logic       last;   // input granted last, for round-robin\n  always_comb begin\n    gnt = 2'b00;\n    if (ready) begin\n      if (busy) gnt[own] = req[own];\n      else if (req == 2'b11) gnt[!last] = 1'b1;\n      else gnt = req;\n    end\n  end\n  always_ff @(posedge clk)\n    if (rst) begin busy <= 0; own <= 0; last <= 1; end\n    else if (gnt != 0) begin\n      own <= gnt[1]; last <= gnt[1];\n      busy <= !tail[gnt[1]];\n    end",
  "<p>An output port of a wormhole router with two inputs. When the output is free, a requesting input wins "
  "(if both request, round-robin: the input not granted last; after reset input 0 has priority). The winner then "
  "owns the output until its tail flit passes: while <code>busy</code>, only the owner is granted. "
  "Nothing is granted when <code>ready</code> is 0. A packet of one flit (head and tail together) does not set busy.</p>" + T([
   ("req", "in", "2", "input i has a flit for this output"), ("tail", "in", "2", "input i's flit is the last of its packet"),
   ("ready", "in", "1", "downstream credit available"), ("gnt", "out", "2", "one-hot: input i's flit moves this cycle"),
   ("busy", "out", "1", "a packet holds the output (registered)")]),
  "Keep the owner in a register; clear busy when the owner's tail flit is granted.", "vol28.html#nocrouter", rst=R, cycles=28),

Q("occacc", "Queue occupancy accumulator for Little's law", "SoC", "Performance", 2, "occacc",
  "  input  logic       clk, rst,\n  input  logic       push, pop,\n  output logic [3:0] occ,       // entries now\n  output logic [15:0] area,     // sum of occ over all cycles\n  output logic [7:0] arrivals",
  "  wire do_push = push && occ != 4'd15;\n  wire do_pop  = pop && occ != 4'd0;\n  always_ff @(posedge clk)\n    if (rst) begin occ <= 0; area <= 0; arrivals <= 0; end\n    else begin\n      occ <= occ + {3'd0, do_push} - {3'd0, do_pop};\n      area <= area + {12'd0, occ};\n      if (do_push) arrivals <= arrivals + 8'd1;\n    end",
  "<p>Hardware that measures a queue's average latency with Little's law: average latency = <code>area</code> / <code>arrivals</code>. "
  "<code>occ</code> tracks entries (0 to 15): a push is ignored when full, a pop when empty, and both may happen together. "
  "Every cycle <code>area</code> adds the current <code>occ</code> (before this cycle's update) and <code>arrivals</code> counts accepted pushes. "
  "Counters wrap.</p>",
  "area accumulates the old value of occ, the one held during the cycle.", "vol28.html#perfval", rst=R, cycles=24),

Q("perfcnt", "Performance counter with event select and overflow", "SoC", "Performance", 2, "perfcnt",
  "  input  logic       clk, rst,\n  input  logic [3:0] events,    // one pulse line per event\n  input  logic [1:0] sel,       // which event to count\n  input  logic       en,\n  input  logic       clr,       // clear count and overflow\n  output logic [3:0] count,\n  output logic       ovf,       // sticky overflow\n  output logic       irq",
  "  wire hit = en && events[sel];\n  always_ff @(posedge clk)\n    if (rst || clr) begin count <= 0; ovf <= 0; end\n    else if (hit) begin\n      count <= count + 8'd1;\n      if (count == 8'hff) ovf <= 1;\n    end\n  assign irq = ovf;",
  "<p>An <code>mhpmcounter</code>-style counter: when enabled it counts cycles in which the selected event line is 1. "
  "Wrapping from 15 to 0 sets the sticky <code>ovf</code>, which drives <code>irq</code> (as Sscofpmf's overflow interrupt). "
  "<code>clr</code> (synchronous, like reset) clears both.</p>",
  "The overflow is the cycle the counter goes from 15 to 0.", "vol28.html#perfval", rst=R, cycles=40),

# ================================================================ functional safety (Volume 30)
Q("tmrvote", "Triple modular redundancy voter", "Low power and security", "Safety", 1, "tmrvote",
  "  input  logic [7:0] a, b, c,\n  output logic [7:0] y,         // bitwise majority\n  output logic       mis,       // any copy disagrees\n  output logic [1:0] bad        // 0: none or several; 1, 2, 3: a, b or c is the odd one",
  "  assign y = (a & b) | (a & c) | (b & c);\n  assign mis = (a != b) || (a != c);\n  always_comb\n    if (a == b && a == c) bad = 2'd0;\n    else if (b == c) bad = 2'd1;\n    else if (a == c) bad = 2'd2;\n    else if (a == b) bad = 2'd3;\n    else bad = 2'd0;",
  "<p>Three copies of a register feed a voter. <code>y</code> is the bitwise majority. <code>mis</code> reports any disagreement. "
  "<code>bad</code> names the single copy that differs from the other two (when the other two agree); it is 0 when all agree "
  "or when no two copies agree.</p>",
  "Majority of three bits: (a & b) | (a & c) | (b & c).", "vol30.html#fusamech"),

Q("wwdog", "Windowed watchdog", "Low power and security", "Safety", 2, "wwdog",
  "  input  logic clk, rst,\n  input  logic kick,\n  output logic [3:0] cnt,\n  output logic fault",
  "  always_ff @(posedge clk)\n    if (rst) begin cnt <= 0; fault <= 0; end\n    else if (fault) cnt <= cnt;\n    else if (kick) begin\n      if (cnt < 4'd4) fault <= 1;\n      else cnt <= 0;\n    end\n    else if (cnt == 4'd11) fault <= 1;\n    else cnt <= cnt + 4'd1;",
  "<p>A windowed watchdog catches software that runs too fast as well as too slow. <code>cnt</code> counts cycles since the last good kick "
  "(0 after reset). A kick is good when <code>cnt</code> is 4 to 11: it clears <code>cnt</code>. A kick while <code>cnt</code> is below 4 "
  "(too early) sets <code>fault</code>. Reaching 11 without a kick and then not kicking sets <code>fault</code>. "
  "<code>fault</code> is sticky and freezes <code>cnt</code> until reset.</p>" + T([
   ("kick", "in", "1", "software service pulse"), ("cnt", "out", "4", "cycles since the last good kick"), ("fault", "out", "1", "sticky, registered")]),
  "Order the checks: frozen after fault, then a kick (early or good), then the timeout.", "vol30.html#fusamech", rst=R, cycles=40),

Q("faultcol", "Fault collection unit", "Low power and security", "Safety", 2, "faultcol",
  "  input  logic       clk, rst,\n  input  logic [3:0] alarm,     // from four safety mechanisms\n  input  logic [3:0] w1c,       // software writes 1 to clear\n  output logic [3:0] status,    // sticky\n  output logic [1:0] first,     // which alarm came first\n  output logic       fvalid,\n  output logic       err_n      // error pin, active low",
  "  wire [1:0] pick = alarm[0] ? 2'd0 : alarm[1] ? 2'd1 : alarm[2] ? 2'd2 : 2'd3;\n  always_ff @(posedge clk)\n    if (rst) begin status <= 0; first <= 0; fvalid <= 0; end\n    else begin\n      status <= (status & ~w1c) | alarm;\n      if (!fvalid && alarm != 0) begin first <= pick; fvalid <= 1; end\n      else if (fvalid && w1c[first]) fvalid <= 0;\n    end\n  assign err_n = !(status != 0);",
  "<p>Collects alarms from safety mechanisms. Each <code>status</code> bit is set by its alarm and stays set until software writes 1 to "
  "its <code>w1c</code> bit (an alarm in the same cycle wins over the clear). The first alarm after reset or after the first-error "
  "record was cleared is captured in <code>first</code> with <code>fvalid</code>; if several alarms arrive together the lowest index is recorded. "
  "Clearing the recorded bit's status with <code>w1c</code> also clears <code>fvalid</code>. <code>err_n</code> is low while any status bit is set.</p>",
  "status <= (status & ~w1c) | alarm; capture first only when fvalid is 0.", "vol30.html#fusamech", rst=R, cycles=28),

Q("stickylog", "Sticky error log for silicon debug", "SoC", "Debug", 1, "stickylog",
  "  input  logic       clk, rst,\n  input  logic       err,\n  input  logic [7:0] addr,\n  input  logic       rd_clr,    // software read-and-clear\n  output logic [7:0] eaddr,\n  output logic       valid,\n  output logic       overflow",
  "  always_ff @(posedge clk)\n    if (rst || rd_clr) begin valid <= 0; overflow <= 0; eaddr <= 0; end\n    else if (err) begin\n      if (!valid) begin eaddr <= addr; valid <= 1; end\n      else overflow <= 1;\n    end",
  "<p>Keeps the address of the <i>first</i> error so a debugger can read it after the fact. On an error with no entry held, "
  "store <code>addr</code> and set <code>valid</code>. Later errors leave the entry unchanged and set the sticky <code>overflow</code>. "
  "<code>rd_clr</code> empties the log (as reset does).</p>",
  "The first error is the one that matters; later ones only count as overflow.", "vol26.html#sildebug", rst=R, cycles=24),

# ================================================================ AI number formats (Volume 8)
Q("e2m1q", "Round to FP4 E2M1", "Accelerators", "Number formats", 2, "e2m1q",
  "  input  logic [7:0] x,          // unsigned fixed point, 4 integer . 4 fraction bits\n  output logic [2:0] code        // E2M1 magnitude code 0..7 = 0, 0.5, 1, 1.5, 2, 3, 4, 6",
  "  // decision points halfway between neighbours (in 1/16 units); ties go to the even code\n  always_comb\n    if      (x <= 8'd4)   code = 3'd0;   // <= 0.25\n    else if (x <  8'd12)  code = 3'd1;   // < 0.75\n    else if (x <= 8'd20)  code = 3'd2;   // <= 1.25\n    else if (x <  8'd28)  code = 3'd3;   // < 1.75\n    else if (x <= 8'd40)  code = 3'd4;   // <= 2.5\n    else if (x <  8'd56)  code = 3'd5;   // < 3.5\n    else if (x <= 8'd80)  code = 3'd6;   // <= 5\n    else                  code = 3'd7;   // saturate to 6",
  "<p>Quantise an unsigned value <code>x</code> (in units of 1/16, so 0 to 15.9375) to the nearest FP4 E2M1 magnitude. "
  "The eight magnitudes are 0, 0.5, 1, 1.5, 2, 3, 4, 6, with codes 0 to 7. Round to nearest; on an exact tie choose the even code; "
  "values above 6 saturate to code 7.</p>" + T([
   ("x", "in", "8", "value x 16"), ("code", "out", "3", "E2M1 magnitude code: exponent in bits 2:1, mantissa in bit 0")]),
  "Write down the midpoints in 1/16 units: 4, 12, 20, 28, 40, 56, 80. At each tie the even code wins.", "vol8.html#lowprec"),

Q("mxscale", "Shared exponent for an MX block", "Accelerators", "Number formats", 2, "mxscale",
  "  input  logic [7:0] e0, e1, e2, e3,  // biased exponents (bias 127) of four FP32 values in a block\n  output logic [7:0] scale            // E8M0 shared scale for MXFP4",
  "  logic [7:0] m01, m23, m;\n  assign m01 = e0 > e1 ? e0 : e1;\n  assign m23 = e2 > e3 ? e2 : e3;\n  assign m = m01 > m23 ? m01 : m23;\n  assign scale = m < 8'd2 ? 8'd0 : m - 8'd2;",
  "<p>The OCP MX method sets a block's shared scale to the largest exponent in the block minus the element format's largest "
  "exponent (2 for E2M1, whose largest value 6 is 1.5 x 2^2). In biased form: <code>scale = max(e) - 2</code>, clamped at 0. "
  "(The block here has 4 values instead of 32 to keep the problem small.)</p>",
  "A tree of three comparators, then subtract 2 with a clamp.", "vol8.html#lowprec"),
]
