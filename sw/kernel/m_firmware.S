# m_firmware.S : machine-mode firmware for the mini kernel (Volume 3).
# Runs first at 0x8000_0000. It sets up what an S-mode kernel expects from the
# platform (PMP, delegation, counters), then drops to S mode. Afterwards it only
# runs when the kernel calls it with ECALL (a tiny SBI) or when the machine timer fires.
# The same binary runs on QEMU 'virt' and on the reference core's testbench.

    .equ UART,      0x10000000          # 16550: THR at +0, LSR at +5 (bit 5 = can send)
    .equ FINISHER,  0x00100000          # QEMU 'virt' test device: 0x5555 = pass
    .equ MTIMECMP,  0x02004000          # CLINT, hart 0
    .equ MTIME,     0x0200BFF8

    .section .text.m, "ax"
    .globl _start
_start:
    la    sp, m_stack_top
    la    t0, m_trap
    csrw  mtvec, t0
    csrw  mscratch, sp                  # the trap handler finds its stack here

    # PMP entry 0: NAPOT covering all of memory, R W X. Without it S and U can access nothing.
    li    t0, -1
    csrw  pmpaddr0, t0
    li    t0, 0x1F                      # A = NAPOT (11), X W R = 111
    csrw  pmpcfg0, t0

    # Delegate to S: instruction/load/store misaligned (0,4,6), illegal (2), breakpoint (3),
    # ecall from U (8), and the three page faults (12, 13, 15). And the S-level interrupts.
    li    t0, (1<<0)|(1<<2)|(1<<3)|(1<<4)|(1<<6)|(1<<8)|(1<<12)|(1<<13)|(1<<15)
    csrw  medeleg, t0
    li    t0, (1<<1)|(1<<5)|(1<<9)      # SSIP, STIP, SEIP
    csrw  mideleg, t0
    li    t0, 7                         # cycle, time, instret readable from S (and by S's choice, U)
    csrw  mcounteren, t0
    li    t0, -1                        # timer far in the future until the kernel asks
    li    t1, MTIMECMP
    sw    t0, 0(t1)
    sw    t0, 4(t1)

    # Enter S mode at kmain: MPP = S (01), mepc = kmain, MRET.
    li    t0, 3 << 11
    csrc  mstatus, t0
    li    t0, 1 << 11
    csrs  mstatus, t0
    la    t0, kentry
    csrw  mepc, t0
    li    a0, 0                         # hart id, like real firmware passes it
    mret

# ---------------------------------------------------------------------------
# Machine trap handler. Two causes reach M mode:
#   machine timer interrupt  -> pass it to S as STIP, mask MTIE until S sets a new time
#   ECALL from S (cause 9)   -> SBI call: a7 = extension, a6 = function
    .balign 4
m_trap:
    csrrw sp, mscratch, sp              # swap in the M stack
    addi  sp, sp, -32
    sw    t0, 0(sp)
    sw    t1, 4(sp)
    sw    t2, 8(sp)
    csrr  t0, mcause
    bltz  t0, m_irq                     # top bit set: interrupt
    li    t1, 9
    bne   t0, t1, m_fatal
    # ---------- SBI ----------
    li    t1, 0x54494D45                # "TIME": set_timer(a0 = absolute time, low 32 bits)
    beq   a7, t1, sbi_set_timer
    li    t1, 1                         # legacy console_putchar(a0)
    beq   a7, t1, sbi_putchar
    li    t1, 0x53525354                # "SRST": system reset -> shut down, a0 = 0 pass
    beq   a7, t1, sbi_shutdown
    li    a0, -2                        # SBI_ERR_NOT_SUPPORTED
    j     sbi_ret
sbi_set_timer:
    li    t1, MTIMECMP
    li    t2, -1
    sw    t2, 4(t1)                     # write high first so no spurious match in between
    sw    a0, 0(t1)
    sw    zero, 4(t1)
    li    t1, 1 << 5
    csrc  mip, t1                       # clear the pending S timer interrupt
    li    t1, 1 << 7
    csrs  mie, t1                       # re-arm the machine timer
    li    a0, 0
    j     sbi_ret
sbi_putchar:
    li    t1, UART
1:  lbu   t2, 5(t1)                     # wait for the transmitter
    andi  t2, t2, 0x20
    beqz  t2, 1b
    sb    a0, 0(t1)
    li    a0, 0
    j     sbi_ret
sbi_shutdown:
    li    t1, FINISHER
    li    t2, 0x5555
    beqz  a1, 2f                        # a1 = reason: 0 = no reason (success)
    li    t2, 0x13333                   # failure with code 1
2:  sw    t2, 0(t1)
3:  j     3b
sbi_ret:
    csrr  t0, mepc
    addi  t0, t0, 4                     # skip the ECALL
    csrw  mepc, t0
    j     m_return
m_irq:
    slli  t0, t0, 1                     # drop the interrupt bit
    srli  t0, t0, 1
    li    t1, 7
    bne   t0, t1, m_fatal
    li    t1, 1 << 7
    csrc  mie, t1                       # MTIE off: MTIP stays high until mtimecmp is rewritten
    li    t1, 1 << 5
    csrs  mip, t1                       # STIP on: S mode takes it when its SIE allows
m_return:
    lw    t0, 0(sp)
    lw    t1, 4(sp)
    lw    t2, 8(sp)
    addi  sp, sp, 32
    csrrw sp, mscratch, sp
    mret
m_fatal:
    li    t1, FINISHER
    slli  t0, t0, 16
    li    t2, 0x3333
    or    t0, t0, t2                    # fail code = mcause
    sw    t0, 0(t1)
4:  j     4b

    .section .bss.m, "aw", @nobits
    .balign 16
    .space 1024
m_stack_top:
