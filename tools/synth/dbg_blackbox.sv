// dbg_blackbox.sv : port-only stand-ins for the PULP Debug Module and JTAG DTM in open-source synthesis (Yosys
// 0.33 cannot read riscv-dbg's reset style). They are taped-out IP synthesised by their owners; here they are
// black boxes, so the gate count is the SoC's own logic. Ports as used by rtl/soc/soc_top.sv.
(* blackbox *)
module dm_top #(parameter int NrHarts = 1, parameter int BusWidth = 32, parameter logic [31:0] DmBaseAddress = 0) (
  input  logic clk_i, rst_ni, testmode_i, input logic [31:0] next_dm_addr_i,
  output logic ndmreset_o, input logic ndmreset_ack_i, output logic dmactive_o,
  output logic [NrHarts-1:0] debug_req_o, input logic [NrHarts-1:0] unavailable_i,
  input  dm::hartinfo_t [NrHarts-1:0] hartinfo_i,
  input  logic slave_req_i, slave_we_i, input logic [31:0] slave_addr_i, input logic [3:0] slave_be_i,
  input  logic [31:0] slave_wdata_i, output logic [31:0] slave_rdata_o,
  output logic master_req_o, output logic [31:0] master_add_o, output logic master_we_o,
  output logic [31:0] master_wdata_o, output logic [3:0] master_be_o, input logic master_gnt_i,
  input  logic master_r_valid_i, master_r_err_i, master_r_other_err_i, input logic [31:0] master_r_rdata_i,
  input  logic dmi_rst_ni, dmi_req_valid_i, output logic dmi_req_ready_o, input dm::dmi_req_t dmi_req_i,
  output logic dmi_resp_valid_o, input logic dmi_resp_ready_i, output dm::dmi_resp_t dmi_resp_o);
endmodule
(* blackbox *)
module dmi_jtag #(parameter logic [31:0] IdcodeValue = 32'h1) (
  input  logic clk_i, rst_ni, testmode_i, output logic dmi_rst_no,
  output dm::dmi_req_t dmi_req_o, output logic dmi_req_valid_o, input logic dmi_req_ready_i,
  input  dm::dmi_resp_t dmi_resp_i, output logic dmi_resp_ready_o, input logic dmi_resp_valid_i,
  input  logic tck_i, tms_i, trst_ni, td_i, output logic td_o, tdo_oe_o);
endmodule
