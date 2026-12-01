// Silicon Atlas, Volume 17: classes, inheritance, polymorphism, copy, parameterised classes.
module dv_oop;
  class Txn;
    bit [31:0] addr; bit [31:0] data; static int count = 0; int id;
    function new(bit [31:0] a = 0, bit [31:0] d = 0); addr = a; data = d; id = count++; endfunction
    virtual function string show(); return $sformatf("Txn#%0d %h<=%h", id, addr, data); endfunction
    function Txn copy(); Txn t = new(addr, data); return t; endfunction
  endclass
  class ErrTxn extends Txn;                      // inheritance: adds a field, overrides show()
    bit inject;
    function new(bit [31:0] a = 0); super.new(a, 32'hDEAD); inject = 1; endfunction
    virtual function string show(); return {super.show(), " (error injected)"}; endfunction
  endclass
  class Fifo #(type T = int, int DEPTH = 4);      // parameterised by type and depth
    T items[$];
    function bit put(T t); if (items.size() == DEPTH) return 0; items.push_back(t); return 1; endfunction
    function T get(); return items.pop_front(); endfunction
  endclass
  initial begin
    Txn a, b, c; ErrTxn e; Fifo #(Txn, 2) f = new(); string s;
    a = new(32'h100, 32'h1);
    b = a;                                       // copies the HANDLE: same object
    c = a.copy();                                // a new object
    b.data = 32'h2;
    e = new(32'h200);
    a = e;                                       // base handle to derived object
    s = a.show();                                // virtual: calls ErrTxn::show
    $display("%s", s); $display("%s | %s", b.show(), c.show());
    void'(f.put(b)); void'(f.put(c));
    $display("fifo full put returns %0d", f.put(e));
    if (b.data == 2 && c.data == 1 && s.len() > 0 && f.get() == b && Txn::count == 3) $display("PASS dv_oop");
    else $display("FAIL dv_oop");
    $finish;
  end
endmodule
