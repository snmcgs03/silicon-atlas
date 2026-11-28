OUTPUT_ARCH("riscv")
ENTRY(_start)
SECTIONS { . = 0x80200000; .text : { *(.text.entry) *(.text .text.*) } .rodata : { *(.rodata .rodata.* .srodata*) } .data : { *(.data .data.* .sdata*) } .bss : { *(.sbss*) *(.bss .bss.*) } }
