module accum(
  input wire clk,
  input wire rst,
  input wire [31:0] _in_ch,
  input wire _in_ch_vld,
  input wire _out_ch_rdy,
  output wire _in_ch_rdy,
  output wire [31:0] _out_ch,
  output wire _out_ch_vld
);
  reg [31:0] ____state;
  reg [31:0] ___in_ch_reg;
  reg ___in_ch_valid_reg;
  reg [31:0] ___out_ch_reg;
  reg ___out_ch_valid_reg;
  wire _out_ch_valid_inv;
  wire _out_ch_flop_rdy;
  wire p0_stage_done;
  wire _in_ch_valid_inv;
  wire _in_ch_flop_rdy;
  wire [31:0] acc;
  wire _in_ch_load_en;
  wire _out_ch_load_en;
  assign _out_ch_valid_inv = ~___out_ch_valid_reg;
  assign _out_ch_flop_rdy = _out_ch_rdy | _out_ch_valid_inv;
  assign p0_stage_done = ___in_ch_valid_reg & _out_ch_flop_rdy;
  assign _in_ch_valid_inv = ~___in_ch_valid_reg;
  assign _in_ch_flop_rdy = p0_stage_done | _in_ch_valid_inv;
  assign acc = ____state + ___in_ch_reg;
  assign _in_ch_load_en = _in_ch_vld & _in_ch_flop_rdy;
  assign _out_ch_load_en = ___in_ch_valid_reg & _out_ch_flop_rdy;
  always @ (posedge clk) begin
    if (rst) begin
      ____state <= 32'h0000_0000;
      ___in_ch_reg <= 32'h0000_0000;
      ___in_ch_valid_reg <= 1'h0;
      ___out_ch_reg <= 32'h0000_0000;
      ___out_ch_valid_reg <= 1'h0;
    end else begin
      ____state <= p0_stage_done ? acc : ____state;
      ___in_ch_reg <= _in_ch_load_en ? _in_ch : ___in_ch_reg;
      ___in_ch_valid_reg <= _in_ch_flop_rdy ? _in_ch_vld : ___in_ch_valid_reg;
      ___out_ch_reg <= _out_ch_load_en ? acc : ___out_ch_reg;
      ___out_ch_valid_reg <= _out_ch_flop_rdy ? ___in_ch_valid_reg : ___out_ch_valid_reg;
    end
  end
  assign _in_ch_rdy = _in_ch_flop_rdy;
  assign _out_ch = ___out_ch_reg;
  assign _out_ch_vld = ___out_ch_valid_reg;
endmodule
