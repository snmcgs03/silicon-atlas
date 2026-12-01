#!/usr/bin/env bash
# Run every check behind the claims in Silicon Atlas and write the result files that the book's
# catalogue reads. Takes a few hours on two cores (Verilator makes the FPU and vector runs fast).
#   usage: tests/run_all.sh /path/to/riscv-tests /path/to/coremark
# Optional, for the FPU and vector unit (each block is skipped if its variable is unset):
#   TESTFLOAT=/path/to/testfloat_gen       Berkeley TestFloat built with SPECIALIZE_TYPE=RISCV
#   RVT=/path/to/riscv-vector-tests SPIKE=/path/to/spike-install   (riscv-vector-tests generation)
#   ARCHTEST=/path/to/riscv-arch-test-3.10.0 ACT4=/path/to/riscv-arch-test(act4 branch) SAIL=/path/to/sail_riscv_sim
#                                          compliance tests against the Sail golden model
#   RISCV_DV=/path/to/riscv-dv             riscv-dv random programs (python env from tests/run_riscv_dv.sh)
# Random co-simulation needs Spike on PATH or in ../ext/spike/bin.
set -u
RT=$(cd "${1:?usage: run_all.sh /path/to/riscv-tests /path/to/coremark}" && pwd); CM=$(cd "${2:?}" && pwd)
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"; mkdir -p build
make -s build/hello.hex build/timer.hex
bash tests/run_vol0.sh > /dev/null 2>&1                                  # Volume 0: lint + every block (build/vol0_tests.txt)
python3 tools/vol0/spice.py > /dev/null 2>&1                              # Volume 0 device measurements (needs ngspice)
bash tests/run_riscv_tests.sh "$RT"   > build/vol1_tests.txt 2>&1      # Volume 1 cores
bash tests/run_mc_tests.sh "$RT"      > build/mc_all.txt 2>&1          # multi-cycle core, all suites
bash tests/run_p5_tests.sh "$RT"      > build/p5_tests.txt 2>&1        # Volume 4 pipeline, 4 predictors
bash tests/run_kernel.sh              > build/kernel_test.txt 2>&1     # mini kernel: QEMU vs RTL
bash tests/run_cosim.sh               > build/cosim.txt 2>&1           # lock-step against Spike
# ---- FPU (F, D) and vector unit (Zve32f) ----
[ -n "${TESTFLOAT:-}" ] && bash tests/run_fpu_testfloat.sh "$TESTFLOAT" > build/fpu_testfloat.txt 2>&1
bash tests/run_fp_random.sh 50 2000   > build/fp_random.txt 2>&1       # random F/D programs vs Spike
if [ -n "${RVT:-}" ] && [ -n "${SPIKE:-}" ]; then
  [ -d build/vtests/bin ] || bash tests/gen_vector_tests.sh "$RVT" "$SPIKE"
  bash tests/run_vector_tests.sh      > build/vector_tests.txt 2>&1    # 1,402 riscv-vector-tests
