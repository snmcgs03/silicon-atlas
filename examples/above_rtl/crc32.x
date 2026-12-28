// CRC-32 (IEEE 802.3, reflected polynomial 0xEDB88320), one byte per call.
fn crc32_byte(crc: u32, data: u8) -> u32 {
  let crc = crc ^ (data as u32);
  for (_, crc): (u32, u32) in u32:0..u32:8 {
    let mask = -(crc & u32:1);           // all ones when the low bit is 1
    (crc >> u32:1) ^ (u32:0xEDB88320 & mask)
  }(crc)
}

#[test]
fn check_123456789() {
  let msg = u8[9]:[u8:0x31, u8:0x32, u8:0x33, u8:0x34, u8:0x35, u8:0x36, u8:0x37, u8:0x38, u8:0x39];
  let crc = for (i, crc): (u32, u32) in u32:0..u32:9 { crc32_byte(crc, msg[i]) }(u32:0xFFFFFFFF);
  assert_eq(!crc, u32:0xCBF43926)
}
