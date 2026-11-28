#!/usr/bin/env bash
# Fetch the SKY130 HD standard-cell library (typical corner liberty + merged LEF) from the OpenROAD flow
# scripts repository into build/pdk. ~15 MB; needs git access to github.com.
set -e
cd "$(dirname "$0")/../.."
L=build/pdk/sky130_fd_sc_hd__tt_025C_1v80.lib
[ -f "$L" ] && exit 0
mkdir -p build/pdk && rm -rf build/pdk/orfs
git clone -q --depth 1 --filter=blob:none --no-checkout https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts build/pdk/orfs
git -C build/pdk/orfs sparse-checkout set --no-cone flow/platforms/sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib flow/platforms/sky130hd/lef/sky130_fd_sc_hd_merged.lef
git -C build/pdk/orfs checkout -q
cp build/pdk/orfs/flow/platforms/sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib build/pdk/
cp build/pdk/orfs/flow/platforms/sky130hd/lef/sky130_fd_sc_hd_merged.lef build/pdk/
echo "SKY130 HD library in build/pdk"
