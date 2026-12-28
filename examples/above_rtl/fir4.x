// 4-tap FIR: y = sum(c[i] * x[i]), 8-bit signed samples and coefficients, 18-bit result.
fn fir4(x: s8[4], c: s8[4]) -> s18 {
  for (i, acc): (u32, s18) in u32:0..u32:4 {
    acc + (x[i] as s18) * (c[i] as s18)
  }(s18:0)
}

#[test]
fn fir4_test() {
  assert_eq(fir4(s8[4]:[1, 2, 3, 4], s8[4]:[1, 1, 1, 1]), s18:10);
  assert_eq(fir4(s8[4]:[-128, -128, -128, -128], s8[4]:[-128, -128, -128, -128]), s18:65536);
}
