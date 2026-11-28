# An S-mode payload booted by OpenSBI on QEMU 'virt' (RV64). OpenSBI ships with QEMU.
B = ../../build/sbi
$(B)/payload.elf: entry.S payload.c link.ld
	@mkdir -p $(B)
	clang --target=riscv64 -march=rv64imac_zicsr -mabi=lp64 -mcmodel=medany -O2 -ffreestanding -fno-builtin \
	      -nostdlib -static -fuse-ld=lld -Wl,--no-relax -T link.ld entry.S payload.c -o $@
run: $(B)/payload.elf
	qemu-system-riscv64 -M virt -nographic -bios default -kernel $<
.PHONY: run