fi
bash tests/run_v_random.sh 200 400    > build/v_random.txt 2>&1        # random vector programs vs Spike
bash tests/run_v_random.sh 60 200 vm "$RT" > build/v_random_vm.txt 2>&1   # same, U mode under Sv32 paging
# ---- compliance and random generation ----
if [ -n "${ARCHTEST:-}" ] && [ -n "${ACT4:-}" ] && [ -n "${SAIL:-}" ]; then
  [ -x build/vl_big/vsim ] || verilator --binary --timing -O3 -DBIGMEM -Wno-fatal -Wno-lint -Wno-style -Wno-MULTIDRIVEN \
    -Wno-UNOPTFLAT -Irtl/mc -Irtl/fpu -Irtl/vec --top-module tb_mc -Mdir build/vl_big -o vsim \
    tb/tb_mc.sv rtl/mc/*.sv rtl/fpu/*.sv rtl/vec/*.sv > build/vl_big.log 2>&1     # 4 MiB RAM: FMA tests exceed 1 MiB
  python3 tests/act/make_config.py "$ACT4" "$SAIL"
  python3 tests/act/run_arch_test.py "$ARCHTEST" "$SAIL" "$ACT4/config/atlas/atlas-mc/sail.json" build/vl_big/vsim > build/arch_test.txt 2>&1
fi
[ -n "${YOWASP:-}" ] && python3 tools/lab/validate.py > /dev/null 2>&1   # Silicon Lab: every problem proved (build/lab_validation.txt)
[ -n "${RISCV_DV:-}" ] && bash tests/run_riscv_dv.sh "$RISCV_DV" 5 > build/riscv_dv.txt 2>&1
# ---- multi-core cluster (Volume 5) ----
{ bash tests/run_mp_tests.sh "$RT" 2 64 0 | tail -1; bash tests/run_mp_tests.sh "$RT" 4 4 0 | tail -1
  bash tests/run_mp_tests.sh "$RT" 4 64 6 | tail -1; } > build/mp_tests.txt
{ bash tests/run_mp_random.sh 400 4 4 400 0 | tail -1; bash tests/run_mp_random.sh 200 4 4 400 7 | tail -1
  bash tests/run_mp_random.sh 200 2 64 600 3 | tail -1; } > build/mp_random.txt
bash tests/run_mp_programs.sh > build/mp_programs.txt 2>&1
# ---- the SoC (Volume 6) ----
bash tests/run_soc_all.sh "$RT" > build/soc_all.log 2>&1                # writes build/soc_tests.txt
bash tests/run_soc_cosim.sh > build/soc_cosim.txt 2>&1                   # every instruction against Spike
bash tests/run_lint.sh > /dev/null 2>&1                                 # build/lint.txt
bash tests/run_soc_openocd.sh > /dev/null 2>&1                          # build/soc_openocd.txt (needs openocd, gdb-multiarch)
bash tests/run_soc_opensbi.sh 2 > build/soc_opensbi.txt 2>&1            # needs ../ext/opensbi v1.5.1
bash tools/synth/synth_soc.sh 1 4 16 > /dev/null 2>&1                   # build/synth.txt (needs sv2v, yosys)
bash tests/run_soc_coremark.sh 1 > /dev/null 2>&1                         # build/soc_coremark.txt (needs ../ext/coremark)
bash tests/run_xbar.sh > /dev/null 2>&1                                  # build/xbar.txt
bash tests/run_dsp.sh > /dev/null 2>&1                                   # build/dsp_tests.txt, dsp_comms.txt
bash tests/run_acc.sh > /dev/null 2>&1                                   # build/acc_tests.txt
# ---- Volumes 9-16 ----
python3 tools/analog/analog.py > /dev/null 2>&1                         # build/analog_tests.txt (needs ngspice)
bash tests/run_serdes.sh > /dev/null 2>&1                                # build/serdes_tests.txt
bash tests/run_sec.sh > /dev/null 2>&1                                   # build/sec_tests.txt
bash tests/run_pd.sh > /dev/null 2>&1                                    # build/pd_tests.txt (fetches the SKY130 library once)
bash tests/run_eda.sh > /dev/null 2>&1                                   # build/eda_tests.txt
bash tests/run_emb.sh > /dev/null 2>&1                                   # build/emb_tests.txt (RTL run: minutes)
bash tests/run_emg.sh > /dev/null 2>&1                                   # build/emg_tests.txt
bash tests/run_prac.sh > /dev/null 2>&1                                  # build/prac_tests.txt, quiz bank
# ---- integration and sign-off additions ----
bash tests/run_clkrst.sh > /dev/null 2>&1                                # build/clkrst_tests.txt
bash tests/run_periph.sh > /dev/null 2>&1                                # build/periph_tests.txt (about 6 minutes)
bash tests/run_formal.sh > /dev/null 2>&1                                # build/formal_tests.txt (about 8 minutes; pip install z3-solver)
bash tests/run_mbist.sh > /dev/null 2>&1                                 # build/mbist_tests.txt
bash tests/run_power.sh > /dev/null 2>&1                                 # build/power_tests.txt
bash tests/run_soclead.sh > /dev/null 2>&1                               # build/soclead_tests.txt
bash tests/run_soc.sh sw/soc/irqlat.c 2 dram > build/irqlat.txt 2>&1     # interrupt latency on the RTL SoC
python3 tools/integ/collect.py > /dev/null                               # book/data/integ.json
bash tests/run_socgen_all.sh > /dev/null 2>&1                            # build/socgen_tests.txt: 3 generated SoCs
python3 tools/socgen/ppa.py configs/socgen/atlas_lite.yaml configs/socgen/atlas_meter.yaml configs/socgen/atlas.yaml > /dev/null 2>&1   # block-level SKY130 PPA (core: about 1 h, 4 GB)
python3 tools/socgen/collect.py > /dev/null                              # book/data/socgen.json
bash tests/run_fpga_sim.sh sw/soc/hello.c > /dev/null 2>&1               # build/fpga_sim.txt (Arty board top)
bash tools/fpga/yosys_arty.sh > /dev/null 2>&1                           # build/fpga_yosys.txt (needs > 8 GB RAM; optional)
(cd sw/coremark && make -s CM="$CM" ITER=1 MARCH=rv32im_zicsr B=../../build/coremark1 && make -s CM="$CM" ITER=2 MARCH=rv32i_zicsr)
bash tests/run_uarch_experiments.sh                                    # predictors, caches, TLB, models
bash tools/synth.sh                   > build/synth.txt 2>&1           # Yosys area
grep -h "passed" build/*.txt
