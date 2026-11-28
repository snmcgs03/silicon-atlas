// Minimal environment for the official riscv-tests: no CSRs, no traps.
// Lets a core with only the base integer instructions run the rv32ui suite.
#ifndef _ENV_BARE_H
#define _ENV_BARE_H
#define RVTEST_RV32U
#define RVTEST_RV64U
#define TESTNUM gp
#define RVTEST_CODE_BEGIN  .section .text.init; .globl _start; _start:
#define RVTEST_CODE_END
#define RVTEST_PASS  li t0, 0x10000004; li t1, 1; sw t1, 0(t0); 1: j 1b
#define RVTEST_FAIL  li t0, 0x10000004; slli t1, TESTNUM, 1; ori t1, t1, 1; sw t1, 0(t0); 1: j 1b
#define RVTEST_DATA_BEGIN .data; .align 4
#define RVTEST_DATA_END
#define EXTRA_DATA
#endif
