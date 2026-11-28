    .section .text.entry, "ax"
    .globl _start
_start:                       # OpenSBI enters here in S mode: a0 = hart id, a1 = device tree
    la   sp, stack_top
    call smain
1:  j    1b
    .section .bss
    .balign 16
    .space 4096
stack_top:
