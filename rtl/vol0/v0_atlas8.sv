`timescale 1ns/1ps
// v0_atlas8.sv : Volume 0, chapter "A computer from the parts".
// Atlas-8: the smallest stored-program computer that still has every idea of Volume 1.
//   8-bit accumulator ACC, carry flag C, 5-bit program counter PC, 8-bit instruction register IR
//   32 bytes of memory holding both the program and the data (von Neumann)
//   instruction = op[7:5] | addr[4:0]
//     0 LDA a : ACC = M[a]               4 JMP a : PC = a
//     1 STA a : M[a] = ACC               5 JZ  a : if ACC == 0, PC = a
//     2 ADD a : {C,ACC} = ACC + M[a]     6 OUT   : out = ACC, out_valid for one clock
//     3 SUB a : {C,ACC} = ACC - M[a]     7 HLT   : stop
// Control: a two-state FSM (FETCH, EXEC). Every instruction takes two clocks.
module v0_atlas8 (
  input  logic clk, rst_n,
  output logic [7:0] out, output logic out_valid, halted, carry,
  // load port: the testbench (or a boot ROM) writes the program while rst_n is low
  input  logic ld_we, input logic [4:0] ld_addr, input logic [7:0] ld_data);
  logic [7:0] mem [32];
  logic [7:0] acc, ir;
  logic [4:0] pc;
  logic       c;
  typedef enum logic [1:0] {FETCH, EXEC, HALT} st_t;
  st_t st;
  wire [2:0] op = ir[7:5];
  wire [4:0] a  = ir[4:0];
  wire [7:0] m  = mem[a];                           // the operand, read combinationally

  always_ff @(posedge clk) begin
    if (ld_we) mem[ld_addr] <= ld_data;
    else if (st == EXEC && op == 3'd1) mem[a] <= acc;   // STA (st is FETCH while in reset)
  end

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin st <= FETCH; pc <= '0; acc <= '0; c <= 1'b0; ir <= '0; out <= '0; out_valid <= 1'b0; end
    else begin
      out_valid <= 1'b0;
      case (st)
        FETCH: begin ir <= mem[pc]; pc <= pc + 1'b1; st <= EXEC; end
        EXEC: begin
          st <= FETCH;
          case (op)
            3'd0: acc <= m;
            3'd1: ;                                 // STA: the memory write above
            3'd2: {c, acc} <= {1'b0, acc} + {1'b0, m};
            3'd3: {c, acc} <= {1'b0, acc} - {1'b0, m};
            3'd4: pc <= a;
            3'd5: if (acc == 8'd0) pc <= a;
            3'd6: begin out <= acc; out_valid <= 1'b1; end
            3'd7: st <= HALT;
          endcase
        end
        HALT: ;
        default: st <= FETCH;
      endcase
    end
  assign halted = (st == HALT);
  assign carry  = c;                                // visible on a debug LED; no instruction reads it yet
endmodule
