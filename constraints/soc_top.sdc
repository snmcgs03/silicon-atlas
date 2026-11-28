# soc_top.sdc : timing constraints for the Volume 6 SoC (rtl/soc/soc_top.sv), SDC 2.1, SKY130 HD target.
# Checked by tools/sdc/sdc_check.py: every port and clock named here exists, and every port is constrained.
#
# Clock plan
#   clk       core, L2, fabric, peripherals       50 MHz (20 ns) on SKY130; the same RTL closes ~150 MHz at 28 nm
#   jtag_tck  debug transport                     10 MHz, asynchronous to clk (DMI crossing in riscv-dbg)
#   spi_sck   generated from clk by the SPI block (divide by 2 or more), forwarded to the flash
#   clk_rtc   RTC domain: 32,768 Hz crystal, asynchronous (APB crossing cr_apb_cdc, interrupt via 2 flops)
set_units -time ns -capacitance pF

create_clock -name clk      -period 20.0  [get_ports clk]
create_clock -name jtag_tck -period 100.0 [get_ports jtag_tck]
create_clock -name clk_rtc  -period 30517.6 [get_ports clk_rtc]
create_generated_clock -name spi_sck -source [get_ports clk] -divide_by 2 [get_ports spi_sck]

set_clock_groups -asynchronous -group {clk spi_sck} -group {jtag_tck} -group {clk_rtc}
set_clock_uncertainty -setup 0.50 [get_clocks clk]          ;# jitter + pre-CTS skew
set_clock_uncertainty -hold  0.10 [get_clocks clk]
set_clock_transition 0.15 [get_clocks {clk jtag_tck}]
set_clock_latency -source 0.5 [get_clocks clk]

# Board-level budgets: 40 % of the period for logic outside the chip on each side
set CLK_IN_DELAY  8.0
set CLK_OUT_DELAY 8.0

# AXI4 master to the DRAM controller (same clock, on-board or on-chip controller)
set AXI_IN  [get_ports {aw_ready w_ready b_valid ar_ready r_valid b_id* r_id* b_resp* r_resp* r_data* r_last}]
set AXI_OUT [get_ports {aw_valid w_valid b_ready ar_valid r_ready aw_addr* ar_addr* w_data* aw_len* ar_len* aw_id* ar_id* aw_size* ar_size* aw_burst* ar_burst* w_strb* w_last}]
set_input_delay  -clock clk $CLK_IN_DELAY  $AXI_IN
set_output_delay -clock clk $CLK_OUT_DELAY $AXI_OUT

# SPI NOR flash: data returns relative to the forwarded spi_sck
set_input_delay  -clock spi_sck -max 6.0 [get_ports {spi_dq*}]
set_input_delay  -clock spi_sck -min 1.0 [get_ports {spi_dq*}]
set_output_delay -clock spi_sck -max 3.0 [get_ports {spi_mosi spi_mosi_oe spi_cs_n}]
set_output_delay -clock spi_sck -min -1.0 [get_ports {spi_mosi spi_mosi_oe spi_cs_n}]

# JTAG: TDI/TMS sampled on the rising TCK edge, TDO launched on the falling edge
set_input_delay  -clock jtag_tck 20.0 [get_ports {jtag_tms jtag_tdi}]
set_output_delay -clock jtag_tck 20.0 [get_ports jtag_tdo]

# Peripheral pads (pin mux): outputs are PWM, I2C open-drain enables and GPIO, timed like any clk output;
# inputs are synchronised by 2 flops in ps_pinmux (I2C SCL/SDA at most 1 MHz). The power controller's
# isolation and power-good signals come from a clk-domain controller on the same die.
set_output_delay -clock clk $CLK_OUT_DELAY [get_ports {pad_o* pad_oe* pad_pu*}]
set_false_path -from [get_ports {pad_i*}]
set_input_delay  -clock clk $CLK_IN_DELAY  [get_ports {rtc_iso rtc_pwr_on}]

# Asynchronous pins: synchronised inside (2-flop synchronisers), not timed
set_false_path -from [get_ports {rst_n jtag_trst_n uart_rx gpio_in*}]
set_false_path -to   [get_ports {uart_tx gpio_out* gpio_oe* wdt_reset ndmreset debug_mode*}]

# Simulation-only ports (verification view, test exit): removed in the silicon top level
set_false_path -to   [get_ports {exit_valid exit_data* retire* cm_* d_* dma_* ev_*}]

# Drive and load
set_driving_cell -lib_cell sky130_fd_sc_hd__buf_2 -pin X [all_inputs]
set_load 0.02 [all_outputs]

# Design rules for repair
set_max_fanout 10 [current_design]
set_max_transition 1.5 [current_design]
