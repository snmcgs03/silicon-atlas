# Build the example programs and run them on both cores.
#   make hello        C program on the single-cycle core and on the pipeline
#   make timer        timer-interrupt demo on the single-cycle core
#   make riscv-tests RT=/path/to/riscv-tests    official ISA tests on both cores
CC      = clang --target=riscv32 -march=rv32i_zicsr -mabi=ilp32 -O1 -ffreestanding -fno-builtin \
          -static -nostdlib -fuse-ld=lld -Wl,--no-relax -T tests/link.ld
COMMON  = rtl/rv_decode.sv rtl/rv_alu.sv rtl/rv_regfile.sv rtl/rv_lsu.sv
B       = build

$(B)/sim_single: tb/tb_top.sv rtl/rv_core_single.sv rtl/rv_csr.sv $(COMMON)
	@mkdir -p $(B)
	iverilog -g2012 -o $@ $^ 2>/dev/null
$(B)/sim_pipe: tb/tb_top.sv rtl/rv_core_pipe.sv $(COMMON)
	@mkdir -p $(B)
	iverilog -g2012 -DPIPE -o $@ $^ 2>/dev/null

$(B)/hello.hex: sw/start.S sw/hello.c
	@mkdir -p $(B)
	$(CC) $^ -o $(B)/hello.elf
	llvm-objcopy -O binary $(B)/hello.elf $(B)/hello.bin
	python3 tools/bin2hex.py $(B)/hello.bin $@
$(B)/timer.hex: sw/timer_irq.S
	@mkdir -p $(B)
	$(CC) $^ -o $(B)/timer.elf
	llvm-objcopy -O binary $(B)/timer.elf $(B)/timer.bin
	python3 tools/bin2hex.py $(B)/timer.bin $@

hello: $(B)/sim_single $(B)/sim_pipe $(B)/hello.hex
	vvp -n $(B)/sim_single +hex=$(B)/hello.hex
	vvp -n $(B)/sim_pipe   +hex=$(B)/hello.hex
timer: $(B)/sim_single $(B)/timer.hex
	vvp -n $(B)/sim_single +hex=$(B)/timer.hex
riscv-tests:
	bash tests/run_riscv_tests.sh $(RT)
clean:
	rm -rf $(B)
.PHONY: hello timer riscv-tests clean
