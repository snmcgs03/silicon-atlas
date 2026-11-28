# s_entry.S : supervisor-mode entry point and trap vector of the mini kernel.
    .section .text, "ax"
    .globl kentry
kentry:
    la    t0, __bss_start               # C expects zeroed globals
    la    t1, __bss_end
0:  bgeu  t0, t1, 1f
    sw    zero, 0(t0)
    addi  t0, t0, 4
    j     0b
1:  la    sp, k_stack_top
    la    t0, strap_entry
    csrw  stvec, t0                     # direct mode: every S trap enters here
    call  kmain                         # never returns
2:  j     2b

# Every trap delegated to S arrives here, from U mode (system call, page fault, timer)
# or from S mode itself (timer while the kernel runs). Save all registers in a trap
# frame on the kernel stack, call the C handler, restore, SRET.
# sscratch holds the kernel stack pointer while user code runs, 0 while the kernel runs.
    .balign 4
    .globl strap_entry
strap_entry:
    csrrw sp, sscratch, sp              # sp = kernel stack (if from U), sscratch = user sp
    bnez  sp, 1f
    csrrw sp, sscratch, sp              # trap from S: undo the swap, keep the kernel sp
1:  addi  sp, sp, -128
    sw    x1,  4(sp)
    sw    x3, 12(sp)
    sw    x4, 16(sp)
    sw    x5, 20(sp)
    sw    x6, 24(sp)
    sw    x7, 28(sp)
    sw    x8, 32(sp)
    sw    x9, 36(sp)
    sw    x10, 40(sp)
    sw    x11, 44(sp)
    sw    x12, 48(sp)
    sw    x13, 52(sp)
    sw    x14, 56(sp)
    sw    x15, 60(sp)
    sw    x16, 64(sp)
    sw    x17, 68(sp)
    sw    x18, 72(sp)
    sw    x19, 76(sp)
    sw    x20, 80(sp)
    sw    x21, 84(sp)
    sw    x22, 88(sp)
    sw    x23, 92(sp)
    sw    x24, 96(sp)
    sw    x25, 100(sp)
    sw    x26, 104(sp)
    sw    x27, 108(sp)
    sw    x28, 112(sp)
    sw    x29, 116(sp)
    sw    x30, 120(sp)
    sw    x31, 124(sp)
    csrrw t0, sscratch, zero            # t0 = interrupted sp (user), sscratch = 0: "in kernel"
    bnez  t0, 2f
    addi  t0, sp, 128                   # from S: the interrupted sp is just above the frame
2:  sw    t0, 8(sp)
    mv    a0, sp                        # struct frame *
    call  strap                         # C handler; may change the frame (a0 = return value)
    lw    t0, 8(sp)                     # where are we returning to?
    csrr  t1, sstatus
    andi  t1, t1, 1 << 8                # SPP: 1 = S mode
    bnez  t1, 3f
    addi  t2, sp, 128                   # returning to U: next trap uses a fresh kernel stack
    csrw  sscratch, t2
3:  lw    x1,  4(sp)
    lw    x3, 12(sp)
    lw    x4, 16(sp)
    lw    x5, 20(sp)
    lw    x6, 24(sp)
    lw    x7, 28(sp)
    lw    x8, 32(sp)
    lw    x9, 36(sp)
    lw    x10, 40(sp)
    lw    x11, 44(sp)
    lw    x12, 48(sp)
    lw    x13, 52(sp)
    lw    x14, 56(sp)
    lw    x15, 60(sp)
    lw    x16, 64(sp)
    lw    x17, 68(sp)
    lw    x18, 72(sp)
    lw    x19, 76(sp)
    lw    x20, 80(sp)
    lw    x21, 84(sp)
    lw    x22, 88(sp)
    lw    x23, 92(sp)
    lw    x24, 96(sp)
    lw    x25, 100(sp)
    lw    x26, 104(sp)
    lw    x27, 108(sp)
    lw    x28, 112(sp)
    lw    x29, 116(sp)
    lw    x30, 120(sp)
    lw    x31, 124(sp)
    lw    sp, 8(sp)                     # last: the interrupted stack pointer
    sret

# Enter user mode for the first time: a0 = user pc, a1 = user sp.
    .globl enter_user
enter_user:
    csrw  sepc, a0
    li    t0, 1 << 8
    csrc  sstatus, t0                   # SPP = 0: SRET goes to U
    li    t0, 1 << 5
    csrs  sstatus, t0                   # SPIE = 1: interrupts on in U
    addi  t0, sp, 0
    csrw  sscratch, t0                  # kernel stack for the first trap from U
    mv    sp, a1
    sret

    .section .bss, "aw", @nobits
    .balign 16
    .space 4096
k_stack_top:
