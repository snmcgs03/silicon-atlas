#!/usr/bin/env bash
# riscv-dv (CHIPS Alliance / Google random instruction generator) on the reference core.
# The generator is riscv-dv's pure-Python flow (pygen, no commercial simulator needed). Each generated
# program is assembled with clang and run on the core and on Spike in lock-step with tools/cosim.py,
# which compares every register write (riscv-dv's own flow compares the two traces after the fact).
#   usage: tests/run_riscv_dv.sh /path/to/riscv-dv [seeds-per-test]
#   needs: Spike, and a Python 3.12 venv with the versions pygen works with:
#     python3.12 -m venv ~/riscv/dvvenv && . ~/riscv/dvvenv/bin/activate
#     pip install PyYAML bitstring tabulate pandas pyvsc==0.9.1.10086043874 pyucis==0.1.3.7162246580 pyboolector==3.2.4.20240823.1
set -u
DV=$(cd "${1:?riscv-dv path}" && pwd); N=${2:-3}
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; OUT=build/riscv_dv; mkdir -p $OUT
ISA=rv32imafdc_zicsr_zicntr_zifencei_zba_zbb_zbc_zbs_zicond_zve32f_zvl128b   # the core's full ISA: Spike must model the same mstatus.VS, misa, ... as the RTL
if command -v verilator >/dev/null; then
  [ -x build/vl/vsim ] || verilator --binary --timing -O3 -Wno-fatal -Wno-lint -Wno-style -Wno-MULTIDRIVEN -Wno-UNOPTFLAT \
    -Irtl/mc -Irtl/fpu -Irtl/vec --top-module tb_mc -Mdir build/vl -o vsim tb/tb_mc.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv >build/vl.log 2>&1
  export COSIM_SIM=build/vl/vsim
else
  iverilog -g2012 -Irtl/mc -Irtl/fpu -o build/sim_mc tb/tb_mc.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv 2>/dev/null
