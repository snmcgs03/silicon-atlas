# timer_irq.S : machine-mode timer interrupts on rv_core_single.
# The main loop only counts; the handler runs every 200 cycles and
# prints a dot. After 5 interrupts the program reports PASS.
    .equ MTIME,    0x0200BFF8
    .equ MTIMECMP, 0x02004000
    .equ UART,     0x10000000
    .equ EXIT,     0x10000004
    .equ PERIOD,   200

    .section .text.init
    .globl _start
_start:
    la   sp, __stack_top
    la   t0, trap_handler
    csrw mtvec, t0                # 1. where traps go (direct mode: low bits 00)
    li   t0, MTIME
    lw   t1, 0(t0)
    addi t1, t1, PERIOD
    li   t0, MTIMECMP
    sw   t1, 0(t0)                # 2. first deadline = now + PERIOD
    li   t0, 0x80
    csrs mie, t0                  # 3. enable the timer interrupt source (MTIE)
    csrsi mstatus, 0x8            # 4. global enable (MIE). Interrupts can arrive from here on.
    li   s0, 0                    # s0 = number of interrupts handled (the handler increments it)
    li   s1, 5
main_loop:
    addi s2, s2, 1                # "real work"
    blt  s0, s1, main_loop
    li   t0, EXIT
    li   t1, 1
    sw   t1, 0(t0)                # PASS
1:  j    1b

    .align 2                      # mtvec needs a 4-byte aligned address
trap_handler:
    addi sp, sp, -16              # save every register the handler touches:
    sw   t0, 0(sp)                # the interrupted code does not expect them to change
    sw   t1, 4(sp)
    csrr t0, mcause
    bgez t0, unexpected           # top bit clear = exception, not interrupt
    slli t0, t0, 1
    srli t0, t0, 1
    li   t1, 7                    # 7 = machine timer interrupt
    bne  t0, t1, unexpected
    li   t0, MTIMECMP
    lw   t1, 0(t0)
    addi t1, t1, PERIOD
    sw   t1, 0(t0)                # next deadline; this write also drops the request line
    li   t0, UART
    li   t1, '.'
    sb   t1, 0(t0)
    addi s0, s0, 1
    lw   t0, 0(sp)
    lw   t1, 4(sp)
    addi sp, sp, 16
    mret                          # pc = mepc, MIE = MPIE
unexpected:
    li   t0, EXIT
    li   t1, 3
    sw   t1, 0(t0)                # FAIL
1:  j    1b
