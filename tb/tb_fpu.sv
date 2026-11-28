// tb_fpu.sv : check the FPU against Berkeley TestFloat vectors (testfloat_gen output).
//   +vec=<file> +op=<n> +fmt=<0|1> +rm=<0..4> +nops=<1..3> +ires=<0|1: result is an integer>
//   +uns=<0|1> +w64=<0|1> +iin=<0|1: operand is an integer>
// Each line: operands..., expected result, expected flags (all hex). Prints a summary line.
`timescale 1ns/1ps
module tb_fpu;
  logic clk = 0, rst_n = 0;
  always #5 clk = ~clk;
  logic start; logic [4:0] op; logic fmt; logic [2:0] rm; logic uns, w64;
  logic [63:0] a, b, c, result; logic [4:0] flags; logic busy, done;
  fpu dut (.clk, .rst_n, .start, .op, .fmt, .rm, .iunsigned(uns), .iw64(w64), .a, .b, .c, .busy, .done, .result, .flags);
  string vec; int fd, nops, ires, iin, n, bad, opi, fmti, rmi, unsi, w64i, maxshow;
  logic [63:0] x[0:2], er; logic [4:0] ef; logic [63:0] got;
  function automatic [63:0] fbox(input logic [63:0] v); return fmt ? v : {32'hFFFF_FFFF, v[31:0]}; endfunction
  initial begin
    void'($value$plusargs("vec=%s", vec));
    void'($value$plusargs("op=%d", opi)); void'($value$plusargs("fmt=%d", fmti)); void'($value$plusargs("rm=%d", rmi));
    void'($value$plusargs("nops=%d", nops)); if (!$value$plusargs("ires=%d", ires)) ires = 0;
    if (!$value$plusargs("iin=%d", iin)) iin = 0; if (!$value$plusargs("uns=%d", unsi)) unsi = 0;
    if (!$value$plusargs("w64=%d", w64i)) w64i = 0;
    op = opi; fmt = fmti; rm = rmi; uns = unsi; w64 = w64i; start = 0; n = 0; bad = 0; maxshow = 10;
    fd = $fopen(vec, "r");
    repeat (2) @(posedge clk); rst_n = 1; @(posedge clk);
    while (!$feof(fd)) begin : one
      int r;
      if (nops == 1) r = $fscanf(fd, "%h %h %h\n", x[0], er, ef);
      else if (nops == 2) r = $fscanf(fd, "%h %h %h %h\n", x[0], x[1], er, ef);
      else r = $fscanf(fd, "%h %h %h %h %h\n", x[0], x[1], x[2], er, ef);
      if (r != nops + 2) disable one;
      // f32 <-> f64 (op 20): the source has the other format from fmt (which names the destination)
      if (op == 5'd20) a = fmt ? {32'hFFFF_FFFF, x[0][31:0]} : x[0];
      else             a = iin ? x[0] : fbox(x[0]);
      b = fbox(x[1]); c = fbox(x[2]);
      if (iin && !w64 && !uns) a = {{32{x[0][31]}}, x[0][31:0]};
      start = 1; @(posedge clk); start = 0;
      while (!done) @(posedge clk);
      #1;
      got = result;
      if (ires) begin
        if (!w64) begin got = {32'b0, got[31:0]}; er = {32'b0, er[31:0]}; end
      end else if (!fmt) begin
        if (got[63:32] != 32'hFFFF_FFFF) got = 64'hDEAD; else got = {32'b0, got[31:0]};
      end
      n++;
      if (got !== er || flags !== ef) begin
        bad++;
        if (maxshow > 0) begin maxshow--;
          $display("MISMATCH %h %h %h: expected %h/%h got %h/%h", x[0], x[1], x[2], er, ef, got, flags); end
      end
      @(posedge clk);
    end
    $display("RESULT %s op=%0d fmt=%0d rm=%0d: %0d vectors, %0d mismatches", vec, opi, fmti, rmi, n, bad);
    $finish;
  end
endmodule
