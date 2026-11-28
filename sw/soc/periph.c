// periph.c : the peripheral subsystem on the SoC (Volume 6, chapter "A second peripheral subsystem").
// Uses only the generated headers (sw/include/*_regs.h). Hart 0:
//   1. timer: one-shot countdown, interrupt through the PLIC (source 7), W1C status
//   2. PWM on pads 0-3 (pin mux function 4), duty sampled by software through PINMUX_PAD_IN
//   3. I2C on pads 6/7 (function 3): write 8 bytes to the EEPROM at 0x50, read them back; done interrupts (source 8)
//   4. RTC in its own clock domain: load, count, alarm interrupt (source 9) across the clock-domain bridge
// The testbench (tb/tb_soc.sv) puts an I2C EEPROM with clock stretching on pads 6/7.
#include "soc.h"
#include "timer_regs.h"
#include "i2c_regs.h"
#include "rtc_regs.h"
#include "pinmux_regs.h"
#define TIM(r) REG32(PERIPH_BASE + TIMER_BASE_OFFSET + (r))
#define I2C(r) REG32(PERIPH_BASE + I2C_BASE_OFFSET + (r))
#define RTC(r) REG32(PERIPH_BASE + RTC_BASE_OFFSET + (r))
#define PMX(r) REG32(PERIPH_BASE + PINMUX_BASE_OFFSET + (r))
static volatile uint32_t n_timer, n_i2c, n_rtc, stray;
static int fails;
static void check(int ok, const char *what) { if (!ok) { puts_("FAIL "); puts_(what); putch('\n'); fails++; } }
void handle_trap(uint32_t cause, uint32_t epc) {
  (void)epc;
  if (cause != 0x8000000Bu) exit_(83);
  uint32_t id = REG32(PLIC_CLAIM(CTX_M(0)));
  if      (id == IRQ_TIMER) { TIM(TIMER_STATUS) = TIMER_STATUS_EXPIRED_MASK; n_timer++; }
  else if (id == IRQ_I2C)   { I2C(I2C_STATUS) = I2C_STATUS_DONE_MASK; n_i2c++; }
  else if (id == IRQ_RTC)   { RTC(RTC_STATUS) = RTC_STATUS_ALARM_MASK; RTC(RTC_CTRL) = RTC_CTRL_EN_MASK; n_rtc++; }
  else stray++;
  REG32(PLIC_CLAIM(CTX_M(0))) = id;
}
// one I2C command; waits for its interrupt; returns the NACK flag (writes) or the byte (reads)
static uint32_t i2c(uint32_t cmd, uint32_t tx) {
  uint32_t before = n_i2c;
  if (cmd & I2C_CMD_WRITE_MASK) I2C(I2C_TXDATA) = tx;
  I2C(I2C_CMD) = cmd;
  while (n_i2c == before) ;
  return (cmd & I2C_CMD_READ_MASK) ? I2C(I2C_RXDATA) & 0xFF : (I2C(I2C_STATUS) & I2C_STATUS_RX_NACK_MASK) != 0;
}
int test(uint32_t h) {
  if (h) return 0;
  for (int s = IRQ_TIMER; s <= IRQ_RTC; s++) REG32(PLIC_PRIO(s)) = 1;
  REG32(PLIC_THRESHOLD(CTX_M(0))) = 0;
  REG32(PLIC_ENABLE(CTX_M(0))) = (1u << IRQ_TIMER) | (1u << IRQ_I2C) | (1u << IRQ_RTC);
  irq_on(MEIE);

  // 1. timer: 200 ticks at clk/4, one shot
  TIM(TIMER_PRESC) = 3; TIM(TIMER_LOAD) = 200;
  uint32_t c0 = rdcycle();
  TIM(TIMER_CTRL) = TIMER_CTRL_EN_MASK | TIMER_CTRL_ONESHOT_MASK | TIMER_CTRL_IRQ_EN_MASK;
  while (!n_timer) ;
  uint32_t dt = rdcycle() - c0;
  // never early (201 ticks x 4 clocks); late by the interrupt path and cold misses (this L1 is 1 KB)
  check(n_timer == 1 && dt >= 804 && dt < 4000, "timer interrupt time");
  check(TIM(TIMER_COUNT) == 0, "one-shot stops at 0");
  TIM(TIMER_CTRL) = 0;
  puts_("R timer_cycles "); putu(dt); putch('\n');
  // tick rate, polled: a long window makes the read latency negligible (expect 4 clocks per tick)
  TIM(TIMER_LOAD) = 100000; TIM(TIMER_CTRL) = TIMER_CTRL_EN_MASK;
  uint32_t k0 = TIM(TIMER_COUNT), r0 = rdcycle();
  while (rdcycle() - r0 < 4000) ;
  uint32_t k1 = TIM(TIMER_COUNT), r1 = rdcycle();
  TIM(TIMER_CTRL) = 0;
  uint32_t per1000 = (r1 - r0) * 1000 / (k0 - k1);                // clocks per tick x 1000
  check(per1000 >= 3900 && per1000 <= 4100, "timer tick = presc + 1 clocks");
  puts_("R timer_clk_per_tick_x1000 "); putu(per1000); putch('\n');

  // 2. PWM: period 100 clocks, duty 20/40/60/80 % on pads 0-3; software samples the pad levels
  PMX(PINMUX_FUNC_LO) = 0x4444;
  TIM(TIMER_PWM_PERIOD) = 99;
  TIM(TIMER_PWM_DUTY0) = 20; TIM(TIMER_PWM_DUTY1) = 40; TIM(TIMER_PWM_DUTY2) = 60; TIM(TIMER_PWM_DUTY3) = 80;
  TIM(TIMER_PWM_CTRL) = 0x0F;                                // enable channels 0-3, active high
  uint32_t hi[4] = {0, 0, 0, 0}; const uint32_t NS = 400;
  for (uint32_t i = 0; i < NS; i++) { uint32_t p = PMX(PINMUX_PAD_IN); for (int k = 0; k < 4; k++) hi[k] += (p >> k) & 1; }
  for (int k = 0; k < 4; k++) {
    uint32_t pct = hi[k] * 100 / NS, want = 20 * (k + 1);
    puts_("R pwm"); putu(k); puts_("_pct "); putu(pct); putch('\n');
    check(pct + 8 >= want && pct <= want + 8, "pwm duty sampled through the pads");
  }
  TIM(TIMER_PWM_CTRL) = 0; PMX(PINMUX_FUNC_LO) = 0;

  // 3. I2C: SCL = clk / 20, EEPROM at 0x50
  PMX(PINMUX_FUNC_HI) = 0x3300; PMX(PINMUX_PULL) = 0xC0;
  I2C(I2C_PRESC) = 4; I2C(I2C_CTRL) = I2C_CTRL_EN_MASK | I2C_CTRL_IRQ_EN_MASK;
  const uint8_t msg[8] = {0x53, 0x49, 0x4C, 0x49, 0x43, 0x4F, 0x4E, 0x21};   // "SILICON!"
  i2c(I2C_CMD_START_MASK, 0);
  check(!i2c(I2C_CMD_WRITE_MASK, 0xA0), "eeprom address ack (write)");
  check(!i2c(I2C_CMD_WRITE_MASK, 0x10), "pointer ack");
  for (int k = 0; k < 8; k++) check(!i2c(I2C_CMD_WRITE_MASK, msg[k]), "data ack");
  i2c(I2C_CMD_STOP_MASK, 0);
  i2c(I2C_CMD_START_MASK, 0);                                // set the pointer, then a repeated start to read
  i2c(I2C_CMD_WRITE_MASK, 0xA0); i2c(I2C_CMD_WRITE_MASK, 0x10);
  i2c(I2C_CMD_START_MASK, 0);
  check(!i2c(I2C_CMD_WRITE_MASK, 0xA1), "eeprom address ack (read)");
  uint32_t bad = 0;
  puts_("I2C read: ");
  for (int k = 0; k < 8; k++) {
    uint32_t b = i2c(I2C_CMD_READ_MASK | (k == 7 ? I2C_CMD_NACK_MASK : 0), 0);
    putch((char)b); bad += b != msg[k];
  }
  putch('\n');
  i2c(I2C_CMD_STOP_MASK, 0);
  check(bad == 0, "eeprom read back");
  i2c(I2C_CMD_START_MASK, 0);
  check(i2c(I2C_CMD_WRITE_MASK, 0xB0) == 1, "no device at 0x58: NACK");
  i2c(I2C_CMD_STOP_MASK, 0);
  I2C(I2C_CTRL) = 0;
  puts_("R i2c_irqs "); putu(n_i2c); putch('\n');

  // 4. RTC: 4 RTC clocks per "second"; alarm 10 seconds after load
  RTC(RTC_PRESC) = 3; RTC(RTC_SET) = 1000; RTC(RTC_CMD) = RTC_CMD_LOAD_MASK;
  RTC(RTC_ALARM) = 1010; RTC(RTC_CTRL) = RTC_CTRL_EN_MASK | RTC_CTRL_ALARM_EN_MASK;
  uint32_t t0 = RTC(RTC_TIME);
  while (!n_rtc) ;
  uint32_t t1 = RTC(RTC_TIME);
  check(t0 >= 1000 && t0 < 1010, "rtc load (counting from 1000, before the alarm)");
  check(t1 >= 1010 && t1 < 1100, "rtc alarm not early");
  check((RTC(RTC_STATUS) & RTC_STATUS_ALARM_MASK) == 0, "alarm status cleared across the bridge");
  // RTC rate across the clock crossing: 4 RTC clocks of 37.3 ns per second = 14.92 core clocks per second
  uint32_t s0 = RTC(RTC_TIME), q0 = rdcycle();
  while (rdcycle() - q0 < 6000) ;
  uint32_t s1 = RTC(RTC_TIME), q1 = rdcycle();
  uint32_t cps100 = (q1 - q0) * 100 / (s1 - s0);                 // core clocks per RTC second x 100
  check(cps100 >= 1430 && cps100 <= 1560, "rtc rate (14.92 clocks per second)");
  puts_("R rtc_clk_per_s_x100 "); putu(cps100); putch('\n');
  puts_("R rtc_t0 "); putu(t0); puts_("\nR rtc_alarm_at "); putu(t1); puts_("\nR rtc_irqs "); putu(n_rtc); putch('\n');
  RTC(RTC_CTRL) = 0;

  irq_off();
  check(stray == 0, "no stray interrupts");
  puts_(fails ? "PERIPH FAIL\n" : "PERIPH PASS\n");
  return fails != 0;
}
