// soc_testdev.sv : part of the Volume 6 SoC (split from soc_periph.sv; one module per file).
// ---------------------------------------------------------------- test device (QEMU virt "sifive_test")
// write 0x5555: pass; (code << 16) | 0x3333: fail with code. The testbench ends the run.
module soc_testdev (
  input logic psel, penable, pwrite, input logic [31:0] pwdata, output logic exit_valid, output logic [31:0] exit_data);
  assign exit_valid = psel && penable && pwrite; assign exit_data = pwdata;
endmodule

