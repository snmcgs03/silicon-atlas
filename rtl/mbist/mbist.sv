// mbist.sv : memory built-in self-test (Volume 12, chapter "Design for test").
//   mb_march   BIST controller running March C- (10N operations) or MATS+ (5N), solid data backgrounds
//   mb_wrap    SRAM wrapper: a 2:1 mux puts the memory under the controller while bist_en is high,
//              the functional port otherwise (what a memory compiler's BIST collar provides)
//   mb_sram    behavioural single-port SRAM (synchronous read) with fault injection for verification:
//              stuck-at, transition, address-decoder, inversion- and idempotent-coupling faults
//
// March C-   { up/down(w0); up(r0,w1); up(r1,w0); down(r0,w1); down(r1,w0); up/down(r0) }
// MATS+      { up/down(w0); up(r0,w1); down(r1,w0) }
`default_nettype none
module mb_march #(parameter int AW = 6, DW = 8) (
  input  wire clk, rst_n, start, input wire alg,            // alg 0 = March C-, 1 = MATS+
  output logic me, we, output logic [AW-1:0] addr, output logic [DW-1:0] wdata, input wire [DW-1:0] rdata,
  output logic done, fail, output logic [AW-1:0] fail_addr, output logic [15:0] fail_count);
  // an element = direction + up to two operations (op: 0 none, 1 read-expect, 2 write); value = data bit
  typedef struct packed { logic down; logic [1:0] op0; logic v0; logic [1:0] op1; logic v1; } elem_t;
  localparam elem_t C [6] = '{'{1'b0, 2'd2, 1'b0, 2'd0, 1'b0}, '{1'b0, 2'd1, 1'b0, 2'd2, 1'b1}, '{1'b0, 2'd1, 1'b1, 2'd2, 1'b0},
                              '{1'b1, 2'd1, 1'b0, 2'd2, 1'b1}, '{1'b1, 2'd1, 1'b1, 2'd2, 1'b0}, '{1'b0, 2'd1, 1'b0, 2'd0, 1'b0}};
  localparam elem_t M [3] = '{'{1'b0, 2'd2, 1'b0, 2'd0, 1'b0}, '{1'b0, 2'd1, 1'b0, 2'd2, 1'b1}, '{1'b1, 2'd1, 1'b1, 2'd2, 1'b0}};
  typedef enum logic [2:0] {IDLE, OP0, CMP0, OP1, CMP1, NEXT, FIN} st_t;
  st_t st; logic [2:0] e; logic [AW-1:0] a; elem_t cur; logic expv; logic alg_q;
  assign cur = alg_q ? M[e[1:0]] : C[e];
  wire [2:0] nelem = alg_q ? 3'd3 : 3'd6;
  wire last_addr = cur.down ? (a == '0) : (a == '1);
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin st <= IDLE; e <= '0; a <= '0; done <= 1'b0; fail <= 1'b0; fail_addr <= '0; fail_count <= '0; expv <= 1'b0; alg_q <= 1'b0; end
    else unique case (st)
      IDLE: if (start) begin st <= OP0; e <= '0; a <= '0; done <= 1'b0; fail <= 1'b0; fail_count <= '0; alg_q <= alg; end
      OP0:  begin expv <= cur.v0; st <= cur.op0 == 2'd1 ? CMP0 : (cur.op1 != 2'd0 ? OP1 : NEXT); end
      CMP0: begin
              if (rdata != {DW{expv}}) begin fail <= 1'b1; fail_count <= fail_count + 1'b1; if (!fail) fail_addr <= a; end
              st <= cur.op1 != 2'd0 ? OP1 : NEXT;
            end
      OP1:  begin expv <= cur.v1; st <= cur.op1 == 2'd1 ? CMP1 : NEXT; end
      CMP1: begin
              if (rdata != {DW{expv}}) begin fail <= 1'b1; fail_count <= fail_count + 1'b1; if (!fail) fail_addr <= a; end
              st <= NEXT;
            end
      NEXT: if (last_addr) begin
              if (e == nelem - 3'd1) st <= FIN;
              else begin
                e <= e + 3'd1; st <= OP0;
                a <= (alg_q ? M[2'(e + 3'd1)].down : C[e + 3'd1].down) ? '1 : '0;   // next element starts at its end
              end
            end else begin a <= cur.down ? a - 1'b1 : a + 1'b1; st <= OP0; end
      FIN:  begin done <= 1'b1; st <= IDLE; end
      default: st <= IDLE;
    endcase
  // memory port: an operation is issued in OP0 / OP1; a read's data is compared one clock later (CMP)
  always_comb begin
    me = 1'b0; we = 1'b0; addr = a; wdata = '0;
    if (st == OP0 && cur.op0 != 2'd0) begin me = 1'b1; we = cur.op0 == 2'd2; wdata = {DW{cur.v0}}; end
    if (st == OP1 && cur.op1 != 2'd0) begin me = 1'b1; we = cur.op1 == 2'd2; wdata = {DW{cur.v1}}; end
  end
endmodule

module mb_wrap #(parameter int AW = 6, DW = 8) (
  input  wire clk, rst_n,
  input  wire f_me, f_we, input wire [AW-1:0] f_addr, input wire [DW-1:0] f_wdata, output logic [DW-1:0] f_rdata,
  input  wire bist_en, bist_start, bist_alg, output logic bist_done, bist_fail, output logic [AW-1:0] bist_fail_addr,
  output logic [15:0] bist_fail_count,
  output logic m_me, m_we, output logic [AW-1:0] m_addr, output logic [DW-1:0] m_wdata, input wire [DW-1:0] m_rdata);
  logic b_me, b_we; logic [AW-1:0] b_addr; logic [DW-1:0] b_wdata;
  mb_march #(.AW(AW), .DW(DW)) ctl (.clk, .rst_n, .start(bist_start && bist_en), .alg(bist_alg), .me(b_me), .we(b_we), .addr(b_addr),
                                     .wdata(b_wdata), .rdata(m_rdata), .done(bist_done), .fail(bist_fail), .fail_addr(bist_fail_addr),
                                     .fail_count(bist_fail_count));
  assign {m_me, m_we, m_addr, m_wdata} = bist_en ? {b_me, b_we, b_addr, b_wdata} : {f_me, f_we, f_addr, f_wdata};
  assign f_rdata = m_rdata;
endmodule

// fault types: 0 none, 1 SA0, 2 SA1, 3 TF up (0->1 fails), 4 TF down, 5 AF (address a reaches address b instead),
// 6 CFin (an up transition of aggressor cell a inverts victim cell v), 7 CFid (it forces the victim to 1)
module mb_sram #(parameter int AW = 6, DW = 8) (
  input  wire clk, me, we, input wire [AW-1:0] addr, input wire [DW-1:0] wdata, output logic [DW-1:0] rdata,
  input  wire [2:0] f_type, input wire [AW-1:0] f_addr, f_addr2, input wire [$clog2(DW)-1:0] f_bit, f_bit2);
  logic [DW-1:0] mem [2**AW];
  logic [AW-1:0] ea;
  always_comb ea = (f_type == 3'd5 && addr == f_addr) ? f_addr2 : addr;
  always_ff @(posedge clk) if (me) begin
    if (we) begin
      logic [DW-1:0] nv; nv = wdata;
      if (ea == f_addr) begin
        if (f_type == 3'd1) nv[f_bit] = 1'b0;
        if (f_type == 3'd2) nv[f_bit] = 1'b1;
        if (f_type == 3'd3 && !mem[ea][f_bit] && wdata[f_bit]) nv[f_bit] = 1'b0;
        if (f_type == 3'd4 && mem[ea][f_bit] && !wdata[f_bit]) nv[f_bit] = 1'b1;
      end
      mem[ea] <= nv;
      if ((f_type == 3'd6 || f_type == 3'd7) && ea == f_addr && !mem[ea][f_bit] && wdata[f_bit])
        mem[f_addr2][f_bit2] <= f_type == 3'd6 ? ~mem[f_addr2][f_bit2] : 1'b1;
    end else begin
      rdata <= mem[ea];
      if (ea == f_addr && f_type == 3'd1) rdata[f_bit] <= 1'b0;
      if (ea == f_addr && f_type == 3'd2) rdata[f_bit] <= 1'b1;
    end
  end
endmodule
`default_nettype wire
