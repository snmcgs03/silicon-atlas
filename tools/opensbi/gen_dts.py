#!/usr/bin/env python3
"""gen_dts.py N : the device tree of the Silicon Atlas SoC with N harts (Volume 6), for OpenSBI's generic
platform (and, the same nodes, for an operating system). Every address and interrupt number here is the
hardware's: rtl/soc/soc_apb.sv (memory map), rtl/soc/soc_top.sv (PLIC sources, contexts)."""
import sys
n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
CLK = 50_000_000                       # mtime counts system clocks
cpus = "".join(f"""
    cpu{h}: cpu@{h} {{
      device_type = "cpu"; reg = <{h}>; status = "okay";
      compatible = "riscv";
      riscv,isa = "rv32imafdc_zicsr_zifencei_zicntr_zba_zbb_zbc_zbs_zicond_zve32f";
      riscv,isa-base = "rv32i";
      riscv,isa-extensions = "i", "m", "a", "f", "d", "c", "zicsr", "zifencei", "zicntr";
      mmu-type = "riscv,sv32";
      clock-frequency = <{CLK}>;
      cpu{h}_intc: interrupt-controller {{
        #interrupt-cells = <1>; interrupt-controller; compatible = "riscv,cpu-intc";
      }};
    }};""" for h in range(n))
clint_ints = " ".join(f"&cpu{h}_intc 3 &cpu{h}_intc 7" for h in range(n))          # MSIP, MTIP
plic_ints  = " ".join(f"&cpu{h}_intc 11 &cpu{h}_intc 9" for h in range(n))         # context 2h = M ext, 2h+1 = S ext
print(f"""/dts-v1/;
/ {{
  #address-cells = <1>; #size-cells = <1>;
  compatible = "atlas,riscv-soc"; model = "Silicon Atlas SoC ({n} hart{'s' if n > 1 else ''})";
  chosen {{ stdout-path = "/soc/serial@10000000:115200"; }};
  cpus {{
    #address-cells = <1>; #size-cells = <0>;
    timebase-frequency = <{CLK}>;{cpus}
  }};
  poweroff {{ compatible = "syscon-poweroff"; regmap = <&test>; offset = <0>; value = <0x5555>; }};
  reboot {{ compatible = "syscon-reboot"; regmap = <&test>; offset = <0>; value = <0x7777>; }};
  memory@80000000 {{ device_type = "memory"; reg = <0x80000000 0x100000>; }};
  soc {{
    #address-cells = <1>; #size-cells = <1>; compatible = "simple-bus"; ranges;
    test: test@100000 {{ compatible = "sifive,test1", "sifive,test0", "syscon"; reg = <0x100000 0x1000>; }};
    clint@2000000 {{ compatible = "sifive,clint0", "riscv,clint0"; reg = <0x2000000 0x10000>;
                    interrupts-extended = <{clint_ints}>; }};
    plic: interrupt-controller@c000000 {{
      compatible = "sifive,plic-1.0.0", "riscv,plic0"; reg = <0xc000000 0x4000000>;
      #address-cells = <0>; #interrupt-cells = <1>; interrupt-controller;
      riscv,ndev = <31>; interrupts-extended = <{plic_ints}>;
    }};
    serial@10000000 {{ compatible = "ns16550a"; reg = <0x10000000 0x100>; reg-shift = <0>; reg-io-width = <1>;
                      clock-frequency = <1843200>; current-speed = <115200>;
                      interrupt-parent = <&plic>; interrupts = <10>; }};
    gpio@10060000 {{ compatible = "atlas,gpio"; reg = <0x10060000 0x1000>; interrupt-parent = <&plic>; interrupts = <3>; }};
    dma@10080000 {{ compatible = "atlas,dma"; reg = <0x10080000 0x1000>; interrupt-parent = <&plic>; interrupts = <4>; }};
    watchdog@10090000 {{ compatible = "atlas,wdt"; reg = <0x10090000 0x1000>; clock-frequency = <{CLK}>; interrupt-parent = <&plic>; interrupts = <5>; }};
    spi@10040000 {{ compatible = "atlas,spi-xip"; reg = <0x10040000 0x1000>, <0x20000000 0x1000000>;
                   interrupt-parent = <&plic>; interrupts = <6>; }};
    timer@100a0000 {{ compatible = "atlas,pwm-timer"; reg = <0x100a0000 0x100>; #pwm-cells = <2>;
                     interrupt-parent = <&plic>; interrupts = <7>; }};
    i2c@100a0100 {{ compatible = "atlas,i2c"; reg = <0x100a0100 0x100>; #address-cells = <1>; #size-cells = <0>;
                   clock-frequency = <100000>; interrupt-parent = <&plic>; interrupts = <8>;
                   eeprom@50 {{ compatible = "atmel,24c02"; reg = <0x50>; }}; }};
    rtc@100a0200 {{ compatible = "atlas,rtc"; reg = <0x100a0200 0x100>; interrupt-parent = <&plic>; interrupts = <9>; }};
    pinctrl@100a0300 {{ compatible = "atlas,pinmux"; reg = <0x100a0300 0x100>; }};
  }};
}};""")
