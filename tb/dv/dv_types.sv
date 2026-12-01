// Silicon Atlas, Volume 17: SystemVerilog data types for verification.
// Run: verilator --binary --timing -Wno-fatal tb/dv/dv_types.sv --top-module dv_types
module dv_types;
  typedef enum logic [1:0] {IDLE, BUSY, DONE} state_t;
  typedef struct packed { logic [3:0] id; logic [7:0] data; } beat_t;
  int        dyn[];          // dynamic array: size set at run time
  int        q[$];           // queue: push and pop at both ends
  int        aa[string];     // associative array: sparse, keyed by any type
  bit [7:0]  mem[int];       // sparse memory model: only written addresses exist
  initial begin
    state_t s = BUSY;
    beat_t b = '{id: 4'h3, data: 8'hA5};
    logic [3:0] x4 = 4'b10x1;           // 4-state: x and z are real values
    bit   [3:0] b2 = x4;                // 2-state: x becomes 0 on assignment
    dyn = new[4]; foreach (dyn[i]) dyn[i] = i * i;
    q.push_back(10); q.push_back(20); q.push_front(5);
    aa["read"] = 3; aa["write"] = 7;
    mem[32'h1000] = 8'h11; mem[32'h8000_0000] = 8'h22;
    $display("enum %s = %0d, next = %s", s.name(), s, s.next().name());
    $display("struct id=%h data=%h packed=%h", b.id, b.data, b);
    $display("4-state %b -> 2-state %b", x4, b2);
    $display("dyn size %0d last %0d", dyn.size(), dyn[3]);
    $display("queue %p front %0d back %0d", q, q[0], q[$]);
    $display("assoc %0d keys, exists(write)=%0d", aa.num(), aa.exists("write"));
    $display("sparse memory: %0d entries, 0x1000=%h", mem.num(), mem[32'h1000]);
    if (s.next() == DONE && b2 == 4'b1001 && dyn[3] == 9 && q[$] == 20 && aa.num() == 2 && mem.num() == 2)
      $display("PASS dv_types");
    else $display("FAIL dv_types");
    $finish;
  end
endmodule
