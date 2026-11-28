OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
  . = 0x80000000;
  .text.init : { *(.text.init) }
  .text      : { *(.text*) }
  . = ALIGN(0x1000);
  .tohost    : { *(.tohost) }
  .rodata    : { *(.rodata*) *(.srodata*) }
  .data      : { *(.data*) *(.sdata*) }
  .bss       : { __bss_start = .; *(.bss*) *(.sbss*) *(COMMON) __bss_end = .; }
  . = ALIGN(16);
  __stack_top = . + 0x4000;
}
