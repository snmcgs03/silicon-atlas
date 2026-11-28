# start.S : the first instructions after reset. Sets up what C assumes
# (a stack, zeroed .bss), calls main, then reports main's return value.
    .section .text.init
    .globl _start
_start:
    la   sp, __stack_top          # C needs a stack before the first call
    la   t0, __bss_start          # C promises uninitialised globals read as zero
    la   t1, __bss_end
1:  bgeu t0, t1, 2f
    sw   zero, 0(t0)
    addi t0, t0, 4
    j    1b
2:  call main
    li   t0, 0x10000004           # exit register of the testbench
    addi a0, a0, 1                # main returned 0  ->  write 1 = PASS
    sw   a0, 0(t0)
3:  j    3b
