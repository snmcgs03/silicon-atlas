module tb;
  logic [31:0] a, y, ey; logic rsq; logic [2:0] rm; logic [4:0] fl; int efl, r, n, bad, fd; int ia, irs, irm;
  vec_est7 dut(.a, .rsqrt(rsq), .rm, .y, .flags(fl));
  initial begin
    fd = $fopen("vec.txt","r"); n = 0; bad = 0;
    while ($fscanf(fd, "%h %d %d %h %h\n", ia, irs, irm, ey, efl) == 5) begin
      a = ia; rsq = irs; rm = irm; #1; n++;
      if (y !== ey || fl !== efl[4:0]) begin bad++; if (bad < 6) $display("MISMATCH a=%h rsq=%0d rm=%0d got %h/%b want %h/%b", a, rsq, rm, y, fl, ey, efl[4:0]); end
    end
    $display("vec_est7: %0d vectors, %0d mismatches", n, bad); $finish;
  end
endmodule
