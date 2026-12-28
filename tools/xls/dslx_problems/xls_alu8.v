module xls_alu8(
  input wire [1:0] op,
  input wire [7:0] a,
  input wire [7:0] b,
  output wire [7:0] out
);
  function automatic [7:0] priority_sel_8b_3way (input reg [2:0] sel, input reg [7:0] case0, input reg [7:0] case1, input reg [7:0] case2, input reg [7:0] default_value);
    begin
      casez (sel)
        3'b??1: begin
          priority_sel_8b_3way = case0;
        end
        3'b?10: begin
          priority_sel_8b_3way = case1;
        end
        3'b100: begin
          priority_sel_8b_3way = case2;
        end
        3'b000: begin
          priority_sel_8b_3way = default_value;
        end
        default: begin
          // Propagate X
          priority_sel_8b_3way = 8'dx;
        end
      endcase
    end
  endfunction
  wire [7:0] add_58;
  wire [7:0] sub_59;
  assign add_58 = a + b;
  assign sub_59 = a - b;
  assign out = priority_sel_8b_3way({op == 2'h2, op == 2'h1, ~(op[0] | op[1])}, add_58, sub_59, a & b, a | b);
endmodule
