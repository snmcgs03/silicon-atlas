/* Same layout as riscv-tests env/p/link.ld, but with read-only data and small data
   listed explicitly: GNU ld appends orphan sections at the end, LLVM lld may place them
   first, which would move _start away from 0x80000000. */
OUTPUT_ARCH( "riscv" )
ENTRY(_start)
SECTIONS
{
  . = 0x80000000;
  .text.init : { *(.text.init) }
  . = ALIGN(0x1000);
  .tohost : { *(.tohost) }
  . = ALIGN(0x1000);
  .text : { *(.text) *(.text.*) }
  . = ALIGN(0x1000);
  .rodata : { *(.rodata) *(.rodata.*) *(.srodata*) }
  .data : { *(.data) *(.data.*) *(.sdata*) }
  .bss : { *(.sbss*) *(.bss) *(.bss.*) }
  _end = .;
}
