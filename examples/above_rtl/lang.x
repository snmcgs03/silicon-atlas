// Language tour: struct, enum + match, parametric function, quickcheck (Silicon Atlas, Volume 25).
import std;

struct Pixel { r: u8, g: u8, b: u8 }

enum Op : u2 { ADD = 0, SUB = 1, AND = 2, OR = 3 }

fn alu(op: Op, a: u8, b: u8) -> u8 {
  match op {
    Op::ADD => a + b,
    Op::SUB => a - b,
    Op::AND => a & b,
    Op::OR => a | b,
  }
}

// Parametric: works for any width N.
fn sat_add<N: u32>(a: uN[N], b: uN[N]) -> uN[N] {
  let (carry, sum) = std::uadd_with_overflow<N>(a, b);
  if carry { all_ones!<uN[N]>() } else { sum }
}

fn luma(p: Pixel) -> u8 {
  // (2r + 5g + b) / 8, a cheap brightness estimate
  let s = (p.r as u12) * u12:2 + (p.g as u12) * u12:5 + (p.b as u12);
  (s >> 3) as u8
}

#[test]
fn tests() {
  assert_eq(alu(Op::SUB, u8:3, u8:5), u8:254);
  assert_eq(sat_add(u8:200, u8:100), u8:255);
  assert_eq(sat_add(u4:3, u4:4), u4:7);
  assert_eq(luma(Pixel { r: u8:255, g: u8:255, b: u8:255 }), u8:255);
}

#[quickcheck]
fn sat_add_never_wraps(a: u8, b: u8) -> bool { sat_add(a, b) >= a }
