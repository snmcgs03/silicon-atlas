## atlas.xdc : Digilent Arty A7-100T constraints for rtl/fpga/atlas_arty_top.sv (pins from Digilent's
## Arty-A7-100-Master.xdc, github.com/Digilent/digilent-xdc)
set_property -dict { PACKAGE_PIN E3  IOSTANDARD LVCMOS33 } [get_ports CLK100MHZ]
create_clock -name sys_clk_pin -period 10.000 -waveform {0 5} [get_ports CLK100MHZ]
set_property -dict { PACKAGE_PIN C2  IOSTANDARD LVCMOS33 } [get_ports ck_rst]
## USB-UART
set_property -dict { PACKAGE_PIN D10 IOSTANDARD LVCMOS33 } [get_ports uart_rxd_out]
set_property -dict { PACKAGE_PIN A9  IOSTANDARD LVCMOS33 } [get_ports uart_txd_in]
## LEDs LD4-LD7, switches SW0-SW3
set_property -dict { PACKAGE_PIN H5  IOSTANDARD LVCMOS33 } [get_ports {led[0]}]
set_property -dict { PACKAGE_PIN J5  IOSTANDARD LVCMOS33 } [get_ports {led[1]}]
set_property -dict { PACKAGE_PIN T9  IOSTANDARD LVCMOS33 } [get_ports {led[2]}]
set_property -dict { PACKAGE_PIN T10 IOSTANDARD LVCMOS33 } [get_ports {led[3]}]
set_property -dict { PACKAGE_PIN A8  IOSTANDARD LVCMOS33 } [get_ports {sw[0]}]
set_property -dict { PACKAGE_PIN C11 IOSTANDARD LVCMOS33 } [get_ports {sw[1]}]
set_property -dict { PACKAGE_PIN C10 IOSTANDARD LVCMOS33 } [get_ports {sw[2]}]
set_property -dict { PACKAGE_PIN A10 IOSTANDARD LVCMOS33 } [get_ports {sw[3]}]
## QSPI flash (SCK is CCLK, driven through STARTUPE2)
set_property -dict { PACKAGE_PIN L13 IOSTANDARD LVCMOS33 } [get_ports qspi_cs]
set_property -dict { PACKAGE_PIN K17 IOSTANDARD LVCMOS33 PULLUP TRUE } [get_ports {qspi_dq[0]}]
set_property -dict { PACKAGE_PIN K18 IOSTANDARD LVCMOS33 PULLUP TRUE } [get_ports {qspi_dq[1]}]
set_property -dict { PACKAGE_PIN L14 IOSTANDARD LVCMOS33 PULLUP TRUE } [get_ports {qspi_dq[2]}]
set_property -dict { PACKAGE_PIN M14 IOSTANDARD LVCMOS33 PULLUP TRUE } [get_ports {qspi_dq[3]}]
## JTAG on Pmod JA (JA1 TCK, JA2 TMS, JA3 TDI, JA4 TDO, JA7 TRST#)
set_property -dict { PACKAGE_PIN G13 IOSTANDARD LVCMOS33 } [get_ports jtag_tck]
set_property -dict { PACKAGE_PIN B11 IOSTANDARD LVCMOS33 } [get_ports jtag_tms]
set_property -dict { PACKAGE_PIN A11 IOSTANDARD LVCMOS33 } [get_ports jtag_tdi]
set_property -dict { PACKAGE_PIN D12 IOSTANDARD LVCMOS33 } [get_ports jtag_tdo]
set_property -dict { PACKAGE_PIN D13 IOSTANDARD LVCMOS33 PULLUP TRUE } [get_ports jtag_trst_n]
## TCK is not on a clock-capable pin; JTAG at <= 10 MHz is a separate clock domain (dmi_jtag's CDC handles it)
set_property CLOCK_DEDICATED_ROUTE FALSE [get_nets -of [get_ports jtag_tck]]
create_clock -name tck -period 100.000 [get_ports jtag_tck]
set_clock_groups -asynchronous -group [get_clocks -include_generated_clocks sys_clk_pin] -group [get_clocks tck]
## asynchronous inputs and slow outputs
set_false_path -from [get_ports {ck_rst uart_txd_in sw[*] jtag_trst_n}]
set_false_path -to [get_ports {led[*] uart_rxd_out}]
## configuration: SPI x4 boot, 3.3 V bank 0
set_property CONFIG_VOLTAGE 3.3 [current_design]
set_property CFGBVS VCCO [current_design]
set_property BITSTREAM.CONFIG.SPI_BUSWIDTH 4 [current_design]
set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
