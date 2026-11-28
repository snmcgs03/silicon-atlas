// i2c_eeprom.sv : behavioural I2C EEPROM for SoC-level tests (Volume 6). Same protocol as the model in
// tb/tb_periph.sv: 7-bit address ADDR, a pointer byte then data on writes, sequential reads, NACK ends a read.
//   scl, sda   the bus levels (open drain, pulled up by the testbench)
//   scl_oe     1 = the EEPROM holds SCL low (clock stretching, STRETCH=1)
//   sda_oe     1 = the EEPROM pulls SDA low (ACK, or a 0 data bit)
module i2c_eeprom #(parameter logic [6:0] ADDR = 7'h50, parameter bit STRETCH = 1) (
  input  wire scl, sda,
  output logic scl_oe = 0, sda_oe = 0);
  logic [7:0] mem [256];
  int bitn, state, nxt, stretches = 0, writes = 0, reads = 0;
  logic [7:0] sh, ptr; bit rd, act = 0;
  localparam int IDLE = 0, ADR = 1, PTR = 2, WDATA = 3, RDATA = 4, ACKOUT = 5, ACKIN = 6;
  initial foreach (mem[k]) mem[k] = 8'hFF;                                   // erased
  always @(negedge sda) if (scl) begin state = ADR; bitn = 0; act = 1; sda_oe = 0; end   // START
  always @(posedge sda) if (scl) begin state = IDLE; act = 0; sda_oe = 0; end            // STOP
  always @(posedge scl) if (act)
    case (state)
      ADR, PTR, WDATA: begin sh = {sh[6:0], sda}; bitn++; end
      ACKIN: if (sda) state = IDLE; else begin state = RDATA; bitn = 0; sh = mem[ptr]; end
      default: ;
    endcase
  always @(negedge scl) if (act) begin
    #2;
    case (state)
      ADR:   if (bitn == 8) begin
               if (sh[7:1] == ADDR) begin rd = sh[0]; sda_oe = 1; state = ACKOUT; nxt = rd ? RDATA : PTR; end
               else begin state = IDLE; act = 0; end                       // another device: no ACK
             end
      PTR:   if (bitn == 8) begin ptr = sh; sda_oe = 1; state = ACKOUT; nxt = WDATA; end
      WDATA: if (bitn == 8) begin mem[ptr] = sh; ptr++; writes++; sda_oe = 1; state = ACKOUT; nxt = WDATA; end
      ACKOUT: begin
               sda_oe = 0; state = nxt; bitn = 0;
               if (STRETCH && $urandom % 3 == 0) begin stretches++; scl_oe = 1; #($urandom % 3000 + 500); scl_oe = 0; end
               if (state == RDATA) begin sh = mem[ptr]; sda_oe = !sh[7]; bitn = 1; end
             end
      RDATA: if (bitn == 8) begin sda_oe = 0; ptr++; reads++; state = ACKIN; end
             else begin sda_oe = !sh[7 - bitn]; bitn++; end
      default: ;
    endcase
  end
endmodule
