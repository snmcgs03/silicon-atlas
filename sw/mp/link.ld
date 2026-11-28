/* link.ld : bare-metal SMP programs (Volume 5). One image, all harts start at 0x8000_0000. */
OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
  . = 0x80000000;
  .text   : { *(.text.init) *(.text .text.*) }
  .rodata : { *(.rodata .rodata.*) *(.srodata .srodata.*) }
  . = ALIGN(16);
  .data   : { *(.data .data.*) *(.sdata .sdata.*) }
  . = ALIGN(16);
  __bss_start = .;
  .bss    : { *(.bss .bss.*) *(.sbss .sbss.*) *(COMMON) }
  . = ALIGN(16);
  __bss_end = .;
  . = 0x800F0000;          /* 4 KiB stack per hart, below 0x8010_0000 (the testbench has 1 MiB) */
  _stack_top = 0x80100000;
}
