# Mini kernel: M firmware + S kernel + U program, one image for QEMU 'virt' and the RTL.
#   make run-qemu     run on QEMU (qemu-system-riscv32 -M virt -bios none)
#   make run-rtl      run on the reference core (Icarus Verilog)
CFLAGS = --target=riscv32 -march=rv32imac_zicsr -mabi=ilp32 -mcmodel=medany -O2 \
         -ffreestanding -fno-builtin -fno-jump-tables -nostdlib -Wall
B = ../../build/kernel
$(B)/kernel.elf: m_firmware.S s_entry.S kernel.c user.c link.ld
	@mkdir -p $(B)
	clang $(CFLAGS) -c user.c -o $(B)/user.o
	clang $(CFLAGS) -static -fuse-ld=lld -Wl,--no-relax -T link.ld m_firmware.S s_entry.S kernel.c $(B)/user.o -o $@
$(B)/kernel.hex: $(B)/kernel.elf
	llvm-objcopy -O binary $< $(B)/kernel.bin
	python3 ../../tools/bin2hex.py $(B)/kernel.bin $@
run-qemu: $(B)/kernel.elf
	qemu-system-riscv32 -M virt -bios none -nographic -kernel $<
run-rtl: $(B)/kernel.hex
	cd ../.. && iverilog -g2012 -Irtl/mc -o build/sim_mc tb/tb_mc.sv rtl/mc/*.sv 2>/dev/null && vvp -n build/sim_mc +hex=build/kernel/kernel.hex +max=20000000
.PHONY: run-qemu run-rtl
