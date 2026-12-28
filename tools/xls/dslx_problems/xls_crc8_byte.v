module xls_crc8_byte(
  input wire [7:0] crc,
  input wire [7:0] data,
  output wire [7:0] out
);
  wire [7:0] xor_584;
  wire [1:0] xor_588;
  wire [1:0] xor_593;
  wire [1:0] xor_598;
  wire [1:0] xor_603;
  wire [1:0] xor_608;
  wire [1:0] xor_613;
  wire [1:0] xor_618;
  assign xor_584 = crc ^ data;
  assign xor_588 = xor_584[1:0] ^ {2{xor_584[7]}};
  assign xor_593 = {xor_588[0], xor_584[7]} ^ {2{xor_584[6]}};
  assign xor_598 = {xor_593[0], xor_584[6]} ^ {2{xor_584[5]}};
  assign xor_603 = {xor_598[0], xor_584[5]} ^ {2{xor_584[4]}};
  assign xor_608 = {xor_603[0], xor_584[4]} ^ {2{xor_584[3]}};
  assign xor_613 = {xor_608[0], xor_584[3]} ^ {2{xor_584[2]}};
  assign xor_618 = {xor_613[0], xor_584[2]} ^ {2{xor_588[1]}};
  assign out = {xor_598[1], xor_603[1], xor_608[1], xor_613[1], xor_618[1], {xor_618[0], xor_588[1]} ^ {2{xor_593[1]}}, xor_593[1]};
endmodule
