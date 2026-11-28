// rvmodel_macros.h : DUT-specific macros for the RISC-V Architectural Certification Tests (ACT4),
// for the Silicon Atlas multi-cycle reference core running in tb/tb_mc.sv.
// Memory map of the testbench: RAM 0x8000_0000 (4 MiB with -DBIGMEM), CLINT 0x0200_0000,
// 16550-style console 0x1000_0000, simple interrupt generator 0x0C00_0004. tohost ends the simulation.
// Based on riscv-arch-test config/sail/sail-rv32-max-clang (BSD-3-Clause).

#ifndef _RVMODEL_MACROS_H
#define _RVMODEL_MACROS_H

#define CLINT_BASE_ADDRESS 0x02000000

#define RVMODEL_DATA_SECTION \
        .pushsection .tohost,"aw",@progbits;                \
        .balign 8; .global tohost; tohost: .dword 0;         \
        .balign 8; .global fromhost; fromhost: .dword 0;     \
        .popsection

#define STANDARD_SM_SUPPORTED

// ---- termination: tohost = 1 passes, 3 fails (tb_mc.sv prints PASS / FAIL) ----
#define RVMODEL_HALT_PASS  \
  li x1, 1                ;\
  la t0, tohost           ;\
  write_tohost_pass:      ;\
    sw x1, 0(t0)          ;\
    sw x0, 4(t0)          ;\
    j write_tohost_pass   ;

#define RVMODEL_HALT_FAIL \
  li x1, 3                ;\
  la t0, tohost           ;\
  write_tohost_fail:      ;\
    sw x1, 0(t0)          ;\
    sw x0, 4(t0)          ;\
    j write_tohost_fail   ;

// ---- console: the testbench prints every byte written to 0x1000_0000 ----
#define RVMODEL_IO_WRITE_STR(_R1, _R2, _R3, _STR_PTR)  \
1:                            ;\
  lbu _R1, 0(_STR_PTR)        ;\
  beqz _R1, 3f                ;\
  li _R2, 0x10000000          ;\
  sb _R1, 0(_R2)              ;\
  addi _STR_PTR, _STR_PTR, 1  ;\
  j 1b                        ;\
3:

// ---- an address that raises an access fault: nothing is mapped at 0 ----
#define RVMODEL_ACCESS_FAULT_ADDRESS 0x00000000

// ---- machine timer (CLINT), mtime counts clocks ----
#define RVMODEL_MTIMECMP_ADDRESS  0x02004000
#define RVMODEL_MTIME_ADDRESS     0x0200BFF8
#define RVMODEL_MSIP_ADDRESS      (CLINT_BASE_ADDRESS + 0x0)
#define RVMODEL_INTERRUPT_LATENCY 10
#define RVMODEL_TIMER_INT_SOON_DELAY 5000

// ---- external and supervisor-software interrupts: the simple interrupt generator ----
#define SIG_ADDRESS  (0xC000000 + 0x4)
#define RVMODEL_SET_MEXT_INT(_R1, _R2)  li _R1, (1 << 31) | (1 << 11); li _R2, SIG_ADDRESS; sw _R1, 0(_R2);
#define RVMODEL_CLR_MEXT_INT(_R1, _R2)  li _R1, (1 << 11);             li _R2, SIG_ADDRESS; sw _R1, 0(_R2);
#define RVMODEL_SET_SEXT_INT(_R1, _R2)  li _R1, (1 << 31) | (1 << 9);  li _R2, SIG_ADDRESS; sw _R1, 0(_R2);
#define RVMODEL_CLR_SEXT_INT(_R1, _R2)  li _R1, (1 << 9);              li _R2, SIG_ADDRESS; sw _R1, 0(_R2);
#define RVMODEL_SET_SSW_INT(_R1, _R2)   li _R1, (1 << 31) | (1 << 1);  li _R2, SIG_ADDRESS; sw _R1, 0(_R2);
#define RVMODEL_CLR_SSW_INT(_R1, _R2)   li _R1, (1 << 1);              li _R2, SIG_ADDRESS; sw _R1, 0(_R2);

#endif // _RVMODEL_MACROS_H
