// DSLX sources of the Volume 25 Proving Ground problems (Silicon Atlas). Every #[test] passes on XLS v0.0.0-11580-ga4435354f.
fn popcount8(x: u8) -> u4 {
  for (i, n): (u32, u4) in u32:0..u32:8 { n + ((x >> i) as u4 & u4:1) }(u4:0)
}
#[test] fn t_pop() { assert_eq(popcount8(u8:0b1011_0001), u4:4); assert_eq(popcount8(u8:0xff), u4:8) }

fn sat_add8(a: u8, b: u8) -> u8 {
  let s = (a as u9) + (b as u9);
  if s[8+:u1] == u1:1 { u8:0xff } else { s as u8 }
}
#[test] fn t_sat() { assert_eq(sat_add8(u8:200, u8:100), u8:255); assert_eq(sat_add8(u8:20, u8:10), u8:30) }

fn clz8(x: u8) -> u4 {
  let (n, _) = for (i, (n, done)): (u32, (u4, bool)) in u32:0..u32:8 {
    let bit = (x >> (u32:7 - i)) as u1;
    if done || bit == u1:1 { (n, true) } else { (n + u4:1, false) }
  }((u4:0, false));
  n
}
#[test] fn t_clz() { assert_eq(clz8(u8:0), u4:8); assert_eq(clz8(u8:1), u4:7); assert_eq(clz8(u8:0x80), u4:0); assert_eq(clz8(u8:0x17), u4:3) }

fn abs_diff8(a: u8, b: u8) -> u8 { if a > b { a - b } else { b - a } }
#[test] fn t_ad() { assert_eq(abs_diff8(u8:3, u8:10), u8:7); assert_eq(abs_diff8(u8:250, u8:5), u8:245) }

fn gray_dec8(g: u8) -> u8 {
  for (i, b): (u32, u8) in u32:0..u32:8 { b ^ (g >> i) }(u8:0)
}
#[test] fn t_gray() {
  for (i, ()): (u32, ()) in u32:0..u32:256 { let b = i as u8; assert_eq(gray_dec8(b ^ (b >> u8:1)), b) }(())
}

fn bitrev8(x: u8) -> u8 { rev(x) }
#[test] fn t_rev() { assert_eq(bitrev8(u8:0b0000_0001), u8:0b1000_0000); assert_eq(bitrev8(u8:0b1100_1010), u8:0b0101_0011) }

fn max3(a: u8, b: u8, c: u8) -> u8 {
  let m = if a > b { a } else { b };
  if m > c { m } else { c }
}
#[test] fn t_max3() { assert_eq(max3(u8:3, u8:9, u8:5), u8:9); assert_eq(max3(u8:7, u8:7, u8:7), u8:7) }

fn parity32(x: u32) -> u1 { xor_reduce(x) }
#[test] fn t_par() { assert_eq(parity32(u32:0b111), u1:1); assert_eq(parity32(u32:0xF0F0_0000), u1:0) }

enum Op : u2 { ADD = 0, SUB = 1, AND = 2, OR = 3 }
fn alu8(op: Op, a: u8, b: u8) -> u8 {
  match op { Op::ADD => a + b, Op::SUB => a - b, Op::AND => a & b, Op::OR => a | b }
}
#[test] fn t_alu() { assert_eq(alu8(Op::SUB, u8:5, u8:7), u8:254); assert_eq(alu8(Op::OR, u8:0xf0, u8:0x0f), u8:0xff) }

fn crc8_byte(crc: u8, data: u8) -> u8 {
  for (_, c): (u32, u8) in u32:0..u32:8 {
    let mask = -((c >> u8:7) & u8:1);
    (c << u8:1) ^ (u8:0x07 & mask)
  }(crc ^ data)
}
#[test] fn t_crc8() {
  let msg = u8[9]:[0x31, 0x32, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39];
  let c = for (i, c): (u32, u8) in u32:0..u32:9 { crc8_byte(c, msg[i]) }(u8:0);
  assert_eq(c, u8:0xF4)
}

struct Pixel { r: u8, g: u8, b: u8 }
fn luma(p: Pixel) -> u8 {
  (((p.r as u16) * u16:77 + (p.g as u16) * u16:150 + (p.b as u16) * u16:29) >> u16:8) as u8
}
#[test] fn t_luma() { assert_eq(luma(Pixel { r: u8:255, g: u8:255, b: u8:255 }), u8:255); assert_eq(luma(Pixel { r: u8:0, g: u8:0, b: u8:0 }), u8:0) }
