# crt0.S : start-up for bare-metal SMP programs (Volume 5). Every hart starts here (the RTL cluster and
# QEMU 'virt' both start all harts at the image's entry). Hart 0 clears .bss and then releases the others.
#define STACK 4096
  .section .text.init
  .globl _start
_start:
  csrr  a0, mhartid
  li    t0, NHARTS
  bgeu  a0, t0, park              # more harts than the program was built for: they sleep
  la    sp, _stack_top
  slli  t1, a0, 12                # sp = top - hartid * 4 KiB
  sub   sp, sp, t1
  la    t0, trap_entry
  csrw  mtvec, t0
  bnez  a0, wait_boot
  la    t0, __bss_start           # hart 0: clear .bss
  la    t1, __bss_end
1: bgeu t0, t1, 2f
  sw    zero, 0(t0)
  addi  t0, t0, 4
  j     1b
2: fence w, w                     # .bss is zero before the flag is seen
  la    t0, boot_flag
  li    t1, 1
  sw    t1, 0(t0)
  j     go
wait_boot:
  la    t0, boot_flag
3: lw   t1, 0(t0)
  beqz  t1, 3b
  fence r, rw
go:
  csrr  a0, mhartid
  call  hart_main
park:
  wfi
  j     park

# Machine-mode trap entry: save the caller-saved registers, call handle_trap(mcause, mepc), return.
  .align 2
trap_entry:
  addi  sp, sp, -64
  sw ra, 0(sp);  sw t0, 4(sp);  sw t1, 8(sp);  sw t2, 12(sp)
  sw a0, 16(sp); sw a1, 20(sp); sw a2, 24(sp); sw a3, 28(sp)
  sw a4, 32(sp); sw a5, 36(sp); sw a6, 40(sp); sw a7, 44(sp)
  sw t3, 48(sp); sw t4, 52(sp); sw t5, 56(sp); sw t6, 60(sp)
  csrr  a0, mcause
  csrr  a1, mepc
  call  handle_trap
  lw ra, 0(sp);  lw t0, 4(sp);  lw t1, 8(sp);  lw t2, 12(sp)
  lw a0, 16(sp); lw a1, 20(sp); lw a2, 24(sp); lw a3, 28(sp)
  lw a4, 32(sp); lw a5, 36(sp); lw a6, 40(sp); lw a7, 44(sp)
  lw t3, 48(sp); lw t4, 52(sp); lw t5, 56(sp); lw t6, 60(sp)
  addi  sp, sp, 64
  mret

  .data
  .align 4
boot_flag: .word 0
