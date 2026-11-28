// model_test.h : riscv-arch-test 3.x model macros for the Silicon Atlas reference core (tb/tb_mc.sv).
// The same ELF runs on the core and on the Sail reference model; both dump the region between
// begin_signature and end_signature, and the two dumps must be identical.
#ifndef _COMPLIANCE_MODEL_H
#define _COMPLIANCE_MODEL_H

#define RVMODEL_DATA_SECTION \
        .pushsection .tohost,"aw",@progbits;                            \
        .align 8; .global tohost; tohost: .dword 0;                     \
        .align 8; .global fromhost; fromhost: .dword 0;                 \
        .popsection;                                                    \
        .align 8; .global begin_regstate; begin_regstate:               \
        .word 128;                                                      \
        .align 8; .global end_regstate; end_regstate:                   \
        .word 4;

#define RVMODEL_HALT        ;\
  li x1, 1                  ;\
1:                          ;\
  sw x1, tohost, t2         ;\
  j 1b                      ;

#define RVMODEL_BOOT

#define RVMODEL_DATA_BEGIN  ;\
  RVMODEL_DATA_SECTION      ;\
  .align 4                  ;\
  .global begin_signature   ;\
  begin_signature:

#define RVMODEL_DATA_END    ;\
  .align 4                  ;\
  .global end_signature     ;\
  end_signature:

#define RVMODEL_IO_INIT
#define RVMODEL_IO_WRITE_STR(_R, _STR)
#define RVMODEL_IO_CHECK()
#define RVMODEL_IO_ASSERT_GPR_EQ(_S, _R, _I)
#define RVMODEL_IO_ASSERT_SFPR_EQ(_F, _R, _I)
#define RVMODEL_IO_ASSERT_DFPR_EQ(_D, _R, _I)

// CLINT at 0x0200_0000 in the testbench and in the Sail configuration
#define RVMODEL_SET_MSW_INT       li t1, 1; li t2, 0x02000000; sw t1, 0(t2);
#define RVMODEL_CLEAR_MSW_INT     li t2, 0x02000000; sw x0, 0(t2);
#define RVMODEL_CLEAR_MTIMER_INT  li t1, -1; li t2, 0x02004000; sw t1, 0(t2); sw t1, 4(t2);
#define RVMODEL_CLEAR_MEXT_INT

#endif
