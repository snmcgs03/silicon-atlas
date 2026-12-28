// A running sum as a proc: reads one value per transaction, sends the new total.
proc Accum {
  in_ch: chan<u32> in;
  out_ch: chan<u32> out;

  config(in_ch: chan<u32> in, out_ch: chan<u32> out) { (in_ch, out_ch) }

  init { u32:0 }

  next(acc: u32) {
    let (tok, x) = recv(join(), in_ch);
    let acc = acc + x;
    send(tok, out_ch, acc);
    acc
  }
}

#[test_proc]
proc AccumTest {
  terminator: chan<bool> out;
  to_dut: chan<u32> out;
  from_dut: chan<u32> in;

  config(terminator: chan<bool> out) {
    let (to_dut_s, to_dut_r) = chan<u32>("to_dut");
    let (from_dut_s, from_dut_r) = chan<u32>("from_dut");
    spawn Accum(to_dut_r, from_dut_s);
    (terminator, to_dut_s, from_dut_r)
  }

  init { () }

  next(state: ()) {
    let tok = send(join(), to_dut, u32:5);
    let (tok, a) = recv(tok, from_dut);
    assert_eq(a, u32:5);
    let tok = send(tok, to_dut, u32:7);
    let (tok, b) = recv(tok, from_dut);
    assert_eq(b, u32:12);
    send(tok, terminator, true);
  }
}
