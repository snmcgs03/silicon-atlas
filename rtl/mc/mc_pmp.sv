// mc_pmp.sv : Physical Memory Protection checker (combinational).
// The lowest-numbered entry that matches the address decides. If none
// matches, M mode is allowed and S/U are denied (because PMP exists).
// M mode is only checked against entries with L (lock) set.
// Accesses here are naturally aligned and at most 4 bytes, so one 4-byte
// granule decides for the whole access.
module mc_pmp #(parameter int NPMP = 16) (
  input  logic [31:0] paddr,
  input  logic        r, w, x,                 // permissions the access needs (AMO: r and w)
  input  logic [1:0]  priv,                    // effective privilege of the access
  input  logic [8*NPMP-1:0]  cfg,              // entry k: cfg[8*k +: 8] = L 00 A[1:0] X W R
  input  logic [32*NPMP-1:0] addr,             // entry k: addr[32*k +: 32] = physical address bits [33:2]
  output logic        ok
);
  wire [31:0] a = {2'b00, paddr[31:2]};        // compare in the same units as pmpaddr
  logic [NPMP-1:0] hit, allow;

  // One comparator per entry, all in parallel.
  for (genvar k = 0; k < NPMP; k++) begin : g_entry
    wire [7:0]  c    = cfg[8*k +: 8];
    wire [31:0] top  = addr[32*k +: 32];
    wire [31:0] bot  = (k == 0) ? 32'b0 : addr[32*((k == 0) ? 0 : k-1) +: 32];
    wire [31:0] mask = ~(top ^ (top + 32'd1)); // NAPOT: trailing ones give the size
    assign hit[k] = (c[4:3] == 2'b01) ? (a >= bot && a < top) :          // TOR: [previous, this)
                    (c[4:3] == 2'b10) ? (a == top) :                    // NA4
                    (c[4:3] == 2'b11) ? ((a & mask) == (top & mask)) :  // NAPOT
                                        1'b0;                           // OFF
    assign allow[k] = (priv == 2'd3 && !c[7]) ||                        // M mode, unlocked
                      ((!r || c[0]) && (!w || c[1]) && (!x || c[2]));
  end

  // Priority: the lowest-numbered hit decides.
  always_comb begin
    ok = (priv == 2'd3);
    for (int k = NPMP-1; k >= 0; k--)
      if (hit[k]) ok = allow[k];
  end
endmodule