fi
# The tests of riscv-dv's rv32imafdc test list that run without an external stimulus agent
# (interrupt and debug-mode tests need one) with their generator options. pygen does not implement
# riscv-dv's sub-program call stack (riscv_asm_program_gen has no callstack_gen), so every test is run
# with --num_of_sub_program=0 (appended below, the last value wins) and instr_cnt is capped by DV_INSTR.
TESTS=(
  "riscv_arithmetic_basic_test|--instr_cnt=10000 --num_of_sub_program=0 --directed_instr_0=riscv_int_numeric_corner_stream,4 --no_fence=1 --no_data_page=1 --no_branch_jump=1 --boot_mode=m --no_csr_instr=1"
  "riscv_rand_instr_test|--instr_cnt=10000 --num_of_sub_program=5 --directed_instr_0=riscv_load_store_rand_instr_stream,4 --directed_instr_1=riscv_loop_instr,4 --directed_instr_2=riscv_hazard_instr_stream,4 --directed_instr_3=riscv_load_store_hazard_instr_stream,4 --directed_instr_4=riscv_multi_page_load_store_instr_stream,4 --directed_instr_5=riscv_mem_region_stress_test,4 --directed_instr_6=riscv_jal_instr,4"
  "riscv_jump_stress_test|--instr_cnt=5000 --num_of_sub_program=5 --directed_instr_1=riscv_jal_instr,20"
  "riscv_loop_test|--instr_cnt=10000 --num_of_sub_program=5 --directed_instr_1=riscv_loop_instr,20"
  "riscv_rand_jump_test|--instr_cnt=10000 --num_of_sub_program=10 --directed_instr_0=riscv_load_store_rand_instr_stream,8"
  "riscv_mmu_stress_test|--instr_cnt=5000 --num_of_sub_program=5 --directed_instr_0=riscv_load_store_rand_instr_stream,40 --directed_instr_1=riscv_load_store_hazard_instr_stream,40 --directed_instr_2=riscv_multi_page_load_store_instr_stream,10 --directed_instr_3=riscv_mem_region_stress_test,10"
  "riscv_no_fence_test|--no_fence=1"
  "riscv_illegal_instr_test|--illegal_instr_ratio=5"
  "riscv_ebreak_test|--instr_cnt=6000 --no_ebreak=0"
  "riscv_amo_test|--instr_cnt=5000 --num_of_sub_program=5 --directed_instr_1=riscv_amo_instr_stream,10"
  "riscv_machine_mode_rand_test|--instr_cnt=10000 --num_of_sub_program=5 --boot_mode=m"
  "riscv_privileged_mode_rand_test|--instr_cnt=10000 --num_of_sub_program=5"
  "riscv_invalid_csr_test|--instr_cnt=6000 --num_of_sub_program=0 --enable_access_invalid_csr_level=1 --boot_mode=u"
  "riscv_sfence_exception_test|--allow_sfence_exception=1"
  "riscv_unaligned_load_store_test|--instr_cnt=6000 --num_of_sub_program=5 --directed_instr_0=riscv_load_store_rand_instr_stream,20 --directed_instr_1=riscv_load_store_hazard_instr_stream,20 --directed_instr_2=riscv_multi_page_load_store_instr_stream,5 --directed_instr_3=riscv_mem_region_stress_test,5 --enable_unaligned_load_store=1"
  "riscv_floating_point_arithmetic_test|--instr_cnt=10000 --num_of_sub_program=0 --no_fence=1 --no_data_page=1 --no_branch_jump=1 --enable_floating_point=1 --boot_mode=m"
  "riscv_floating_point_rand_test|--enable_floating_point=1 --instr_cnt=10000 --num_of_sub_program=5 --directed_instr_0=riscv_load_store_rand_instr_stream,4 --directed_instr_1=riscv_loop_instr,4 --directed_instr_2=riscv_multi_page_load_store_instr_stream,4 --directed_instr_3=riscv_mem_region_stress_test,4 --directed_instr_4=riscv_jal_instr,4"
  "riscv_floating_point_mmu_stress_test|--instr_cnt=5000 --num_of_sub_program=5 --enable_floating_point=1 --directed_instr_0=riscv_load_store_rand_instr_stream,40 --directed_instr_1=riscv_load_store_hazard_instr_stream,40 --directed_instr_2=riscv_multi_page_load_store_instr_stream,10 --directed_instr_3=riscv_mem_region_stress_test,10"
)
one() {   # one test, one seed
  name=$1 opts=$2 seed=$3 t=$OUT/${1}_$3
  ( cd "$DV" && PYTHONPATH=pygen timeout 1800 python3 "$ROOT/tests/dv_gen.py" --num_of_tests=1 \
      --start_idx=0 --asm_file_name=$ROOT/$t --log_file_name=$ROOT/$t.gen.log --target=rv32imafdc \
      --gen_test=riscv_instr_base_test --seed=$seed $opts --num_of_sub_program=0 --instr_cnt=${DV_INSTR:-3000} >/dev/null 2>&1 ) || { echo "$name seed $seed: GENERATOR FAILED"; return; }
  clang --target=riscv32 -march=rv32imafdc_zicsr_zifencei -mabi=ilp32 -static -nostdlib -nostartfiles -fuse-ld=lld \
    -Wl,--no-relax -I"$DV/user_extension" -T "$DV/scripts/link.ld" ${t}_0.S -o $t.elf 2>$t.cc.log \
    || { echo "$name seed $seed: BUILD FAILED"; return; }
  r=$(python3 tools/cosim.py $t.elf $ISA | tail -1)
  echo "$name seed $seed: $r"
}
export -f one; export OUT DV ROOT ISA COSIM_SIM=${COSIM_SIM:-}
for t in "${TESTS[@]}"; do for s in $(seq 1 $N); do echo "${t%%|*}|${t#*|}|$s"; done; done |
  xargs -P "$(nproc)" -d '\n' -I{} bash -c 'IFS="|" read -r a b c <<< "{}"; one "$a" "$b" "$c"' > $OUT/results.txt
sort $OUT/results.txt -o $OUT/results.txt; cat $OUT/results.txt
# A program pygen could not generate (its constraint solver gave up) says nothing about the core:
# it is counted apart. Every program that was generated is a pass (MATCH) or a failure.
g=$(grep -c "GENERATOR FAILED" $OUT/results.txt); p=$(grep -c "MATCH" $OUT/results.txt); n=$(wc -l < $OUT/results.txt)
i=$(awk '/MATCH/{s+=$5} END{print s+0}' $OUT/results.txt)
echo "riscv-dv         $p passed $((n - p - g)) failed   ($((n - g)) programs from ${#TESTS[@]} test types x $N seeds, $i instructions compared against Spike; $g not generated by pygen)"
