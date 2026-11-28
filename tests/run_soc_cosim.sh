#!/usr/bin/env bash
# Lock-step comparison of the SoC (1 hart: store buffer, L1, L2, AXI DRAM, boot ROM) with Spike on every
# riscv-tests program built by tests/run_mc_tests.sh (p and v environments). The boot ROM runs first and
# jumps to 0x8000_0000 (DRAM boot); from there every retired instruction must match Spike's commit log
# (pc, instruction bits, value written to rd). Usage: tests/run_soc_cosim.sh   (after run_mc_tests.sh)
cd "$(dirname "$0")/.."
bash tests/run_soc.sh build/mc/p-rv32ui-add.hex 1 dram +max=1 > /dev/null 2>&1      # builds the 1-hart model and the ROM
M=build/soc/v_1_${L1_SETS:-64}_${L2_SETS:-256}_${SB_DEPTH:-4}/vsim
export COSIM_SIM="$M +rom=build/soc/bootrom.hex +lat=${LAT:-20}"
# Known, legal differences (both behaviours are allowed by the specification):
#   ma_fetch: Spike lets software clear misa.C; this core's misa is read-only (same as tests/run_cosim.sh)
KNOWN=" p-rv32mi-ma_fetch.elf v-rv32mi-ma_fetch.elf "
ISA=rv32imafdc_zicsr_zicntr_zifencei_zba_zbb_zbc_zbs_zicond_zve32f_zvl128b   # the core's full ISA (misa, mstatus.VS)
p=0; f=0; k=0; insns=0
for e in build/mc/p-*.elf build/mc/v-*.elf; do
  case "$KNOWN" in *" $(basename $e) "*) k=$((k+1)); continue;; esac
  r=$(python3 tools/cosim.py "$e" $ISA 2>&1 | tail -1)
  case "$r" in MATCH*) p=$((p+1)); insns=$((insns + $(echo "$r" | awk '{print $2}')));; *) f=$((f+1)); echo "$(basename $e): $r";; esac
done
echo "soc-cosim        $p passed $f failed   (SoC, 1 hart, every instruction against Spike: $insns instructions; $k known legal difference)"
