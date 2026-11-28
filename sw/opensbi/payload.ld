OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
  . = 0x80060000;                     /* FW_PAYLOAD_OFFSET = 0x60000 inside the 1 MiB DRAM */
  .text : { *(.text.start) *(.text .text.*) }
  .rodata : { *(.rodata .rodata.* .srodata .srodata.*) }
  .data : { *(.data .data.* .sdata .sdata.*) }
  .bss : { *(.bss .bss.* .sbss .sbss.* COMMON) }
}
