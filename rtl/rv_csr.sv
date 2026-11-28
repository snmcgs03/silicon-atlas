// rv_csr.sv : machine-mode CSRs and the trap state machine.
// Implements exactly what an M-mode-only RV32I core needs:
//   mstatus (MIE, MPIE), misa, mie, mtvec, mscratch, mepc, mcause, mtval, mip,
//   mvendorid/marchid/mimpid/mhartid (read as zero).
module rv_csr (
  input  logic        clk, rst_n,
  // CSR instruction port
  input  logic        csr_op,          // a CSR instruction is executing
  input  logic [2:0]  funct3,          // [1:0] 01 write, 10 set, 11 clear; [2] immediate form
  input  logic [11:0] addr,
  input  logic [4:0]  rs1_field,       // rs1 index, or the 5-bit zimm
  input  logic [31:0] rs1_val,
  output logic [31:0] rdata,
  output logic        csr_illegal,     // unknown CSR, or write to a read-only CSR
  // trap port
  input  logic        trap,            // a trap is taken this cycle (exception or interrupt)
  input  logic [31:0] trap_cause,
  input  logic [31:0] trap_tval,
  input  logic [31:0] trap_pc,         // pc of the instruction that did not complete
  input  logic        mret,            // an MRET executes this cycle
  input  logic        irq_soft, irq_timer, irq_ext,
  output logic        irq_take,        // an enabled interrupt is pending
  output logic [31:0] irq_cause,
  output logic [31:0] trap_vector,     // where the pc goes on a trap
  output logic [31:0] mepc
);
  logic        mie_bit, mpie_bit;              // mstatus.MIE, mstatus.MPIE
  logic        msie, mtie, meie;               // mie.MSIE, MTIE, MEIE
  logic [31:0] mtvec, mscratch, mcause, mtval;

  wire [31:0] mstatus = {19'b0, 2'b11, 3'b0, mpie_bit, 3'b0, mie_bit, 3'b0};  // MPP is hardwired to M
  wire [31:0] mip     = {20'b0, irq_ext,  3'b0, irq_timer, 3'b0, irq_soft, 3'b0};
  wire [31:0] mie     = {20'b0, meie,     3'b0, mtie,      3'b0, msie,     3'b0};

  // ---- read ----
  logic known;
  always_comb begin
    known = 1'b1;
    unique case (addr)
      12'h300: rdata = mstatus;
      12'h301: rdata = 32'h4000_0100;      // misa: MXL = 1 (32-bit), extension bit 8 = I
      12'h304: rdata = mie;
      12'h305: rdata = mtvec;
      12'h340: rdata = mscratch;
      12'h341: rdata = mepc;
      12'h342: rdata = mcause;
      12'h343: rdata = mtval;
      12'h344: rdata = mip;
      12'hF11, 12'hF12, 12'hF13, 12'hF14: rdata = 32'b0;
      default: begin rdata = 32'b0; known = 1'b0; end
    endcase
  end

  // ---- write value ----
  wire [31:0] operand  = funct3[2] ? {27'b0, rs1_field} : rs1_val;
  // CSRRS/CSRRC with rs1 = x0 (or zimm = 0) must not write at all.
  wire        wants_wr = csr_op && (funct3[1:0] == 2'b01 || rs1_field != 5'd0);
  wire        readonly = (addr[11:10] == 2'b11);
  assign csr_illegal   = csr_op && (!known || (wants_wr && readonly));

  logic [31:0] wval;
  always_comb begin
    unique case (funct3[1:0])
      2'b10:   wval = rdata |  operand;    // set bits
      2'b11:   wval = rdata & ~operand;    // clear bits
      default: wval = operand;             // write
    endcase
  end
  wire do_write = wants_wr && !csr_illegal && !trap;

  // ---- interrupts: taken only when globally and individually enabled ----
  wire [31:0] pending = mip & mie;
  assign irq_take  = mie_bit && (|pending);
  assign irq_cause = pending[11] ? 32'h8000_000B :     // external first,
                     pending[3]  ? 32'h8000_0003 :     // then software,
                                   32'h8000_0007;      // then timer
  // mtvec.MODE = 1 (vectored): interrupts jump to BASE + 4 * cause
  assign trap_vector = (mtvec[0] && trap_cause[31])
                     ? {mtvec[31:2], 2'b00} + {trap_cause[29:0], 2'b00}
                     : {mtvec[31:2], 2'b00};

  // ---- state update ----
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      mie_bit <= 1'b0; mpie_bit <= 1'b0;
      msie <= 1'b0; mtie <= 1'b0; meie <= 1'b0;
      mtvec <= 32'b0; mscratch <= 32'b0; mepc <= 32'b0; mcause <= 32'b0; mtval <= 32'b0;
    end else if (trap) begin
      mepc     <= {trap_pc[31:2], 2'b00};  // where to resume
      mcause   <= trap_cause;              // why
      mtval    <= trap_tval;               // extra detail (bad address, bad instruction)
      mpie_bit <= mie_bit;                 // remember the interrupt enable
      mie_bit  <= 1'b0;                    // and mask interrupts inside the handler
    end else if (mret) begin
      mie_bit  <= mpie_bit;                // restore the interrupt enable
      mpie_bit <= 1'b1;
    end else if (do_write) begin
      unique case (addr)
        12'h300: begin mie_bit <= wval[3]; mpie_bit <= wval[7]; end
        12'h304: begin msie <= wval[3]; mtie <= wval[7]; meie <= wval[11]; end
        12'h305: mtvec    <= {wval[31:2], 1'b0, wval[0]};
        12'h340: mscratch <= wval;
        12'h341: mepc     <= {wval[31:2], 2'b00};
        12'h342: mcause   <= wval;
        12'h343: mtval    <= wval;
        default: ;
      endcase
    end
  end
endmodule
