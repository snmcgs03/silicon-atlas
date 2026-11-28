# payload.S : entry of the S-mode payload OpenSBI starts (Volume 6). OpenSBI enters in S-mode with
# a0 = hartid, a1 = the device tree; every hart started later through SBI HSM enters at _start too (a1 = opaque).
    .section .text.start
    .globl _start
_start:
    la    sp, stacks
    addi  t0, a0, 1
    slli  t0, t0, 12          # 4 KiB stack per hart
    add   sp, sp, t0
    la    t0, strap
    csrw  stvec, t0
    call  smain               # smain(hartid, a1)
1:  wfi
    j 1b

    .align 2
strap:                        # S-mode trap: save the caller-saved registers, call strap_c(scause)
    addi  sp, sp, -64
    sw ra, 0(sp);  sw a0, 4(sp);  sw a1, 8(sp);  sw a2, 12(sp); sw a3, 16(sp); sw a4, 20(sp)
    sw a5, 24(sp); sw a6, 28(sp); sw a7, 32(sp); sw t0, 36(sp); sw t1, 40(sp); sw t2, 44(sp)
    sw t3, 48(sp); sw t4, 52(sp); sw t5, 56(sp); sw t6, 60(sp)
    csrr  a0, scause
    call  strap_c
    lw ra, 0(sp);  lw a0, 4(sp);  lw a1, 8(sp);  lw a2, 12(sp); lw a3, 16(sp); lw a4, 20(sp)
    lw a5, 24(sp); lw a6, 28(sp); lw a7, 32(sp); lw t0, 36(sp); lw t1, 40(sp); lw t2, 44(sp)
    lw t3, 48(sp); lw t4, 52(sp); lw t5, 56(sp); lw t6, 60(sp)
    addi  sp, sp, 64
    sret

    .bss
    .align 4
stacks: .space 4096 * 4
