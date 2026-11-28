/* link.ld : one image at 0x8000_0000: M firmware, S kernel, then the user program on its
   own 4 KiB-aligned pages (the kernel maps them at virtual 0x0040_0000), then zeroed data. */
OUTPUT_ARCH("riscv")
ENTRY(_start)
SECTIONS
{
  . = 0x80000000;
  .text   : { *(.text.m) *(EXCLUDE_FILE(*user.o) .text .text.*) }
  .rodata : { *(EXCLUDE_FILE(*user.o) .rodata .rodata.* .srodata*) }
  .data   : { *(EXCLUDE_FILE(*user.o) .data .data.* .sdata*) }
  . = ALIGN(4096);
  __user_start = .;
  .user   : { *user.o(.text.ustart) *user.o(.text .text.*) *user.o(.rodata .rodata.* .srodata* .data .data.* .sdata* .sbss* .bss*) }
  . = ALIGN(4096);
  __user_end = .;
  __bss_start = .;
  .bss    : { *(.bss.m) *(EXCLUDE_FILE(*user.o) .bss .bss.* .sbss*) }
  __bss_end = .;
}
