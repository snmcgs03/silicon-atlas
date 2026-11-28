/* link_256k.ld : programs for the Arty A7 build (256 KiB of block RAM at 0x8000_0000): sw/mp/link.ld with the stacks
   at the top of 256 KiB. */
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
  ASSERT(. <= 0x8003C000, "program too large for 256 KiB with 4 stacks")
  _stack_top = 0x80040000;
}
