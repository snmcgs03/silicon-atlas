# CoreMark on the Silicon Atlas testbenches. Needs the CoreMark sources:
#   git clone https://github.com/eembc/coremark ../../../coremark   (or set CM=...)
# The score printed as "Iterations/Sec" is CoreMark/MHz, because the timer counts clock cycles
# and CLOCKS_PER_SEC is set to 1,000,000. Runs are far shorter than the 10 s that official
# results require, so these are not certifiable scores.
CM    ?= ../../../ext/coremark
ITER  ?= 2
MARCH ?= rv32i_zicsr
B      = ../../build/coremark
CFLAGS = --target=riscv32 -march=$(MARCH) -mabi=ilp32 -O2 -ffreestanding -fno-builtin -I. -I$(CM) \
         -DPERFORMANCE_RUN=1 -DITERATIONS=$(ITER) -DFLAGS_STR='"-O2 $(MARCH)"' -DMAIN_HAS_NOARGC=1
SRCS   = $(CM)/core_list_join.c $(CM)/core_main.c $(CM)/core_matrix.c $(CM)/core_state.c $(CM)/core_util.c \
         core_portme.c ee_printf.c ../soft_muldiv.c libc.c ../start.S
$(B)/cm-$(MARCH).hex: $(SRCS)
	@mkdir -p $(B)
	clang $(CFLAGS) -static -nostdlib -fuse-ld=lld -Wl,--no-relax -T ../../tests/link.ld $(SRCS) -o $(B)/cm-$(MARCH).elf
	llvm-objcopy -O binary $(B)/cm-$(MARCH).elf $(B)/cm-$(MARCH).bin
	python3 ../../tools/bin2hex.py $(B)/cm-$(MARCH).bin $@
